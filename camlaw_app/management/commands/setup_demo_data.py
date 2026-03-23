"""
CamLaw AI Assistant — Données de démonstration
Crée les comptes utilisateurs, indexe les documents juridiques de démonstration.
"""
import os
import logging
from pathlib import Path
from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger('camlaw')


class Command(BaseCommand):
    help = 'Initialise les données de démonstration CamLaw (users + indexation documents)'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n[CM] CamLaw AI -- Initialisation donnees demo\n'))

        self._creer_utilisateurs()
        self._creer_corpus_juridique()
        self._indexer_documents_demo()
        self._creer_model_info()

        self.stdout.write(self.style.SUCCESS('\n[OK] Setup termine ! Lancez: python manage.py runserver\n'))

    def _creer_utilisateurs(self):
        from camlaw_app.models import CustomUser

        self.stdout.write('[=]  Création des comptes utilisateurs...')

        users = [
            {
                'username': 'admin@camlaw.cm',
                'email': 'admin@camlaw.cm',
                'first_name': 'Admin',
                'last_name': 'CamLaw',
                'password': 'Admin@2024',
                'role': 'ADMIN',
                'profession': 'autre',
                'est_verifie': True,
                'is_staff': True,
                'is_superuser': True,
            },
            {
                'username': 'maitre.biya@camlaw.cm',
                'email': 'maitre.biya@camlaw.cm',
                'first_name': 'Maître Jean',
                'last_name': 'Biya',
                'password': 'Juriste@2024',
                'role': 'JURISTE',
                'profession': 'avocat',
                'organisation': 'Barreau du Cameroun',
                'est_verifie': True,
            },
            {
                'username': 'citoyen@camlaw.cm',
                'email': 'citoyen@camlaw.cm',
                'first_name': 'Marie',
                'last_name': 'Nguema',
                'password': 'User@2024',
                'role': 'UTILISATEUR',
                'profession': 'citoyen',
                'est_verifie': True,
            },
        ]

        for u_data in users:
            password = u_data.pop('password')
            obj, created = CustomUser.objects.update_or_create(
                username=u_data['username'],
                defaults=u_data
            )
            if created or not obj.has_usable_password():
                obj.set_password(password)
                obj.save()
                self.stdout.write(f"  [OK] Créé: {obj.username} ({obj.role})")
            else:
                self.stdout.write(f"  ? Existant: {obj.username}")

    def _creer_corpus_juridique(self):
        """Génère les fichiers du corpus juridique de démonstration."""
        self.stdout.write('\n[D]  Création du corpus juridique...')

        corpus_dir = settings.CORPUS_DIR

        # Décret 94/199 — extrait principal
        decret_txt = Path(corpus_dir) / 'decrets' / 'decret_94_199_fp.txt'
        if not decret_txt.exists():
            decret_txt.parent.mkdir(parents=True, exist_ok=True)
            contenu = self._get_decret_94_199()
            decret_txt.write_text(contenu, encoding='utf-8')
            self.stdout.write(f"  [OK] Décret 94/199 créé: {decret_txt}")

        # Code du Travail — extraits
        travail_txt = Path(corpus_dir) / 'codes' / 'code_travail_cameroun.txt'
        if not travail_txt.exists():
            travail_txt.parent.mkdir(parents=True, exist_ok=True)
            travail_txt.write_text(self._get_code_travail(), encoding='utf-8')
            self.stdout.write(f"  [OK] Code du Travail créé")

        # Jurisprudence Q&A
        jurisp_txt = Path(corpus_dir) / 'jurisprudence' / 'questions_reponses_fp.txt'
        if not jurisp_txt.exists():
            jurisp_txt.parent.mkdir(parents=True, exist_ok=True)
            jurisp_txt.write_text(self._get_jurisprudence_qa(), encoding='utf-8')
            self.stdout.write(f"  [OK] Jurisprudence Q&A créée")

    def _indexer_documents_demo(self):
        """Indexe les documents de démonstration dans la base et FAISS."""
        from camlaw_app.models import DocumentJuridique, CustomUser

        self.stdout.write('\n[S]  Indexation des documents juridiques...')

        admin = CustomUser.objects.filter(role='ADMIN').first()
        corpus_dir = settings.CORPUS_DIR

        docs_demo = [
            {
                'titre': 'Décret N° 94/199 du 07 Octobre 1994 portant Statut Général de la Fonction Publique de l\'État',
                'type_doc': 'DECRET',
                'domaine': 'FONCTION_PUBLIQUE',
                'reference_off': 'N° 94/199',
                'date_document': '1994-10-07',
                'description': 'Statut général régissant les fonctionnaires de l\'État camerounais. Comprend les règles de recrutement, avancement, droits, obligations et sanctions disciplinaires.',
                'fichier_txt': str(Path(corpus_dir) / 'decrets' / 'decret_94_199_fp.txt'),
            },
            {
                'titre': 'Code du Travail du Cameroun — Extraits principaux',
                'type_doc': 'CODE',
                'domaine': 'TRAVAIL',
                'reference_off': 'Loi N° 92/007 du 14/08/1992',
                'date_document': '1992-08-14',
                'description': 'Principales dispositions du Code du Travail camerounais : contrat de travail, licenciement, congés, sécurité sociale.',
                'fichier_txt': str(Path(corpus_dir) / 'codes' / 'code_travail_cameroun.txt'),
            },
        ]

        for doc_data in docs_demo:
            fichier_txt = doc_data.pop('fichier_txt', None)

            obj, created = DocumentJuridique.objects.update_or_create(
                reference_off=doc_data['reference_off'],
                defaults={**doc_data, 'uploade_par': admin}
            )

            if created:
                self.stdout.write(f"  [OK] Document créé: {obj.titre[:60]}")
            else:
                self.stdout.write(f"  ? Document existant: {obj.titre[:60]}")

            # Indexer dans FAISS si non encore indexé
            if not obj.est_indexe and fichier_txt and Path(fichier_txt).exists():
                self._indexer_fichier(obj, fichier_txt)

        # Indexer la jurisprudence
        jurisp_path = str(Path(corpus_dir) / 'jurisprudence' / 'questions_reponses_fp.txt')
        obj_jurisp, created = DocumentJuridique.objects.update_or_create(
            reference_off='JURISP-FP-2024',
            defaults={
                'titre': 'Jurisprudence et Q&A — Fonction Publique Camerounaise',
                'type_doc': 'JURISPRUDENCE',
                'domaine': 'FONCTION_PUBLIQUE',
                'description': 'Questions fréquentes et réponses sur la fonction publique camerounaise.',
                'uploade_par': admin,
            }
        )
        if not obj_jurisp.est_indexe and Path(jurisp_path).exists():
            self._indexer_fichier(obj_jurisp, jurisp_path)

    def _indexer_fichier(self, doc_obj, fichier_path: str):
        """Indexe un fichier texte dans l'index FAISS."""
        try:
            from camlaw_engine.rag_pipeline import RAGPipeline
            from camlaw_engine.document_processor import DocumentProcessor

            self.stdout.write(f"    ?  Indexation: {Path(fichier_path).name}...")

            pipeline  = RAGPipeline.get_instance()
            processor = DocumentProcessor()

            # S'assurer que le pipeline est initialisé
            if not pipeline.is_ready():
                pipeline.initialize()

            # Extraire le texte
            chunks = processor.process_txt(fichier_path)

            # Si c'est un texte législatif, extraire les articles
            with open(fichier_path, 'r', encoding='utf-8') as f:
                texte = f.read()
            articles = processor.extract_articles(texte, doc_obj.titre)
            if articles and len(articles) > len(chunks):
                chunks = articles

            if not chunks:
                self.stdout.write(self.style.WARNING(f"    [!]  Aucun chunk extrait."))
                return

            # Ajouter les métadonnées du document
            meta = {
                'titre': doc_obj.titre,
                'type_doc': doc_obj.type_doc,
                'domaine': doc_obj.domaine,
                'reference': doc_obj.reference_off,
                'doc_id': str(doc_obj.id),
                'source': doc_obj.titre,
            }
            for chunk in chunks:
                chunk['metadata'].update(meta)

            # Embedder et indexer
            textes = [c['texte'] for c in chunks]
            embeddings = pipeline.embeddings.embed_texts(textes)

            if embeddings is not None:
                pipeline._assurer_index()
                pipeline.faiss_index.add(embeddings)
                pipeline.chunks_data.extend(chunks)
                pipeline._sauvegarder_index(str(settings.CAMLAW_INDEX_DIR))
                pipeline.index_charge = True

                # Mettre à jour la base de données
                from django.utils import timezone
                doc_obj.nb_chunks      = len(chunks)
                doc_obj.est_indexe     = True
                doc_obj.date_indexation = timezone.now()
                doc_obj.texte_extrait  = texte[:5000]
                doc_obj.save()

                self.stdout.write(self.style.SUCCESS(
                    f"    [OK] Indexé: {len(chunks)} chunks"
                ))
            else:
                self.stdout.write(self.style.WARNING("    [!]  Embeddings non disponibles."))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"    [X] Erreur indexation: {e}"))
            logger.exception(f"Erreur indexation {fichier_path}")

    def _creer_model_info(self):
        """Enregistre les informations du modèle de base."""
        from camlaw_app.models import ModelInfo, DocumentJuridique

        self.stdout.write('\n[AI]  Enregistrement info modèle...')
        nb_docs = DocumentJuridique.objects.filter(est_indexe=True).count()

        ModelInfo.objects.update_or_create(
            version='camlaw-base-v1.0',
            defaults={
                'nb_documents': nb_docs,
                'nb_tokens': 0,
                'est_actif': True,
                'notes': 'Modèle de base non fine-tuné. Lancez train_model pour le fine-tuning.',
                'parametres': {
                    'base_model': 'asi/gpt-fr-cased-small',
                    'fine_tuned': False,
                    'rag_enabled': True,
                    'embedding_model': 'paraphrase-multilingual-MiniLM-L12-v2',
                }
            }
        )
        self.stdout.write(self.style.SUCCESS("  [OK] ModelInfo enregistré"))

    # ??? CORPUS JURIDIQUE ????????????????????????????????????????????????????

    def _get_decret_94_199(self) -> str:
        return """DÉCRET N° 94/199 DU 07 OCTOBRE 1994
PORTANT STATUT GÉNÉRAL DE LA FONCTION PUBLIQUE DE L'ÉTAT
CAMEROUN

TITRE I — DISPOSITIONS GÉNÉRALES

ARTICLE 1 : Le présent décret porte Statut Général de la Fonction Publique de l'État. Il fixe les droits et obligations des fonctionnaires, les conditions de leur recrutement, de leur formation, de leur avancement, de leur discipline et de leur cessation d'activité.

ARTICLE 2 : Est fonctionnaire au sens du présent statut, toute personne nommée dans un emploi permanent de l'État et titularisée dans un grade de la hiérarchie administrative.

ARTICLE 3 : Les fonctionnaires de l'État forment le personnel des administrations publiques centrales et déconcentrées de l'État camerounais. Ils sont au service de la Nation et contribuent à la réalisation des missions de service public.

ARTICLE 4 : L'accès aux emplois civils de l'État est ouvert à tous les citoyens camerounais, sans distinction de sexe, dans les conditions définies par les lois et règlements en vigueur, notamment les conditions d'âge, de nationalité, d'aptitude physique et de moralité.

TITRE II — DROITS ET OBLIGATIONS DES FONCTIONNAIRES

ARTICLE 5 : Le fonctionnaire a droit à la rémunération comprenant le traitement de base, les indemnités et les allocations familiales. La rémunération est versée mensuellement.

ARTICLE 6 : Le fonctionnaire bénéficie de la protection de l'État contre les menaces, violences, voies de fait, injures ou diffamations dont il pourrait être victime à l'occasion des fonctions qu'il exerce.

ARTICLE 7 : Le fonctionnaire a droit :
- À un congé annuel avec solde dont la durée est fixée à trente (30) jours ouvrables par an ;
- À des congés de maternité, de maladie et de longue maladie dans les conditions prévues par les textes en vigueur ;
- Au remboursement des frais de transport et de déménagement lors de sa mutation.

ARTICLE 8 : Le fonctionnaire est tenu d'exercer personnellement ses fonctions avec conscience, diligence et probité. Il ne peut exercer à titre professionnel une activité privée lucrative, sous réserve des exceptions prévues par les lois et règlements.

ARTICLE 9 : Le fonctionnaire est tenu à la discrétion professionnelle et au secret professionnel pour tous les faits et informations dont il a connaissance dans l'exercice ou à l'occasion de l'exercice de ses fonctions.

ARTICLE 10 : Le fonctionnaire doit, dans l'exercice de ses fonctions, faire preuve de neutralité et d'impartialité. Il est soumis au principe de neutralité du service public.

TITRE III — RECRUTEMENT ET FORMATION

ARTICLE 11 : Le recrutement des fonctionnaires se fait par voie de concours, sauf dans les cas où les textes prévoient des modalités particulières. Les concours sont organisés par le Ministre chargé de la Fonction Publique ou par les ministères concernés, selon des modalités définies par arrêté.

ARTICLE 12 : Nul ne peut être nommé fonctionnaire si, notamment :
1° Il n'est pas de nationalité camerounaise ;
2° Il ne jouit de ses droits civiques ;
3° Son casier judiciaire (bulletin n° 3) porte des mentions incompatibles avec l'exercice des fonctions ;
4° Il se trouve en position irrégulière au regard des obligations du service national ;
5° Il ne remplit pas les conditions d'aptitude physique exigées pour l'exercice des fonctions.

ARTICLE 13 : La nomination à un emploi permanent est suivie d'une période de stage d'une durée d'un (1) an. À l'expiration du stage, le stagiaire est soit titularisé, soit licencié.

ARTICLE 14 : La formation initiale et la formation continue constituent un droit pour le fonctionnaire et une obligation pour l'administration. Elles sont assurées notamment par l'École Nationale d'Administration et de Magistrature (ENAM) et les écoles de formation professionnelle.

TITRE IV — CARRIÈRE ET AVANCEMENT

ARTICLE 15 : La hiérarchie des fonctionnaires est organisée en catégories, en grades et en échelons. Les catégories sont désignées par les lettres A, B, C, D et E.

ARTICLE 16 : Catégorie A : cadres supérieurs (formation universitaire du niveau de la maîtrise ou du master). Catégorie B : cadres moyens (baccalauréat + formation professionnelle). Catégorie C : agents d'exécution qualifiés (BEPC ou équivalent). Catégorie D : agents d'exécution (CEP ou équivalent). Catégorie E : agents d'exécution non qualifiés.

ARTICLE 17 : L'avancement de grade a lieu au choix, à l'ancienneté ou à l'ancienneté accélérée selon les modalités fixées par les statuts particuliers. Il est conditionné par une notation satisfaisante.

ARTICLE 18 : La notation des fonctionnaires est annuelle. Elle comprend une appréciation chiffrée sur vingt (20) points et une appréciation littérale. Elle est arrêtée par le chef hiérarchique direct après avis du chef de service.

ARTICLE 19 : L'avancement d'échelon a lieu de façon automatique tous les deux (2) ans, sous réserve que la notation soit satisfaisante (au moins 10/20).

ARTICLE 20 : La promotion de corps ou de cadre est subordonnée à l'accomplissement d'un stage de formation approprié et à la réussite à un examen professionnel.

TITRE V — POSITIONS DES FONCTIONNAIRES

ARTICLE 21 : Le fonctionnaire est placé dans l'une des positions suivantes :
1° En activité : il exerce effectivement ses fonctions ;
2° En détachement : il est placé hors de son corps d'origine pour exercer une autre activité ;
3° En disponibilité : il est placé hors de son corps d'origine pour convenance personnelle ou raisons familiales ;
4° Sous les drapeaux : il effectue ses obligations militaires.

ARTICLE 22 : Le détachement est la position du fonctionnaire placé hors de son corps d'origine mais continuant à bénéficier, dans ce corps, de ses droits à l'avancement et à la retraite. Il est prononcé par décret du Président de la République ou arrêté du Ministre concerné, selon les cas.

ARTICLE 23 : Le détachement peut être accordé :
1° Pour l'exercice d'une fonction publique élective ;
2° Pour exercer les fonctions de membre du gouvernement ;
3° Pour exercer un emploi dans une organisation internationale ou un État étranger ;
4° Pour l'exercice d'une activité d'intérêt général dans le secteur privé, avec l'accord de l'administration.

ARTICLE 24 : La durée du détachement ne peut excéder cinq (5) ans. Il peut être renouvelé dans les mêmes formes. À l'expiration du détachement, le fonctionnaire est réintégré de droit dans son corps d'origine.

ARTICLE 25 : La mise en disponibilité peut être accordée :
1° Pour suivre son conjoint tenu de résider en un lieu éloigné ;
2° Pour donner des soins à un enfant ou à un ascendant malade ;
3° Pour se consacrer à des études ou des recherches présentant un intérêt général ;
4° Pour convenance personnelle.

TITRE VI — DISCIPLINE

ARTICLE 26 : Toute faute commise par un fonctionnaire dans l'exercice ou à l'occasion de l'exercice de ses fonctions l'expose à une sanction disciplinaire, sans préjudice, le cas échéant, des peines prévues par la loi pénale.

ARTICLE 27 : Les sanctions disciplinaires applicables aux fonctionnaires sont réparties en quatre (4) groupes :

Premier groupe (sanctions légères) :
- L'avertissement ;
- Le blâme.

Deuxième groupe (sanctions intermédiaires) :
- La radiation du tableau d'avancement ;
- L'abaissement d'échelon ;
- L'exclusion temporaire de fonctions pour une durée de un (1) à quinze (15) jours.

Troisième groupe (sanctions graves) :
- La rétrogradation ;
- L'exclusion temporaire de fonctions pour une durée de seize (16) jours à six (6) mois.

Quatrième groupe (sanctions très graves) :
- La mise à la retraite d'office ;
- La révocation.

ARTICLE 28 : Les sanctions du premier groupe sont prononcées par décision du chef hiérarchique, après consultation de l'intéressé. Les sanctions du deuxième et troisième groupes sont prononcées par décision du Ministre compétent, après avis du conseil de discipline. Les sanctions du quatrième groupe sont prononcées par décret du Président de la République.

ARTICLE 29 : La procédure disciplinaire garantit les droits de la défense. Le fonctionnaire doit être mis en mesure de prendre connaissance du dossier et de présenter ses observations écrites ou orales avant toute sanction des deuxième, troisième et quatrième groupes.

ARTICLE 30 : Le conseil de discipline comprend :
- Un représentant du Ministre chargé de la Fonction Publique (président) ;
- Deux représentants de l'administration ;
- Deux représentants élus du personnel.

TITRE VII — CESSATION DÉFINITIVE DES FONCTIONS

ARTICLE 31 : La cessation définitive de fonctions entraînant la perte de la qualité de fonctionnaire résulte :
1° De l'admission à la retraite ;
2° De la démission régulièrement acceptée ;
3° Du licenciement ;
4° De la révocation.

ARTICLE 32 : La démission est la décision prise librement par le fonctionnaire de quitter définitivement le service. Elle doit être présentée par écrit et ne prend effet qu'après acceptation par l'autorité investie du pouvoir de nomination.

TITRE VIII — RETRAITE

ARTICLE 33 : Tout fonctionnaire a droit, dans les conditions fixées par les lois et règlements en vigueur, à une pension de retraite servie par la Caisse Nationale de Prévoyance Sociale (CNPS) ou tout autre organisme compétent.

ARTICLE 34 : L'admission à la retraite est prononcée :
1° D'office, lorsque le fonctionnaire a atteint la limite d'âge fixée par les textes en vigueur ;
2° Sur demande du fonctionnaire, lorsqu'il remplit les conditions de durée de service et d'âge requises ;
3° D'office, pour invalidité permanente reconnue par le conseil médical compétent.

ARTICLE 35 : La limite d'âge pour l'admission à la retraite des fonctionnaires des catégories A et B est fixée à cinquante-cinq (55) ans. Pour les fonctionnaires des catégories C, D et E, cette limite est fixée à cinquante (50) ans. Des exceptions peuvent être accordées par dérogation spéciale du Président de la République.

ARTICLE 36 : Le fonctionnaire qui a accompli une durée de service d'au moins quinze (15) ans peut, sur sa demande, être admis à la retraite avant la limite d'âge, sous réserve de remplir les conditions prévues par les textes relatifs aux pensions de retraite.

ARTICLE 37 : Le fonctionnaire atteint par la limite d'âge est admis d'office à la retraite par décret. Aucune prolongation d'activité n'est possible sauf dérogation accordée par le Président de la République dans les cas limitativement prévus par les textes.

TITRE IX — DISPOSITIONS FINALES ET TRANSITOIRES

ARTICLE 38 : Les fonctionnaires actuellement en service à la date de publication du présent décret sont, à la date d'entrée en vigueur du présent statut, intégrés dans les corps, grades et échelons correspondant à leur situation actuelle.

ARTICLE 39 : Sont abrogées toutes dispositions antérieures contraires au présent décret, notamment le Décret N° 78/484 du 9 novembre 1978 portant Statut Général de la Fonction Publique et ses modificatifs.

ARTICLE 40 : Le présent décret, qui abroge toutes les dispositions antérieures contraires, sera enregistré, publié suivant la procédure d'urgence, et inséré au Journal Officiel en français et en anglais. /—

Yaoundé, le 07 Octobre 1994
Le Président de la République
PAUL BIYA
"""

    def _get_code_travail(self) -> str:
        return """CODE DU TRAVAIL DU CAMEROUN
LOI N° 92/007 DU 14 AOÛT 1992

TITRE I — DISPOSITIONS GÉNÉRALES

ARTICLE 1 : Le présent code régit les relations entre employeurs et travailleurs résultant des contrats de travail conclus pour être exécutés sur le territoire de la République du Cameroun.

ARTICLE 2 : Est travailleur au sens du présent code, quelles que soient sa nationalité et sa race, toute personne qui s'est engagée à mettre son activité professionnelle, moyennant rémunération, sous la direction et l'autorité d'une autre personne physique ou morale, publique ou privée, appelée employeur.

TITRE II — LE CONTRAT DE TRAVAIL

ARTICLE 24 : Le contrat de travail peut être conclu pour une durée indéterminée, pour une durée déterminée, ou pour un travail déterminé. Le contrat à durée déterminée ne peut excéder deux (2) ans, renouvellement compris.

ARTICLE 25 : Tout contrat de travail doit être constaté par écrit en autant d'exemplaires qu'il y a de parties, plus un (1) exemplaire destiné à l'Inspecteur du Travail. Il est rédigé en langue française ou anglaise ou dans les deux langues.

TITRE III — DURÉE DU TRAVAIL ET CONGÉS

ARTICLE 80 : La durée légale du travail est de quarante (40) heures par semaine pour les entreprises non agricoles et de quarante-huit (48) heures par semaine pour les entreprises agricoles.

ARTICLE 81 : Tout travailleur a droit à un congé payé annuel de 1,5 jour ouvrable par mois de service effectif, soit dix-huit (18) jours par an au minimum.

TITRE IV — LICENCIEMENT

ARTICLE 34 : Le licenciement d'un travailleur ne peut intervenir que pour un motif valable lié à l'aptitude ou à la conduite du travailleur, ou fondé sur les nécessités du fonctionnement de l'entreprise.

ARTICLE 35 : Le préavis est obligatoire avant tout licenciement. Sa durée varie selon la catégorie professionnelle : un (1) mois pour les ouvriers et employés, trois (3) mois pour les cadres moyens, et six (6) mois pour les cadres supérieurs.

ARTICLE 36 : En cas de licenciement abusif, l'employeur est condamné à verser au travailleur une indemnité dont le montant est fixé par le tribunal, sans que cette indemnité puisse être inférieure à trois (3) mois de salaire brut.

TITRE V — SÉCURITÉ SOCIALE

ARTICLE 92 : Tout employeur est tenu d'immatriculer ses travailleurs à la Caisse Nationale de Prévoyance Sociale (CNPS) dans les huit (8) jours qui suivent leur prise de service. Les cotisations patronales sont fixées à 16,2% du salaire brut plafonné.
"""

    def _get_jurisprudence_qa(self) -> str:
        return """QUESTIONS ET RÉPONSES — JURISPRUDENCE FONCTION PUBLIQUE CAMEROUNAISE

<question>Quelle est la limite d'âge pour la retraite d'un fonctionnaire de catégorie A au Cameroun ?</question>
<reponse>Selon l'article 35 du Décret N° 94/199 du 07 octobre 1994 portant Statut Général de la Fonction Publique, la limite d'âge pour l'admission à la retraite des fonctionnaires des catégories A et B est fixée à cinquante-cinq (55) ans. Pour les fonctionnaires des catégories C, D et E, cette limite est fixée à cinquante (50) ans. Des exceptions peuvent être accordées par dérogation spéciale du Président de la République.</reponse>
<reference>Décret N° 94/199, Art. 35, Titre VIII — Retraite</reference>

<question>Quelles sont les sanctions disciplinaires applicables à un fonctionnaire camerounais ?</question>
<reponse>Selon l'article 27 du Décret N° 94/199, les sanctions disciplinaires sont réparties en quatre groupes : Premier groupe (légères) : avertissement et blâme. Deuxième groupe (intermédiaires) : radiation du tableau d'avancement, abaissement d'échelon, exclusion temporaire de 1 à 15 jours. Troisième groupe (graves) : rétrogradation, exclusion temporaire de 16 jours à 6 mois. Quatrième groupe (très graves) : mise à la retraite d'office et révocation.</reponse>
<reference>Décret N° 94/199, Art. 27, Titre VI — Discipline</reference>

<question>Comment se déroule le recrutement dans la fonction publique camerounaise ?</question>
<reponse>Conformément à l'article 11 du Décret N° 94/199, le recrutement des fonctionnaires se fait par voie de concours organisés par le Ministre chargé de la Fonction Publique ou par les ministères concernés. La nomination est suivie d'une période de stage d'un (1) an. À l'expiration du stage, le stagiaire est soit titularisé, soit licencié (Art. 13). Les conditions de recrutement incluent : nationalité camerounaise, jouissance des droits civiques, casier judiciaire vierge, aptitude physique (Art. 12).</reponse>
<reference>Décret N° 94/199, Art. 11-13, Titre III — Recrutement</reference>

<question>Quels sont les droits fondamentaux d'un fonctionnaire camerounais ?</question>
<reponse>Selon les articles 5 à 7 du Décret N° 94/199, le fonctionnaire camerounais bénéficie des droits suivants : droit à la rémunération (traitement de base, indemnités, allocations familiales) ; protection de l'État contre les menaces et violences lors de l'exercice de ses fonctions ; congé annuel payé de 30 jours ouvrables ; congés de maternité, de maladie et de longue maladie ; remboursement des frais de transport lors des mutations ; droit à la formation continue (Art. 14) ; droit à la pension de retraite (Art. 33).</reponse>
<reference>Décret N° 94/199, Art. 5-7, 14, 33, Titre II et VIII</reference>

<question>Comment se passe un détachement dans la fonction publique camerounaise ?</question>
<reponse>Selon les articles 22 à 24 du Décret N° 94/199, le détachement est la position du fonctionnaire placé hors de son corps d'origine mais continuant à bénéficier dans ce corps de ses droits à l'avancement et à la retraite. Il est prononcé par décret du Président de la République ou arrêté ministériel. Il peut être accordé pour : l'exercice d'une fonction publique élective, les fonctions de membre du gouvernement, un emploi dans une organisation internationale, ou une activité d'intérêt général. La durée ne peut excéder 5 ans, renouvelable. À l'expiration, le fonctionnaire est réintégré de droit dans son corps d'origine.</reponse>
<reference>Décret N° 94/199, Art. 22-24, Titre V — Positions des Fonctionnaires</reference>

<question>Quelles sont les obligations d'un fonctionnaire camerounais ?</question>
<reponse>Selon les articles 8 à 10 du Décret N° 94/199, le fonctionnaire est tenu : d'exercer personnellement ses fonctions avec conscience, diligence et probité (Art. 8) ; de ne pas exercer à titre professionnel une activité privée lucrative sans autorisation (Art. 8) ; au secret professionnel et à la discrétion pour tous les faits connus dans l'exercice de ses fonctions (Art. 9) ; à la neutralité et à l'impartialité dans l'exercice de ses fonctions (Art. 10).</reponse>
<reference>Décret N° 94/199, Art. 8-10, Titre II — Obligations des Fonctionnaires</reference>

<question>Quelle est la durée du contrat de travail à durée déterminée au Cameroun ?</question>
<reponse>Selon l'article 24 du Code du Travail camerounais (Loi N° 92/007 du 14 août 1992), le contrat à durée déterminée ne peut excéder deux (2) ans, renouvellement compris. Au-delà de cette durée ou après deux renouvellements, le contrat est réputé être à durée indéterminée.</reponse>
<reference>Code du Travail, Art. 24, Loi N° 92/007 du 14/08/1992</reference>
"""
