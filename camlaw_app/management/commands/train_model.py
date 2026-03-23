"""
CamLaw AI Assistant — Fine-tuning GPT-2 sur corpus juridique camerounais
Usage : python manage.py train_model --epochs 5 --batch-size 4 [--gpu]
"""
import os
import sys
import logging
from pathlib import Path
from datetime import datetime

from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('camlaw')


class Command(BaseCommand):
    help = 'Fine-tuning du modèle LLM GPT-2 sur corpus juridique camerounais'

    def add_arguments(self, parser):
        parser.add_argument('--epochs',     type=int,   default=3,     help='Nombre d\'époques (défaut: 3)')
        parser.add_argument('--batch-size', type=int,   default=4,     help='Taille du batch (défaut: 4)')
        parser.add_argument('--lr',         type=float, default=2e-5,  help='Learning rate (défaut: 2e-5)')
        parser.add_argument('--max-length', type=int,   default=512,   help='Longueur max tokens (défaut: 512)')
        parser.add_argument('--gpu',        action='store_true',        help='Utiliser GPU si disponible')
        parser.add_argument('--output-dir', type=str,   default=None,  help='Répertoire de sortie')
        parser.add_argument('--warmup',     type=int,   default=500,   help='Warmup steps (défaut: 500)')

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n?  CamLaw — Fine-tuning LLM\n'))
        self.stdout.write(f"?  Paramètres:")
        self.stdout.write(f"    Époques      : {options['epochs']}")
        self.stdout.write(f"    Batch size   : {options['batch_size']}")
        self.stdout.write(f"    Learning rate: {options['lr']}")
        self.stdout.write(f"    Max length   : {options['max_length']}")
        self.stdout.write(f"    GPU          : {options['gpu']}")

        # Vérifier les dépendances
        try:
            import torch
            import transformers
            import datasets
            self.stdout.write(self.style.SUCCESS(f"\n?  PyTorch {torch.__version__} disponible"))
            if torch.cuda.is_available() and options['gpu']:
                self.stdout.write(self.style.SUCCESS(f"?  GPU: {torch.cuda.get_device_name(0)}"))
            else:
                self.stdout.write("?  Mode CPU (sans GPU)")
        except ImportError as e:
            self.stdout.write(self.style.ERROR(f"?  Dépendance manquante: {e}"))
            self.stdout.write("Installez: pip install torch transformers datasets accelerate")
            return

        # Charger le corpus
        corpus = self._charger_corpus()
        if not corpus:
            self.stdout.write(self.style.ERROR("?  Corpus vide. Lancez d'abord: python manage.py setup_demo_data"))
            return

        self.stdout.write(f"\n?  Corpus: {len(corpus)} textes chargés")
        total_chars = sum(len(t) for t in corpus)
        self.stdout.write(f"    Total: {total_chars:,} caractères")

        # Lancer le fine-tuning
        output_dir = options['output_dir'] or str(settings.CAMLAW_MODEL_DIR)
        success = self._fine_tune(corpus, options, output_dir)

        if success:
            self._enregistrer_modele(options, output_dir, len(corpus))
            self.stdout.write(self.style.SUCCESS(f"\n?  Fine-tuning terminé ! Modèle sauvegardé: {output_dir}"))
        else:
            self.stdout.write(self.style.ERROR("\n?  Fine-tuning échoué. Consultez les logs."))

    def _charger_corpus(self):
        """Charge tous les fichiers texte du corpus juridique."""
        corpus_dir = settings.CORPUS_DIR
        textes = []

        for ext in ['**/*.txt']:
            for chemin in Path(corpus_dir).glob(ext):
                try:
                    contenu = chemin.read_text(encoding='utf-8', errors='replace')
                    if len(contenu) > 100:
                        textes.append(contenu)
                        self.stdout.write(f"  ?  {chemin.name}: {len(contenu):,} chars")
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f"  ?  {chemin.name}: {e}"))

        return textes

    def _fine_tune(self, corpus, options, output_dir):
        """Lance le fine-tuning HuggingFace Transformers."""
        try:
            import torch
            from transformers import (
                AutoModelForCausalLM,
                AutoTokenizer,
                TrainingArguments,
                Trainer,
                DataCollatorForLanguageModeling,
            )
            from datasets import Dataset

            model_name = settings.LLM_BASE_MODEL
            max_length = options['max_length']
            use_gpu    = options['gpu'] and torch.cuda.is_available()
            device     = 'cuda' if use_gpu else 'cpu'

            self.stdout.write(f"\n?  Chargement modèle de base: {model_name}")

            # Charger tokenizer
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token

            # Ajouter tokens spéciaux CamLaw
            from camlaw_engine.tokenizer_cam import SPECIAL_TOKENS
            tokenizer.add_special_tokens(SPECIAL_TOKENS)

            # Charger modèle
            model = AutoModelForCausalLM.from_pretrained(model_name)
            model.resize_token_embeddings(len(tokenizer))
            model.to(device)

            self.stdout.write(f"?  Modèle chargé sur {device.upper()}")

            # Préparer le dataset
            self.stdout.write("?  Préparation du dataset...")
            texte_complet = '\n\n'.join(corpus)

            def tokenize(examples):
                return tokenizer(
                    examples['text'],
                    truncation=True,
                    max_length=max_length,
                    padding='max_length',
                )

            # Découper le corpus en blocs
            blocs = []
            step = max_length * 4  # ~4 chars par token approximation
            for i in range(0, len(texte_complet), step):
                bloc = texte_complet[i:i + step]
                if len(bloc) > 100:
                    blocs.append({'text': bloc})

            self.stdout.write(f"?  {len(blocs)} blocs d'entraînement")

            # Split train/validation 90/10
            split = max(1, int(len(blocs) * 0.1))
            train_data = blocs[split:]
            val_data   = blocs[:split]

            train_dataset = Dataset.from_list(train_data)
            val_dataset   = Dataset.from_list(val_data)

            train_tokenized = train_dataset.map(tokenize, batched=True, remove_columns=['text'])
            val_tokenized   = val_dataset.map(tokenize, batched=True, remove_columns=['text'])

            data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)

            # Arguments d'entraînement
            Path(output_dir).mkdir(parents=True, exist_ok=True)

            training_args = TrainingArguments(
                output_dir=output_dir,
                num_train_epochs=options['epochs'],
                per_device_train_batch_size=options['batch_size'],
                per_device_eval_batch_size=options['batch_size'],
                warmup_steps=options['warmup'],
                learning_rate=options['lr'],
                weight_decay=0.01,
                gradient_accumulation_steps=8,
                fp16=(use_gpu and torch.cuda.is_available()),
                evaluation_strategy='epoch',
                save_strategy='epoch',
                load_best_model_at_end=True,
                logging_steps=50,
                logging_dir=str(Path(output_dir) / 'logs'),
                report_to='none',
                overwrite_output_dir=True,
            )

            # Callback pour logger la progression
            from transformers import TrainerCallback

            class CamLawProgressCallback(TrainerCallback):
                def __init__(self, cmd):
                    self.cmd = cmd

                def on_epoch_begin(self, args, state, control, **kwargs):
                    epoch = int(state.epoch) + 1 if state.epoch else 1
                    self.cmd.stdout.write(
                        f"\n?  Époque {epoch}/{args.num_train_epochs}"
                    )

                def on_log(self, args, state, control, logs=None, **kwargs):
                    if logs:
                        loss = logs.get('loss', logs.get('eval_loss', ''))
                        if loss:
                            self.cmd.stdout.write(f"  Loss: {loss:.4f}")

            trainer = Trainer(
                model=model,
                args=training_args,
                train_dataset=train_tokenized,
                eval_dataset=val_tokenized,
                data_collator=data_collator,
                callbacks=[CamLawProgressCallback(self)],
            )

            self.stdout.write(f"\n?  Début du fine-tuning ({options['epochs']} époques)...")
            self.stdout.write("?   Durée estimée: 30 min - 4h selon CPU/GPU\n")

            trainer.train()

            # Sauvegarder le modèle final
            trainer.save_model(output_dir)
            tokenizer.save_pretrained(output_dir)
            self.stdout.write(f"\n?  Modèle sauvegardé: {output_dir}")
            return True

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"\n?  Erreur fine-tuning: {e}"))
            logger.exception("Erreur fine-tuning")
            return False

    def _enregistrer_modele(self, options, output_dir, nb_docs):
        """Enregistre les informations du modèle entraîné en base."""
        try:
            from camlaw_app.models import ModelInfo
            version = f"camlaw-finetune-v{datetime.now().strftime('%Y%m%d-%H%M')}"
            ModelInfo.objects.create(
                version=version,
                nb_documents=nb_docs,
                nb_tokens=0,
                est_actif=True,
                notes=f"Fine-tuning sur corpus juridique camerounais. {options['epochs']} époques.",
                parametres={
                    'base_model': settings.LLM_BASE_MODEL,
                    'epochs': options['epochs'],
                    'batch_size': options['batch_size'],
                    'learning_rate': options['lr'],
                    'max_length': options['max_length'],
                    'output_dir': output_dir,
                    'fine_tuned': True,
                }
            )
        except Exception as e:
            logger.error(f"Erreur enregistrement ModelInfo: {e}")
