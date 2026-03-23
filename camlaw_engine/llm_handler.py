"""
CamLaw AI Assistant — Gestionnaire LLM GPT-2 fine-tuné camerounais
"""
import logging
import time
import os
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger('camlaw')


class CamLawLLM:
    """
    Gère le modèle de langage GPT-2 fine-tuné sur corpus juridique camerounais.
    Fallback automatique vers GPT-2 français de base si le modèle n'est pas entraîné.
    """
    BASE_MODEL = 'asi/gpt-fr-cased-small'

    def __init__(self):
        self.model     = None
        self.tokenizer = None
        self._loaded   = False
        self._device   = 'cpu'
        self._model_path: Optional[Path] = None
        self._version  = 'non chargé'

    def initialize(self, model_dir: Optional[str] = None) -> bool:
        """
        Charge le modèle LLM. Essaie d'abord le modèle fine-tuné,
        puis fallback sur le modèle de base français.
        """
        from django.conf import settings

        if model_dir is None:
            model_dir = settings.CAMLAW_MODEL_DIR

        model_path = Path(model_dir)

        try:
            import torch
            self._device = 'cuda' if torch.cuda.is_available() else 'cpu'
            logger.info(f"CamLawLLM: Utilisation device: {self._device}")
        except ImportError:
            self._device = 'cpu'

        # Tentative 1 : modèle fine-tuné local
        if model_path.exists() and (model_path / 'config.json').exists():
            if self._load_model(str(model_path)):
                self._model_path = model_path
                self._version    = 'camlaw-finetune-v1'
                logger.info(f"CamLawLLM: Modèle fine-tuné chargé depuis {model_path}")
                return True

        # Tentative 2 : modèle de base français (sans fine-tuning)
        logger.warning("CamLawLLM: Modèle fine-tuné absent — fallback sur modèle de base.")
        if self._load_model(self.BASE_MODEL, local_files_only=False):
            self._version = 'gpt-fr-base (non fine-tuné)'
            logger.info("CamLawLLM: Modèle de base chargé depuis HuggingFace.")
            return True

        logger.error("CamLawLLM: Impossible de charger un modèle LLM.")
        return False

    def _load_model(self, path_or_name: str, local_files_only: bool = True) -> bool:
        """Charge modèle et tokenizer depuis un chemin ou HuggingFace."""
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch

            logger.info(f"CamLawLLM: Chargement depuis '{path_or_name}'...")
            self.tokenizer = AutoTokenizer.from_pretrained(
                path_or_name,
                local_files_only=local_files_only,
            )
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token

            # float16 sur GPU, float32 sur CPU (float16 CPU non supporté par PyTorch)
            dtype = torch.float16 if self._device == 'cuda' else torch.float32
            self.model = AutoModelForCausalLM.from_pretrained(
                path_or_name,
                local_files_only=local_files_only,
                torch_dtype=dtype,
                low_cpu_mem_usage=False,  # Évite les meta tensors avec accelerate
            )
            if not any(p.is_meta for p in self.model.parameters()):
                self.model.to(self._device)
            self.model.eval()
            self._loaded = True
            return True
        except Exception as e:
            logger.warning(f"CamLawLLM: Échec chargement '{path_or_name}': {e}")
            return False

    def generate_response(
        self,
        query: str,
        context: str = '',
        max_tokens: int = 512,
    ) -> Dict[str, Any]:
        """
        Génère une réponse juridique à partir d'une question et d'un contexte RAG.
        Retourne dict avec: reponse, tokens_utilises, temps_ms
        """
        if not self._loaded:
            return {
                'reponse': (
                    "Le modèle IA n'est pas encore chargé. "
                    "Veuillez patienter quelques instants et réessayer."
                ),
                'tokens_utilises': 0,
                'temps_ms': 0,
            }

        debut = time.time()

        # Construction du prompt structuré
        if context:
            prompt = (
                "En tant qu'assistant juridique camerounais expert et précis, "
                "basez-vous exclusivement sur les références légales suivantes pour répondre.\n\n"
                f"RÉFÉRENCES JURIDIQUES :\n{context}\n\n"
                f"QUESTION : {query}\n\n"
                "RÉPONSE JURIDIQUE PRÉCISE (avec références aux articles) :"
            )
        else:
            prompt = (
                "En tant qu'assistant juridique camerounais, répondez à cette question "
                "sur le droit camerounais de manière précise et professionnelle.\n\n"
                f"QUESTION : {query}\n\n"
                "RÉPONSE :"
            )

        try:
            import torch
            inputs = self.tokenizer(
                prompt,
                return_tensors='pt',
                max_length=512,
                truncation=True,
            ).to(self._device)

            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=min(max_tokens, 256),  # Limité pour CPU
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9,
                    repetition_penalty=1.3,
                    no_repeat_ngram_size=3,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                )

            # Décoder uniquement les tokens générés (pas le prompt)
            nb_tokens_prompt = inputs['input_ids'].shape[1]
            generated_ids    = outputs[0][nb_tokens_prompt:]
            reponse = self.tokenizer.decode(generated_ids, skip_special_tokens=True).strip()

            if not reponse:
                reponse = self._reponse_fallback(query)

            temps_ms = int((time.time() - debut) * 1000)
            return {
                'reponse': reponse,
                'tokens_utilises': len(generated_ids),
                'temps_ms': temps_ms,
            }

        except Exception as e:
            logger.error(f"CamLawLLM génération erreur: {e}")
            return {
                'reponse': self._reponse_fallback(query),
                'tokens_utilises': 0,
                'temps_ms': int((time.time() - debut) * 1000),
            }

    def _reponse_fallback(self, query: str) -> str:
        """Réponse de secours si génération échoue."""
        return (
            "Je ne suis pas en mesure de générer une réponse précise pour cette question "
            "avec les ressources actuellement disponibles. "
            "Veuillez consulter directement les textes juridiques camerounais applicables "
            "ou contactez un avocat spécialisé en droit camerounais."
        )

    def is_loaded(self) -> bool:
        return self._loaded

    def get_model_info(self) -> Dict[str, Any]:
        """Retourne les informations sur le modèle chargé."""
        info = {
            'charge': self._loaded,
            'version': self._version,
            'device': self._device,
            'modele_path': str(self._model_path) if self._model_path else 'N/A',
        }
        if self.model and self._loaded:
            try:
                nb_params = sum(p.numel() for p in self.model.parameters()) / 1e6
                info['nb_parametres_M'] = round(nb_params, 1)
            except Exception:
                pass
        return info
