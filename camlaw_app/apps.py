"""
CamLaw AI Assistant — AppConfig avec pré-chargement LLM + RAG en thread daemon
"""
import os
import sys
import threading
import logging

from django.apps import AppConfig

logger = logging.getLogger('camlaw')

SKIP_COMMANDS = {
    'migrate', 'makemigrations', 'collectstatic', 'shell',
    'test', 'createsuperuser', 'setup_demo_data',
    'train_model', 'index_documents', 'check', 'showmigrations',
    'sqlmigrate', 'dbshell', 'inspectdb', 'help',
}


def _preload_ai():
    """Pré-charge LLM et pipeline RAG dans un thread daemon."""
    import time

    time.sleep(1)  # Laisser Django finir de démarrer

    for attempt in range(3):
        try:
            logger.info(f"CamLaw: Pré-chargement IA (tentative {attempt + 1}/3)...")
            from camlaw_engine.rag_pipeline import RAGPipeline
            pipeline = RAGPipeline.get_instance()

            # Ne pas ré-initialiser si déjà prêt
            if pipeline.is_ready() and pipeline.llm and pipeline.llm.is_loaded():
                logger.info("CamLaw: Pipeline IA déjà prêt.")
                return

            pipeline.initialize()

            if pipeline.is_ready():
                llm_ok = pipeline.llm.is_loaded() if pipeline.llm else False
                rag_ok = pipeline.index_charge
                logger.info(f"CamLaw: Pipeline IA pret — LLM={llm_ok}, RAG={rag_ok}, chunks={len(pipeline.chunks_data)}")
                return

            logger.warning(f"CamLaw: Pipeline non pret apres tentative {attempt + 1}/3")
        except Exception as exc:
            import traceback
            logger.warning(f"CamLaw: Tentative {attempt + 1}/3 echouee — {exc}")
            logger.debug(traceback.format_exc())
        time.sleep(2)

    logger.warning("CamLaw: Pré-chargement IA echoue apres 3 tentatives — mode degrade.")


class CamlawAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'camlaw_app'
    verbose_name = 'CamLaw Application'

    def ready(self):
        # Ignorer certaines commandes de management
        argv = sys.argv
        if len(argv) >= 2 and argv[1] in SKIP_COMMANDS:
            logger.debug(f"CamLaw: Skip IA pour commande '{argv[1]}'")
            return
        if 'test' in argv:
            return

        # Avec StatReloader Django, deux processus tournent :
        #   - watcher (parent)   : surveille les fichiers, RUN_MAIN non défini
        #   - serveur HTTP (fils): gère les requêtes,      RUN_MAIN='true'
        # En mode --noreload : un seul processus, RUN_MAIN non défini.
        # On charge l'IA uniquement dans le serveur HTTP (RUN_MAIN='true')
        # ou en mode --noreload (pas de StatReloader).
        run_main = os.environ.get('RUN_MAIN')   # 'true' si serveur HTTP, None si watcher/noreload
        noreload = '--noreload' in argv

        # Charger l'IA si : serveur HTTP  OU  noreload explicite
        # Ignorer si : watcher StatReloader (RUN_MAIN absent, mais noreload aussi absent)
        should_load_ai = (run_main == 'true') or noreload

        if should_load_ai:
            thread = threading.Thread(target=_preload_ai, daemon=True, name='CamLaw-AI-Loader')
            thread.start()
            logger.info("CamLaw: Thread IA demarré en arrière-plan.")
