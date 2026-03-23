"""
CamLaw AI Assistant — Pipeline RAG (Retrieval-Augmented Generation)
FAISS + Embeddings + LLM GPT-2 fine-tuné camerounais
"""
import json
import logging
import time
import pickle
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional

import numpy as np

from .embeddings_manager import EmbeddingsManager
from .llm_handler import CamLawLLM
from .document_processor import DocumentProcessor
from .response_formatter import ResponseFormatter

logger = logging.getLogger('camlaw')


class RAGPipeline:
    """
    Pipeline RAG complet : FAISS + Embeddings multilingues + LLM camerounais.
    Singleton thread-safe pour Django.
    """
    _instance: Optional['RAGPipeline'] = None
    _lock     = threading.Lock()

    def __init__(self):
        self.embeddings = EmbeddingsManager()
        self.llm        = CamLawLLM()
        self.processor  = DocumentProcessor()
        self.formatter  = ResponseFormatter()
        self.faiss_index = None
        self.chunks_data: List[Dict[str, Any]] = []
        self.index_charge = False
        self._ready       = False

    @classmethod
    def get_instance(cls) -> 'RAGPipeline':
        """Retourne l'instance singleton (thread-safe)."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def initialize(self) -> bool:
        """Initialise embeddings, LLM et index FAISS."""
        from django.conf import settings

        success = True

        # 1. Charger les embeddings
        if not self.embeddings.initialize():
            logger.warning("RAGPipeline: Embeddings non chargés — RAG désactivé.")
            success = False

        # 2. Charger le LLM
        if not self.llm.initialize():
            logger.warning("RAGPipeline: LLM non chargé — réponses de base uniquement.")
            success = False

        # 3. Charger l'index FAISS
        index_dir = settings.CAMLAW_INDEX_DIR
        if not self._charger_index(str(index_dir)):
            logger.warning("RAGPipeline: Index FAISS absent — RAG sans contexte.")

        self._ready = True
        logger.info(f"RAGPipeline: Initialisé (LLM={self.llm.is_loaded()}, RAG={self.index_charge})")
        return success

    def is_ready(self) -> bool:
        return self._ready

    # ─── RECHERCHE ───────────────────────────────────────────────────────────

    def search_documents(
        self,
        query: str,
        top_k: int = 5,
        domaine_filtre: str = '',
    ) -> List[Dict[str, Any]]:
        """Recherche les chunks les plus pertinents par similarité cosine."""
        if not self.index_charge or not self.embeddings.is_loaded():
            return []

        try:
            import faiss
            query_vec = self.embeddings.embed_query(query)
            if query_vec is None:
                return []

            # Recherche FAISS
            k = min(top_k * 2, len(self.chunks_data))
            distances, indices = self.faiss_index.search(query_vec, k)

            resultats = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self.chunks_data):
                    continue
                chunk = self.chunks_data[idx].copy()
                chunk['score'] = float(dist)

                # Filtrer par domaine si demandé
                if domaine_filtre:
                    meta = chunk.get('metadata', {})
                    if meta.get('domaine', '').upper() != domaine_filtre.upper():
                        continue

                resultats.append(chunk)
                if len(resultats) >= top_k:
                    break

            return resultats

        except Exception as e:
            logger.error(f"RAGPipeline search: {e}")
            return []

    # ─── SALUTATIONS & HORS-SUJET ─────────────────────────────────────────────

    # Seuil de similarité cosine minimum pour considérer un chunk comme pertinent
    # Abaissé à 0.27 pour gérer les requêtes sans accents ni apostrophes (mobile, test)
    _SEUIL_PERTINENCE = 0.27

    _SALUTATIONS = {
        'salut', 'bonjour', 'bonsoir', 'hello', 'hi', 'hey', 'coucou', 'bonne journée',
        'bonne soirée', 'bonne nuit', 'bonne matinée', 'yo',
    }
    _QUESTIONS_ETAT = {
        'comment tu vas', 'comment vas tu', 'comment allez vous', 'ça va', 'ca va',
        'tu vas bien', 'vous allez bien', 'comment tu te portes', 'comment te portes tu',
        'quoi de neuf', 'comment tu t en sors',
    }
    _EXPRESSIONS_AIDE = {
        "j'ai besoin de ton aide", "j'ai besoin d'aide", 'aide moi', 'aide-moi',
        "besoin d'aide", 'help', 'besoin de toi', 'tu peux m aider', 'tu peux m\'aider',
        "j'ai besoin de votre aide",
        # Variantes sans apostrophes (saisie rapide)
        'j ai besoin de ton aide', 'j ai besoin d aide', 'j ai besoin de votre aide',
    }
    # Méta-commentaires conversationnels (frustration, relance, accord)
    _META_COMMENTAIRES = {
        'donc tu ne connais', 'donc vous ne connaissez', 'tu ne sais pas',
        'vous ne savez pas', 'tu sais pas', 'vous savez pas', 'tu ne connais pas',
        'mauvaise reponse', 'fausse reponse', 'reponse fausse', 'tu te trompes',
        'vous vous trompez', 't es nul', 'tu es nul', 'pas la reponse',
        'n as pas la reponse', 'tu ne reponds pas', 'tu reponds pas',
        'hors sujet', 'pas du tout', 'completement faux', 'completement fausse',
        'pas correct', 'pas bonne reponse', 'c est faux', 'cest faux',
        'pourquoi tu reponds', 'ca na rien a voir', 'ca n a rien', 'rien a voir',
        'merci quand meme', 'merci meme si', 'dommage', 'ok je vois',
        'je vois que tu', 'je constate que tu', 'je remarque que tu',
        'donc sa veut dire', 'ca veut dire que tu', 'so you dont',
    }

    def _reponse_salutation(self, query: str) -> str:
        """Retourne une réponse de salutation appropriée, ou '' si pas une salutation."""
        import re
        # Normaliser : minuscules, supprimer ponctuation SAUF apostrophes (pour "j'ai", "c'est")
        q_norm = re.sub(r"[^\w\s']", '', query.lower().strip())
        # Version sans apostrophes pour les patterns simples
        q_simple = re.sub(r"[^\w\s]", '', query.lower().strip())

        # Salutations simples (message court ≤ 4 mots)
        mots = q_simple.split()
        if len(mots) <= 4 and any(s in q_simple for s in self._SALUTATIONS):
            return (
                "Bonjour ! Je suis CamLaw, votre assistant juridique spécialisé en droit camerounais. "
                "Je suis là pour répondre à vos questions sur la législation camerounaise "
                "(droit du travail, fonction publique, droit pénal, commercial, civil, etc.). "
                "Comment puis-je vous aider aujourd'hui ?"
            )

        if any(expr in q_simple for expr in self._QUESTIONS_ETAT):
            return (
                "Je vais très bien, merci ! En tant qu'assistant juridique camerounais, "
                "je suis prêt à répondre à toutes vos questions sur le droit camerounais. "
                "Posez-moi votre question juridique !"
            )

        # Expressions d'aide — vérifier avec et sans apostrophes
        for expr in self._EXPRESSIONS_AIDE:
            expr_norm = re.sub(r"[^\w\s]", '', expr.lower())
            if expr_norm in q_simple or expr.lower() in q_norm:
                return (
                    "Bien sûr, je suis là pour vous aider ! "
                    "Je suis CamLaw, votre assistant spécialisé en droit camerounais. "
                    "Posez-moi votre question juridique (droit du travail, fonction publique, "
                    "droit pénal, commercial, civil, constitutionnel...) et je ferai de mon mieux "
                    "pour vous apporter une réponse précise basée sur les textes légaux camerounais."
                )

        # Méta-commentaires — frustration, correction, relance conversationnelle
        for expr in self._META_COMMENTAIRES:
            expr_norm = re.sub(r"[^\w\s]", '', expr.lower())
            if expr_norm in q_simple:
                return (
                    "Je vous présente mes excuses. En effet, il est possible que ma base de "
                    "connaissances ne contienne pas d'information suffisamment précise sur ce "
                    "sujet spécifique. Je suis spécialisé en **droit camerounais** : la "
                    "Constitution, le statut de la Fonction Publique (Décret N° 94/199), le "
                    "Code Pénal, le Code du Travail, le droit foncier et le droit civil "
                    "camerounais.\n\n"
                    "N'hésitez pas à reformuler votre question ou à préciser le domaine "
                    "juridique qui vous intéresse. Pour des questions très spécifiques "
                    "(nomination des ministres, décrets présidentiels récents, etc.), "
                    "je vous recommande également de consulter un **juriste ou avocat** "
                    "spécialisé en droit public camerounais."
                )

        return ''

    def generate_answer(
        self,
        query: str,
        domaine_filtre: str = '',
        top_k: int = 12,
    ) -> Dict[str, Any]:
        """
        Pipeline complet : RAG → LLM → Formatage.
        Stratégie prioritaire :
          0. Détection salutations / hors-sujet
          1. Extraire une réponse Q&A directe depuis les chunks RAG
          2. Synthétiser depuis les articles si pas de Q&A
          3. LLM en dernier recours (avec validation anti-charabia)
        """
        debut = time.time()
        tokens_utilises = 0

        # 0. Salutations et messages non-juridiques
        salut = self._reponse_salutation(query)
        if salut:
            return {
                'reponse':         salut,
                'references':      [],
                'sources':         [],
                'confiance':       1.0,
                'tokens_utilises': 0,
                'temps_ms':        int((time.time() - debut) * 1000),
                'nb_chunks_rag':   0,
            }

        # 1. Recherche RAG
        chunks = self.search_documents(query, top_k=top_k, domaine_filtre=domaine_filtre)

        # Vérifier si les chunks sont suffisamment pertinents
        score_max = max((c.get('score', 0) for c in chunks), default=0)
        if score_max < self._SEUIL_PERTINENCE:
            reponse_hors_sujet = (
                f"Je n'ai pas trouvé d'information spécifique sur ce sujet dans ma base "
                f"de connaissances juridiques camerounaises actuelle.\n\n"
                f"Je suis spécialisé en **droit camerounais** : droit du travail, "
                f"fonction publique, droit pénal, droit commercial, droit civil et "
                f"droit constitutionnel camerounais.\n\n"
                f"Pourriez-vous reformuler votre question en lien avec la législation "
                f"camerounaise, ou consulter directement un avocat spécialisé ?"
            )
            logger.info(f"RAGPipeline: Hors-sujet détecté (score_max={score_max:.3f})")
            return {
                'reponse':         reponse_hors_sujet,
                'references':      [],
                'sources':         [],
                'confiance':       0.0,
                'tokens_utilises': 0,
                'temps_ms':        int((time.time() - debut) * 1000),
                'nb_chunks_rag':   0,
            }

        # Vérifier si les chunks contiennent des articles (non-Q&A) exploitables
        chunks_articles = [c for c in chunks if '<question>' not in c.get('texte', '')]

        # Vérification de pertinence domaine : les mots spécifiques de la requête
        # (hors "cameroun"/"camerounais") doivent apparaître dans les chunks renvoyés
        # Sinon : query hors-corpus (ex: "prix essence", "météo", etc.)
        mots_specifiques_query = set(self._normaliser_texte(query).split()) - {
            'le','la','les','de','du','des','un','une','en','et','ou','a','que',
            'qui','est','se','son','sa','ses','au','aux','ce','il','elle','on',
            'quel','quelle','quels','quelles','pour','dans','par','sur','avec',
            'comment','quand','pourquoi','combien','cest','dont','cette','tout',
            'tous','toute','toutes','plus','mais','si','car','donc','or','ni',
            'l','y','n','d','j','c','m','s','t','qu',
            # Verbes et auxiliaires sans valeur discriminante
            'sont', 'peut', 'etre', 'avoir', 'faire', 'voici', 'voila',
            'aussi', 'ainsi', 'lors', 'bien', 'tres', 'apres', 'avant',
            'entre', 'selon', 'cela', 'ceci', 'quoi', 'faut', 'doit',
            # Artefacts de tokenisation après suppression d'apostrophes
            'quest', 'quil', 'quils', 'quon', 'quune', 'cest', 'nest',
            'sil', 'sils', 'lest', 'nai', 'tai',
            # Mots géographiques/génériques présents dans tout le corpus
            'cameroun', 'camerounais', 'camerounaise', 'camerounaises',
            'republique', 'etat', 'loi', 'article',
        }
        if mots_specifiques_query:
            # Texte combiné de TOUS les chunks récupérés (normalisé)
            texte_top = self._normaliser_texte(
                ' '.join(c.get('texte', '') for c in chunks)
            )
            mots_texte_top = set(texte_top.split())
            racines_texte  = {self._racine(m) for m in mots_texte_top}
            racines_query  = {self._racine(m) for m in mots_specifiques_query}
            # Vérification par racines exactes — compter combien de mots-clés trouvés
            racines_trouvees = racines_query & racines_texte
            nb_mots_cles = len(racines_query)
            nb_trouves = len(racines_trouvees)
            # Vérification par préfixe (4+ chars) pour couvrir les variantes flexionnelles
            if nb_trouves < nb_mots_cles:
                for qw in mots_specifiques_query:
                    if self._racine(qw) not in racines_texte and len(qw) >= 5:
                        prefix = qw[:max(5, len(qw) - 1)]
                        if any(cw.startswith(prefix) for cw in mots_texte_top if len(cw) >= 5):
                            nb_trouves += 1
            # Pertinence domaine : au moins 50% des mots-clés spécifiques doivent figurer
            # dans les chunks récupérés. Évite les contaminants cross-domaine
            # (ex: "grade fonctionnaire" → Code Pénal via mot "grade" seul)
            if nb_mots_cles >= 2:
                pertinence_domaine = (nb_trouves / nb_mots_cles) >= 0.5
            else:
                pertinence_domaine = nb_trouves >= 1
            if not pertinence_domaine:
                reponse_hors_domaine = (
                    "Je n'ai pas trouvé d'information spécifique sur ce sujet dans ma base "
                    "de connaissances juridiques camerounaises.\n\n"
                    "Je suis spécialisé en **droit camerounais** : droit du travail, "
                    "fonction publique, droit pénal, droit foncier, droit civil et "
                    "droit constitutionnel camerounais.\n\n"
                    "Posez-moi une question juridique relative à la législation camerounaise."
                )
                logger.info(f"RAGPipeline: Pertinence domaine insuffisante — mots={mots_specifiques_query}")
                return {
                    'reponse':         reponse_hors_domaine,
                    'references':      [],
                    'sources':         [],
                    'confiance':       0.0,
                    'tokens_utilises': 0,
                    'temps_ms':        int((time.time() - debut) * 1000),
                    'nb_chunks_rag':   0,
                }

        # 2. Essai 1 — réponse Q&A directe extraite du RAG
        raw_reponse = self._extraire_reponse_qa(chunks, query)

        if not raw_reponse:
            # Essai 2 — synthèse directe depuis articles (sans LLM)
            raw_reponse = self._synthetiser_depuis_articles(chunks, query)

        if not raw_reponse:
            # Essai 3 — LLM SEULEMENT si des articles existent dans les chunks
            # (si top-k ne contient que des Q&A → query hors-corpus, éviter hallucinations)
            if chunks_articles:
                contexte    = self.formatter.construire_contexte_rag(chunks)
                llm_result  = self.llm.generate_response(query, contexte)
                llm_texte   = llm_result.get('reponse', '')
                tokens_utilises = llm_result.get('tokens_utilises', 0)

                if not self._est_charabia(llm_texte):
                    raw_reponse = llm_texte
                else:
                    logger.warning("RAGPipeline: LLM a produit du charabia, tentative synthèse articles.")
                    synthese = self._synthetiser_depuis_articles(chunks, query)
                    if synthese:
                        raw_reponse = synthese

            if not raw_reponse:
                # Dernier recours : aucune réponse exploitable — retourner conf=0.0
                return {
                    'reponse': (
                        "Je n'ai pas trouvé de réponse précise sur ce sujet dans ma base "
                        "de connaissances juridiques camerounaises.\n\n"
                        "Je suis spécialisé en **droit camerounais** : droit du travail, "
                        "fonction publique, droit pénal, droit foncier, droit commercial, "
                        "droit civil et droit constitutionnel camerounais.\n\n"
                        "Pourriez-vous reformuler votre question en lien avec la législation "
                        "camerounaise, ou consulter directement un **avocat spécialisé** ?"
                    ),
                    'references':      [],
                    'sources':         [],
                    'confiance':       0.0,
                    'tokens_utilises': 0,
                    'temps_ms':        int((time.time() - debut) * 1000),
                    'nb_chunks_rag':   len(chunks),
                }

        # 3. Formater la réponse
        formatted   = self.formatter.format_response(raw_reponse, chunks, query)
        temps_total = int((time.time() - debut) * 1000)

        return {
            'reponse':         formatted['reponse'],
            'references':      formatted['references'],
            'sources':         formatted['sources'],
            'confiance':       formatted['confiance'],
            'tokens_utilises': tokens_utilises,
            'temps_ms':        temps_total,
            'nb_chunks_rag':   len(chunks),
        }

    # ─── HELPERS GÉNÉRATION ───────────────────────────────────────────────────

    @staticmethod
    def _normaliser_texte(texte: str) -> str:
        """Normalise un texte : minuscules + suppression des accents + ponctuation."""
        import re
        import unicodedata
        # Décomposer les caractères accentués (é→e+accent) puis supprimer les marques
        nfkd = unicodedata.normalize('NFD', texte.lower())
        sans_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
        return re.sub(r'[^\w\s]', ' ', sans_accents)

    @staticmethod
    def _racine(mot: str) -> str:
        """Stemmer minimal français : normalise les formes plurielles/verbales courantes."""
        if len(mot) <= 4:
            return mot
        # Formes plurielles simples : peines→peine, fonctionnaires→fonctionnaire
        if mot.endswith('aux'):   return mot[:-3] + 'al'   # travaux→travail
        if mot.endswith('ées'):   return mot[:-3] + 'e'
        if mot.endswith('ions'):  return mot[:-1]           # sanctions→sanction
        if mot.endswith('ments'): return mot[:-1]
        if mot.endswith('eurs'):  return mot[:-1]
        if mot.endswith('aux'):   return mot[:-2]
        if mot.endswith('es') and len(mot) > 5: return mot[:-1]  # peines→peine
        if mot.endswith('s') and len(mot) > 4:  return mot[:-1]  # fonctionnaires→fonctionnaire
        return mot

    def _extraire_reponse_qa(self, chunks: List[Dict[str, Any]], query: str) -> str:
        """
        Cherche dans les chunks un bloc <question>...</question><reponse>...</reponse>
        dont la question ressemble à la requête. Retourne la MEILLEURE réponse (sim max), ou ''.
        """
        import re
        mots_query_raw = set(self._normaliser_texte(query).split())
        # Mots vides à ignorer — inclut les articles contractés ('l', 'y', 'n', 'd')
        stopwords = {
            'le','la','les','de','du','des','un','une','en','et','ou','a','que',
            'qui','est','se','son','sa','ses','au','aux','ce','il','elle','on',
            'quel','quelle','quels','quelles','pour','dans','par','sur','avec',
            'comment','quand','pourquoi','combien','cest','dont','cette','tout',
            'tous','toute','toutes','plus','mais','si','car','donc','or','ni',
            # Articles contractés français (l'essence → 'l' + 'essence')
            'l','y','n','d','j','c','m','s','t','qu',
            # Verbes et mots auxiliaires très fréquents sans valeur discriminante
            'sont', 'peut', 'etre', 'avoir', 'faire', 'voici', 'voila',
            'aussi', 'ainsi', 'lors', 'bien', 'tres', 'apres', 'avant',
            'entre', 'selon', 'cela', 'ceci', 'quoi', 'quel', 'faut',
            'doit', 'peux', 'puis', 'avez', 'avons',
            # Artefacts de tokenisation après suppression d'apostrophes
            # "qu'est-ce" → 'quest', "qu'il" → 'quil', "qu'on" → 'quon'
            'quest', 'quil', 'quils', 'quon', 'quune', 'quelles',
            'cest', 'nest', 'sil', 'sils', 'lest', 'nai', 'tai',
        }
        mots_cles = mots_query_raw - stopwords

        if not mots_cles:
            return ''

        # Versions racinisées des mots-clés de la requête (pour résoudre pluriel/singulier)
        racines_cles = {self._racine(m) for m in mots_cles}

        # Collecter TOUS les candidats et retourner celui avec la meilleure similarité
        meilleure_sim  = 0.0
        meilleure_reponse = ''

        for chunk in chunks:
            texte = chunk.get('texte', '')
            if '<question>' not in texte:
                continue
            # Chercher tous les blocs Q&A dans ce chunk
            blocs = re.findall(
                r'<question>(.*?)</question>\s*<reponse>(.*?)</reponse>',
                texte,
                re.DOTALL | re.IGNORECASE,
            )
            for question_txt, reponse_txt in blocs:
                mots_q_raw = set(self._normaliser_texte(question_txt).split()) - stopwords
                racines_q  = {self._racine(m) for m in mots_q_raw}
                if racines_cles and racines_q:
                    # Recall côté requête : proportion des mots-clés de la requête
                    # couverts par la question Q&A (résout "stage probatoire" vs formule max)
                    intersection = racines_cles & racines_q
                    similarite   = len(intersection) / len(racines_cles)
                    if similarite > meilleure_sim:
                        meilleure_sim     = similarite
                        meilleure_reponse = reponse_txt.strip()

        # Seuil à 0.45 pour éviter les faux positifs
        if meilleure_sim >= 0.45:
            logger.info(f"RAGPipeline: Réponse Q&A directe trouvée (sim={meilleure_sim:.2f})")
            return meilleure_reponse

        return ''

    def _synthetiser_depuis_articles(self, chunks: List[Dict[str, Any]], query: str) -> str:
        """
        Construit une réponse structurée directement depuis les chunks d'articles,
        sans passer par le LLM.
        N'inclut que les chunks avec score ≥ 75% du score maximum (pertinents).
        Vérifie la cohérence domaine : évite de renvoyer du Code Pénal pour des
        questions sur la Fonction Publique ou la Constitution.
        """
        import re
        articles = [
            c for c in chunks
            if '<question>' not in c.get('texte', '')
            and c.get('texte', '').strip()
        ]
        if not articles:
            return ''

        # Filtrer par pertinence relative : score ≥ 75% du meilleur score
        score_max = max((c.get('score', 0) for c in articles), default=0)
        seuil_relatif = score_max * 0.75
        articles = [c for c in articles if c.get('score', 0) >= seuil_relatif]
        if not articles:
            return ''

        # Vérification cohérence domaine : si la requête concerne les fonctionnaires
        # mais tous les articles viennent du Code Pénal → réponse incohérente, rejeter
        query_norm = self._normaliser_texte(query)
        mots_fp = {'fonctionnaire', 'fonction', 'grade', 'echelon', 'detachement',
                   'disponibilite', 'avancement', 'titularisation', 'stage', 'cadre',
                   'categorie', 'recrutement', 'concours', 'mutation', 'conge'}
        mots_penal = {'meurtre', 'vol', 'viol', 'escroquerie', 'emprisonnement',
                      'amende', 'peine', 'infraction', 'condamnation', 'detention'}
        query_words = set(query_norm.split())
        query_has_fp = bool(query_words & mots_fp)
        sources_articles = [c.get('metadata', {}).get('source', '').lower()
                            for c in articles]
        all_penal = sources_articles and all(
            'penal' in s or 'pénal' in s for s in sources_articles if s
        )
        if query_has_fp and all_penal:
            # Contamination cross-domaine détectée — refuser la synthèse
            logger.info("RAGPipeline: Contamination cross-domaine FP→Pénal détectée, synthèse rejetée.")
            return ''

        # Introduction contextualisée selon la nature de la requête
        intro = self._generer_intro_synthese(query, articles)
        lignes = [intro]

        for chunk in articles[:3]:
            meta    = chunk.get('metadata', {})
            source  = meta.get('source', '')
            article = meta.get('article', '')
            texte   = chunk.get('texte', '').strip()

            # Nettoyer balises éventuelles
            texte = re.sub(r'<[^>]+>', '', texte).strip()

            # En-tête de la source
            ref = f"**{source}"
            if article:
                ref += f" — {article}**"
            else:
                ref += "**"

            lignes.append(ref)
            # Prendre les 4 premières phrases significatives de l'article
            phrases = re.split(r'(?<=[.;:])\s+', texte)
            phrases = [p.strip() for p in phrases if len(p.strip()) > 20]
            extrait = ' '.join(phrases[:4]).strip()
            if extrait:
                lignes.append(extrait)
            lignes.append('')

        lignes.append(
            "_Pour une analyse complète de votre situation, "
            "il est recommandé de consulter un **avocat spécialisé** en droit camerounais._"
        )
        return '\n'.join(lignes).strip()

    def _generer_intro_synthese(self, query: str, articles: List[Dict[str, Any]]) -> str:
        """
        Génère une introduction contextuelle pour la réponse de synthèse,
        en fonction des sources des articles et des mots-clés de la requête.
        """
        sources = list({c.get('metadata', {}).get('source', '') for c in articles if c.get('metadata', {}).get('source', '')})
        query_n = self._normaliser_texte(query)
        mots = set(query_n.split())

        # Détecter le domaine principal de la requête
        if any(w in mots for w in {'fonctionnaire', 'fonction', 'grade', 'echelon',
                                    'detachement', 'disponibilite', 'avancement',
                                    'conge', 'retraite', 'recrutement', 'stage'}):
            return (
                "Voici ce que prévoit le **Décret N° 94/199 portant Statut Général "
                "de la Fonction Publique** sur ce sujet :\n"
            )
        elif any(w in mots for w in {'president', 'ministre', 'gouvernement',
                                      'parlement', 'assemblee', 'senat', 'constitution',
                                      'republique', 'election', 'vote'}):
            return (
                "Voici ce que prévoit la **Constitution camerounaise** sur ce sujet :\n"
            )
        elif any(w in mots for w in {'infraction', 'peine', 'prison', 'emprisonnement',
                                      'amende', 'condamnation', 'crime', 'delit', 'vol',
                                      'fraude', 'corruption', 'detournement'}):
            return (
                "Voici les dispositions du **Code Pénal camerounais** applicables à votre situation :\n"
            )
        elif any(w in mots for w in {'contrat', 'licenciement', 'salaire', 'travail',
                                      'emploi', 'syndicat', 'greve', 'cnps'}):
            return (
                "Voici ce que prévoit le **Code du Travail camerounais** sur ce sujet :\n"
            )
        elif any(w in mots for w in {'terrain', 'titre', 'foncier', 'propriete',
                                      'immeuble', 'bail', 'locat', 'locataire'}):
            return (
                "Voici les dispositions légales camerounaises applicables en matière **foncière et immobilière** :\n"
            )
        else:
            return (
                "D'après le droit camerounais, voici les dispositions légales "
                "pertinentes pour répondre à votre question :\n"
            )

    def _est_charabia(self, texte: str) -> bool:
        """
        Détecte si la sortie LLM est du charabia/hallucination.
        Retourne True si le texte est suspect (seuils abaissés, critères élargis).
        """
        import re
        if not texte or len(texte) < 20:
            return True

        mots = texte.split()
        nb_mots = max(1, len(mots))

        # 1. Trop de mots en MAJUSCULES (≥ 5 chars)
        mots_caps = re.findall(r'\b[A-ZÀÂÉÈÊÎÔÙÛÆŒ]{5,}\b', texte)
        if len(mots_caps) / nb_mots > 0.08:   # seuil abaissé de 0.15 → 0.08
            return True

        # 2. Mots avec majuscules internes — style CamelCase corrompu
        #    ex: "LegaultEQUSSUDIÈQUEMANDE", "ParizeauENÇON"
        camel_suspects = re.findall(
            r'\b[A-Za-zÀ-ÿ]{3,}[A-ZÀÂÉÈÊÎÔÙÛÆŒ]{2,}[A-Za-zÀ-ÿ]+\b', texte
        )
        if len(camel_suspects) > 2:
            return True

        # 3. Séquences de tirets/em-dash (--) typiques du GPT-2 qui déraille
        nb_tirets = len(re.findall(r'--+|‑‑+|—', texte))
        if nb_tirets > 3:
            return True

        # 4. Noms propres non-camerounais courants dans les hallucinations GPT-2 fr
        noms_suspects = ['legault', 'parizeau', 'duceppe', 'marois', 'couillard',
                         'trudeau', 'macron', 'hollande', 'sarkozy']
        texte_low = texte.lower()
        if any(n in texte_low for n in noms_suspects):
            return True

        # 5. Mots très longs (> 18 chars) — GPT-2 concatène des mots
        mots_longs = [m for m in mots if len(re.sub(r'\W', '', m)) > 18]
        if len(mots_longs) > 1:
            return True

        # 6. Caractères spéciaux suspects (symboles non-typographiques)
        non_alpha = len(re.findall(r'[^\w\s.,;:!?«»\-\'\"()\[\]°%/\\]', texte))
        if non_alpha / max(1, len(texte)) > 0.04:
            return True

        # 7. Ratio mots français reconnaissables trop faible
        #    Si moins de 30% des mots ≥ 4 lettres ressemblent à du français → gibberish
        mots_longs_raw = [m for m in mots if len(m) >= 4]
        if mots_longs_raw:
            mots_fr = [m for m in mots_longs_raw
                       if re.search(r'[aeiouàâéèêîôùûæœ]', m, re.IGNORECASE)]
            if len(mots_fr) / len(mots_longs_raw) < 0.35:
                return True

        return False

    # ─── GESTION INDEX ────────────────────────────────────────────────────────

    def add_document(
        self,
        file_path: str,
        metadata: Dict[str, Any] = None,
    ) -> int:
        """Ajoute un document à l'index FAISS. Retourne le nombre de chunks ajoutés."""
        ext = Path(file_path).suffix.lower()

        if ext == '.pdf':
            chunks = self.processor.process_pdf(file_path)
            # Essayer d'extraire articles individuellement si possible
            if chunks:
                texte_complet = ' '.join(c['texte'] for c in chunks)
                articles = self.processor.extract_articles(texte_complet, metadata.get('titre', file_path))
                if articles and len(articles) > len(chunks):
                    chunks = articles
        elif ext == '.txt':
            chunks = self.processor.process_txt(file_path)
            if chunks:
                texte_complet = '\n\n'.join(c['texte'] for c in chunks)
                if '<question>' in texte_complet:
                    # Fichier Q&A : un chunk par paire Q&A (embedding focalisé)
                    qa_chunks = self.processor.extract_qa_pairs(texte_complet, metadata)
                    if qa_chunks:
                        chunks = qa_chunks
                else:
                    # Fichier législatif : essayer d'extraire article par article
                    articles = self.processor.extract_articles(
                        texte_complet,
                        metadata.get('source', Path(file_path).name) if metadata else Path(file_path).name
                    )
                    if articles and len(articles) > len(chunks):
                        if metadata:
                            for a in articles:
                                a['metadata']['source'] = metadata.get('source', a['metadata'].get('source', ''))
                        chunks = articles
        elif ext == '.docx':
            chunks = self.processor.process_docx(file_path)
        else:
            logger.warning(f"Format non supporté: {ext}")
            return 0

        if not chunks:
            logger.warning(f"Aucun chunk extrait depuis: {file_path}")
            return 0

        # Enrichir les métadonnées
        if metadata:
            for chunk in chunks:
                chunk['metadata'].update(metadata)

        # Embedder les chunks
        textes = [c['texte'] for c in chunks]
        embeddings = self.embeddings.embed_texts(textes)
        if embeddings is None:
            logger.error("Impossible d'embedder les chunks.")
            return 0

        # Ajouter à l'index FAISS
        self._assurer_index()
        self.faiss_index.add(embeddings)
        self.chunks_data.extend(chunks)

        # Sauvegarder
        from django.conf import settings
        self._sauvegarder_index(str(settings.CAMLAW_INDEX_DIR))
        self.index_charge = True

        logger.info(f"RAGPipeline: {len(chunks)} chunks ajoutés depuis {Path(file_path).name}")
        return len(chunks)

    def rebuild_index(self, docs_paths: List[str] = None) -> int:
        """Reconstruit l'index FAISS depuis zéro."""
        from django.conf import settings
        from camlaw_app.models import DocumentJuridique

        logger.info("RAGPipeline: Reconstruction de l'index FAISS...")
        self.faiss_index = None
        self.chunks_data = []
        self.index_charge = False

        if docs_paths is None:
            docs = DocumentJuridique.objects.filter(fichier_pdf__isnull=False)
            docs_paths = []
            for doc in docs:
                if doc.fichier_pdf:
                    docs_paths.append((str(doc.fichier_pdf.path), {
                        'titre': doc.titre,
                        'type_doc': doc.type_doc,
                        'domaine': doc.domaine,
                        'reference': doc.reference_off,
                        'doc_id': str(doc.id),
                    }))

        total_chunks = 0
        for item in docs_paths:
            if isinstance(item, tuple):
                path, meta = item
            else:
                path, meta = item, {}
            try:
                n = self.add_document(path, meta)
                total_chunks += n
            except Exception as e:
                logger.error(f"Erreur indexation {path}: {e}")

        self._sauvegarder_index(str(settings.CAMLAW_INDEX_DIR))
        logger.info(f"RAGPipeline: Index reconstruit — {total_chunks} chunks total.")
        return total_chunks

    def _assurer_index(self):
        """Crée un index FAISS vide si inexistant."""
        if self.faiss_index is None:
            try:
                import faiss
                self.faiss_index = faiss.IndexFlatIP(self.embeddings.dimension)
            except ImportError:
                logger.error("FAISS non installé. pip install faiss-cpu")
                raise

    def _charger_index(self, index_dir: str) -> bool:
        """Charge un index FAISS depuis le disque."""
        dir_path = Path(index_dir)
        faiss_file = dir_path / 'camlaw.faiss'
        pkl_file   = dir_path / 'camlaw.pkl'

        if not faiss_file.exists() or not pkl_file.exists():
            return False

        try:
            import faiss
            self.faiss_index = faiss.read_index(str(faiss_file))
            with open(pkl_file, 'rb') as f:
                self.chunks_data = pickle.load(f)
            self.index_charge = True
            logger.info(f"RAGPipeline: Index chargé — {len(self.chunks_data)} chunks.")
            return True
        except Exception as e:
            logger.error(f"Erreur chargement index: {e}")
            return False

    def _sauvegarder_index(self, index_dir: str):
        """Sauvegarde l'index FAISS sur disque."""
        dir_path = Path(index_dir)
        dir_path.mkdir(parents=True, exist_ok=True)

        try:
            import faiss
            if self.faiss_index is not None:
                faiss.write_index(self.faiss_index, str(dir_path / 'camlaw.faiss'))
            with open(dir_path / 'camlaw.pkl', 'wb') as f:
                pickle.dump(self.chunks_data, f)

            # Registre des documents
            registry = {}
            for chunk in self.chunks_data:
                src = chunk.get('metadata', {}).get('source', 'inconnu')
                registry[src] = registry.get(src, 0) + 1
            with open(dir_path / 'documents_registry.json', 'w', encoding='utf-8') as f:
                json.dump(registry, f, ensure_ascii=False, indent=2)

            logger.info(f"Index sauvegardé: {len(self.chunks_data)} chunks.")
        except Exception as e:
            logger.error(f"Erreur sauvegarde index: {e}")
