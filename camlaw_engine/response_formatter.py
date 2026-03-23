"""
CamLaw AI Assistant — Formatage des réponses juridiques
Extraction automatique de citations et structuration des références
"""
import re
import logging
from typing import List, Dict, Any

logger = logging.getLogger('camlaw')

# Patterns de détection de références légales
PATTERNS_REFS = [
    # Décrets
    re.compile(r'[Dd]écret\s+[Nn]°?\s*(\d{2,4}/\d+)', re.IGNORECASE),
    # Lois
    re.compile(r'[Ll]oi\s+[Nn]°?\s*(\d{2,4}/\d+)', re.IGNORECASE),
    # Articles
    re.compile(r'[Aa]rt(?:icle)?\.?\s*(\d+(?:\s*(?:bis|ter|quater))?)', re.IGNORECASE),
    # Codes
    re.compile(r'[Cc]ode\s+(?:de\s+|du\s+|des\s+)?([A-Za-zÀ-ÿ\s]+?)(?:\s+camerounais)?', re.IGNORECASE),
    # Arrêtés
    re.compile(r'[Aa]rrêté\s+[Nn]°?\s*(\d+)', re.IGNORECASE),
    # Constitutions
    re.compile(r'[Cc]onstitution\s+du\s+(\d{1,2}\s+\w+\s+\d{4})', re.IGNORECASE),
]

INDICATEURS_CONFIANCE = {
    'haute': ['selon', "d'après", 'conformément à', 'en vertu de', 'prévu à', 'stipule', 'dispose'],
    'moyenne': ['généralement', 'en principe', 'habituellement', 'normalement'],
    'basse': ['probablement', 'il est possible', 'sans certitude', 'sous réserve'],
}


class ResponseFormatter:
    """Formateur de réponses juridiques avec extraction automatique de citations."""

    def format_response(
        self,
        raw_response: str,
        chunks_sources: List[Dict[str, Any]] = None,
        query: str = '',
    ) -> Dict[str, Any]:
        """
        Formate une réponse brute du LLM en réponse structurée CamLaw.
        Retourne dict avec reponse, references, confiance, sources.
        """
        if not raw_response:
            raw_response = "Je n'ai pas pu générer une réponse pour cette question."

        # Nettoyer la réponse
        reponse = self._nettoyer_reponse(raw_response)

        # Extraire les références légales de la réponse
        refs_reponse = self._extraire_references_texte(reponse)

        # Construire les références depuis les chunks RAG
        refs_rag = []
        sources  = []
        if chunks_sources:
            refs_rag, sources = self._refs_depuis_chunks(chunks_sources)

        # Fusionner les références
        toutes_refs = self._fusionner_refs(refs_reponse, refs_rag)

        # Calculer le score de confiance
        confiance = self._calculer_confiance(reponse, chunks_sources or [])

        return {
            'reponse':    reponse,
            'references': toutes_refs,
            'sources':    list(set(sources)),
            'confiance':  confiance,
        }

    def construire_contexte_rag(self, chunks: List[Dict[str, Any]]) -> str:
        """Construit un contexte structuré depuis les chunks RAG pour le prompt LLM."""
        if not chunks:
            return ''

        lignes = []
        for i, chunk in enumerate(chunks, 1):
            meta    = chunk.get('metadata', {})
            source  = meta.get('source', 'Source inconnue')
            article = meta.get('article', '')
            titre   = meta.get('titre_section', '')
            texte   = chunk.get('texte', '')[:600]  # limiter la taille

            ref = f"[{i}] {source}"
            if article:
                ref += f", {article}"
            if titre:
                ref += f" ({titre})"

            lignes.append(f"{ref} :\n{texte}")

        return '\n\n---\n\n'.join(lignes)

    def _nettoyer_reponse(self, texte: str) -> str:
        """Nettoie la réponse brute du LLM."""
        # Supprimer les répétitions du prompt
        for marqueur in ['RÉPONSE :', 'Réponse :', 'RÉPONSE JURIDIQUE PRÉCISE']:
            if marqueur in texte:
                texte = texte.split(marqueur)[-1].strip()

        # Nettoyer espaces multiples
        texte = re.sub(r'\n{3,}', '\n\n', texte)
        texte = re.sub(r' {2,}', ' ', texte)
        return texte.strip()

    def _extraire_references_texte(self, texte: str) -> List[Dict[str, Any]]:
        """Extrait les références légales mentionnées dans le texte de la réponse."""
        refs = []
        for pattern in PATTERNS_REFS:
            for match in pattern.finditer(texte):
                ref_texte = match.group(0).strip()
                if len(ref_texte) > 5:
                    refs.append({
                        'texte':   ref_texte,
                        'article': '',
                        'extrait': '',
                        'source':  'réponse générée',
                    })
        # Dédoublonner
        seen = set()
        uniques = []
        for r in refs:
            key = r['texte'][:50]
            if key not in seen:
                seen.add(key)
                uniques.append(r)
        return uniques

    def _refs_depuis_chunks(
        self,
        chunks: List[Dict[str, Any]],
    ) -> tuple[List[Dict], List[str]]:
        """Construit les références et sources depuis les chunks RAG utilisés."""
        refs    = []
        sources = []

        for chunk in chunks:
            meta   = chunk.get('metadata', {})
            source = meta.get('source', '')
            if source:
                sources.append(source)

            article  = meta.get('article', '')
            domaine  = meta.get('domaine', '')
            type_doc = meta.get('type_doc', '')
            extrait  = chunk.get('texte', '')[:200] + '...' if chunk.get('texte') else ''

            texte_ref = source
            if article:
                texte_ref += f" — {article}"

            refs.append({
                'texte':   texte_ref,
                'article': article,
                'extrait': extrait,
                'source':  source,
                'score':   chunk.get('score', 0),
            })

        return refs, sources

    def _fusionner_refs(
        self,
        refs_reponse: List[Dict],
        refs_rag: List[Dict],
    ) -> List[Dict]:
        """Fusionne et dédoublonne les références."""
        toutes = refs_rag + refs_reponse
        seen   = set()
        result = []
        for r in toutes:
            key = r.get('texte', '')[:60]
            if key and key not in seen:
                seen.add(key)
                result.append(r)
        return result[:10]  # max 10 références

    def _calculer_confiance(
        self,
        reponse: str,
        chunks: List[Dict[str, Any]],
    ) -> float:
        """
        Calcule un score de confiance basé sur:
        - Nombre de chunks RAG pertinents trouvés
        - Scores de similarité des chunks
        - Présence d'indicateurs de certitude dans la réponse
        """
        score = 0.5  # Score de base

        # Bonus pour les chunks RAG trouvés
        if chunks:
            score += min(0.2, len(chunks) * 0.04)
            scores_sim = [c.get('score', 0) for c in chunks if c.get('score', 0) > 0]
            if scores_sim:
                score += min(0.2, sum(scores_sim) / len(scores_sim) * 0.3)

        # Ajustement selon les indicateurs de certitude
        reponse_lower = reponse.lower()
        if any(ind in reponse_lower for ind in INDICATEURS_CONFIANCE['haute']):
            score += 0.1
        if any(ind in reponse_lower for ind in INDICATEURS_CONFIANCE['basse']):
            score -= 0.15

        return round(max(0.0, min(1.0, score)), 2)
