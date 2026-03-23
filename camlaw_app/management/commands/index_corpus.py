"""
CamLaw AI Assistant — Indexation FAISS du corpus .txt
Usage : python manage.py index_corpus [--rebuild]

Indexe tous les fichiers .txt du dossier corpus_juridique/ dans l'index FAISS,
sans avoir besoin de documents dans la base de données.
"""
import json
import logging
from pathlib import Path

from django.core.management.base import BaseCommand
from django.conf import settings

logger = logging.getLogger('camlaw')

# Métadonnées par fichier corpus
CORPUS_META = {
    'decret_94_199_fp.txt': {
        'source':    'Décret N° 94/199 du 07 Octobre 1994',
        'type_doc':  'decret',
        'domaine':   'FONCTION_PUBLIQUE',
        'reference': 'Décret N° 94/199',
        'titre':     'Statut Général de la Fonction Publique',
    },
    'decret_94_199_complet.txt': {
        'source':    'Décret N° 94/199 du 07 Octobre 1994 (Complet)',
        'type_doc':  'decret',
        'domaine':   'FONCTION_PUBLIQUE',
        'reference': 'Décret N° 94/199',
        'titre':     'Statut Général de la Fonction Publique — Version complète',
    },
    'code_travail_cameroun.txt': {
        'source':    'Code du Travail du Cameroun — Loi N° 92/007',
        'type_doc':  'code',
        'domaine':   'DROIT_TRAVAIL',
        'reference': 'Loi N° 92/007',
        'titre':     'Code du Travail camerounais',
    },
    'code_penal_cameroun.txt': {
        'source':    'Code Pénal du Cameroun — Loi N° 2016/007',
        'type_doc':  'code',
        'domaine':   'DROIT_PENAL',
        'reference': 'Loi N° 2016/007',
        'titre':     'Code Pénal camerounais',
    },
    'constitution_cameroun.txt': {
        'source':    'Constitution du Cameroun — Loi n°96/06 (révisée 2008)',
        'type_doc':  'loi',
        'domaine':   'DROIT_CONSTITUTIONNEL',
        'reference': 'Loi n°96/06 du 18 janvier 1996',
        'titre':     'Constitution de la République du Cameroun (version complète)',
    },
    'questions_reponses_fp.txt': {
        'source':    'Q&A — Fonction Publique Camerounaise',
        'type_doc':  'jurisprudence',
        'domaine':   'FONCTION_PUBLIQUE',
        'reference': 'Jurisprudence FP',
        'titre':     'Questions-Réponses Fonction Publique',
    },
    'questions_reponses_citoyens.txt': {
        'source':    'Q&A — Droits des Citoyens Camerounais',
        'type_doc':  'jurisprudence',
        'domaine':   'DROIT_CIVIL',
        'reference': 'Jurisprudence Citoyens',
        'titre':     'Questions-Réponses Droits Citoyens',
    },
    'questions_reponses_penal_civil.txt': {
        'source':    'Q&A — Droit Pénal et Civil Camerounais',
        'type_doc':  'jurisprudence',
        'domaine':   'DROIT_PENAL',
        'reference': 'Jurisprudence Pénal-Civil',
        'titre':     'Questions-Réponses Droit Pénal et Civil',
    },
    'questions_reponses_decret_94_199.txt': {
        'source':    'Q&A — Décret N° 94/199 Fonction Publique',
        'type_doc':  'jurisprudence',
        'domaine':   'FONCTION_PUBLIQUE',
        'reference': 'Décret N° 94/199',
        'titre':     'Questions-Réponses Statut Général Fonction Publique',
    },
    'questions_reponses_foncier_civil.txt': {
        'source':    'Q&A — Droit Foncier et Civil Camerounais',
        'type_doc':  'jurisprudence',
        'domaine':   'DROIT_FONCIER',
        'reference': 'Droit Foncier Cameroun',
        'titre':     'Questions-Réponses Droit Foncier et Civil',
    },
    'questions_reponses_constitution_gouvernement.txt': {
        'source':    'Q&A — Constitution et Gouvernement du Cameroun',
        'type_doc':  'jurisprudence',
        'domaine':   'DROIT_CONSTITUTIONNEL',
        'reference': 'Constitution 1996',
        'titre':     'Questions-Réponses Constitution et Gouvernement',
    },
}


class Command(BaseCommand):
    help = 'Indexe tous les fichiers .txt du corpus juridique dans FAISS'

    def add_arguments(self, parser):
        parser.add_argument(
            '--rebuild',
            action='store_true',
            help='Reconstruire l\'index depuis zéro (efface l\'index existant)',
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\nCamLaw -- Indexation Corpus TXT\n'))

        from camlaw_engine.rag_pipeline import RAGPipeline

        # Initialiser le pipeline
        self.stdout.write('Initialisation du pipeline IA...')
        pipeline = RAGPipeline.get_instance()
        pipeline.initialize()

        if not pipeline.embeddings.is_loaded():
            self.stdout.write(self.style.ERROR('ERREUR: Embeddings non charges -- abandon.'))
            return

        # Si rebuild : vider l'index
        if options['rebuild']:
            self.stdout.write('Reconstruction depuis zero...')
            import faiss
            pipeline.faiss_index = faiss.IndexFlatIP(pipeline.embeddings.dimension)
            pipeline.chunks_data = []
            pipeline.index_charge = False

        # Scanner le corpus
        corpus_dir = Path(settings.CORPUS_DIR)
        if not corpus_dir.exists():
            self.stdout.write(self.style.ERROR(f'ERREUR: Dossier corpus introuvable: {corpus_dir}'))
            return

        fichiers = list(corpus_dir.rglob('*.txt'))
        if not fichiers:
            self.stdout.write(self.style.WARNING('ATTENTION: Aucun fichier .txt trouve dans le corpus.'))
            return

        self.stdout.write(f'{len(fichiers)} fichier(s) trouve(s) dans {corpus_dir}\n')

        total_chunks = 0
        fichiers_deja_indexes = set()

        # Identifier les fichiers déjà dans l'index si pas rebuild
        if not options['rebuild'] and pipeline.chunks_data:
            for chunk in pipeline.chunks_data:
                chemin = chunk.get('metadata', {}).get('chemin', '')
                if chemin:
                    fichiers_deja_indexes.add(chemin)
            self.stdout.write(f'{len(pipeline.chunks_data)} chunks deja en index.')

        for fichier in sorted(fichiers):
            nom = fichier.name
            chemin_str = str(fichier)

            # Skip si déjà indexé (sauf rebuild)
            if not options['rebuild'] and chemin_str in fichiers_deja_indexes:
                self.stdout.write(f'  [OK] {nom} -- deja indexe, ignore.')
                continue

            # Récupérer les métadonnées
            meta = CORPUS_META.get(nom, {})
            if not meta:
                meta = {
                    'source':    nom,
                    'type_doc':  'corpus',
                    'domaine':   'GENERAL',
                    'reference': nom,
                    'titre':     nom,
                }

            self.stdout.write(f'\n  >> {nom}')
            try:
                nb = pipeline.add_document(chemin_str, meta)
                total_chunks += nb
                self.stdout.write(self.style.SUCCESS(f'     {nb} chunks indexes'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'     Erreur: {e}'))
                logger.exception(f'Erreur indexation corpus {nom}')

        # Statistiques finales
        total_index = len(pipeline.chunks_data)
        self.stdout.write(self.style.SUCCESS(
            f'\nIndexation terminee !\n'
            f'   Nouveaux chunks : {total_chunks}\n'
            f'   Total dans index : {total_index}\n'
        ))

        # Afficher le registre
        registry_path = Path(settings.CAMLAW_INDEX_DIR) / 'documents_registry.json'
        if registry_path.exists():
            with open(registry_path, encoding='utf-8') as f:
                registry = json.load(f)
            self.stdout.write('\nRegistre des documents :')
            for src, nb in registry.items():
                self.stdout.write(f'  {src[:60]:<60} {nb:>4} chunks')
