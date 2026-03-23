"""
CamLaw AI Assistant — Indexation FAISS des documents
Usage : python manage.py index_documents [--rebuild] [--doc-id ID]
"""
import logging
from pathlib import Path

from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('camlaw')


class Command(BaseCommand):
    help = 'Indexe les documents juridiques dans l\'index FAISS'

    def add_arguments(self, parser):
        parser.add_argument('--rebuild',  action='store_true', help='Reconstruire l\'index depuis zéro')
        parser.add_argument('--doc-id',   type=int, default=None, help='Indexer un document spécifique par ID')

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n?  CamLaw — Indexation FAISS\n'))

        from camlaw_app.models import DocumentJuridique
        from camlaw_engine.rag_pipeline import RAGPipeline

        # Initialiser le pipeline
        self.stdout.write("?  Initialisation du pipeline IA...")
        pipeline = RAGPipeline.get_instance()
        pipeline.initialize()

        if options['rebuild']:
            self.stdout.write("?  Reconstruction de l'index depuis zéro...")
            pipeline.faiss_index = None
            pipeline.chunks_data = []
            pipeline.index_charge = False

        if options['doc_id']:
            # Indexer un document spécifique
            try:
                doc = DocumentJuridique.objects.get(id=options['doc_id'])
                self._indexer_document(pipeline, doc)
            except DocumentJuridique.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"?  Document ID={options['doc_id']} introuvable."))
        else:
            # Indexer tous les documents non indexés (ou tous si rebuild)
            qs = DocumentJuridique.objects.all() if options['rebuild'] else \
                 DocumentJuridique.objects.filter(est_indexe=False)

            docs = list(qs)
            if not docs:
                self.stdout.write("??   Aucun document à indexer.")
                return

            self.stdout.write(f"?  {len(docs)} document(s) à indexer...")
            for doc in docs:
                self._indexer_document(pipeline, doc)

        # Statistiques finales
        total = len(pipeline.chunks_data)
        self.stdout.write(self.style.SUCCESS(f"\n?  Indexation terminée — {total} chunks dans l'index FAISS"))

    def _indexer_document(self, pipeline, doc):
        """Indexe un seul document."""
        self.stdout.write(f"\n  ?  {doc.titre[:60]}...")

        if not doc.fichier_pdf:
            self.stdout.write(self.style.WARNING("    ?  Pas de fichier PDF associé."))
            return

        chemin = doc.fichier_pdf.path
        if not Path(chemin).exists():
            self.stdout.write(self.style.WARNING(f"    ?  Fichier introuvable: {chemin}"))
            return

        try:
            meta = {
                'titre':     doc.titre,
                'type_doc':  doc.type_doc,
                'domaine':   doc.domaine,
                'reference': doc.reference_off,
                'doc_id':    str(doc.id),
                'source':    doc.titre,
            }
            nb_chunks = pipeline.add_document(chemin, meta)

            doc.nb_chunks       = nb_chunks
            doc.est_indexe      = True
            doc.date_indexation = timezone.now()
            doc.save()

            self.stdout.write(self.style.SUCCESS(f"    ?  {nb_chunks} chunks indexés"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"    ?  Erreur: {e}"))
            logger.exception(f"Erreur indexation {doc.id}")
