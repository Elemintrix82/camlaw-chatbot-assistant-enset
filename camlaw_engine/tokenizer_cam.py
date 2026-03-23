"""
CamLaw AI Assistant — Tokenizer français camerounais personnalisé
"""
import logging
from typing import Optional

logger = logging.getLogger('camlaw')

# Tokens spéciaux CamLaw
SPECIAL_TOKENS = {
    'additional_special_tokens': [
        '<article>', '</article>',
        '<loi>', '</loi>',
        '<question>', '</question>',
        '<reponse>', '</reponse>',
        '<reference>', '</reference>',
        '<decret>', '</decret>',
        '<code>', '</code>',
    ]
}

VOCAB_JURIDIQUE_CAM = [
    # Terminologie camerounaise
    'Cameroun', 'camerounais', 'MINFOPRA', 'MINATD',
    'fonctionnaire', 'fonction publique', 'administration',
    'ordonnance', 'décret présidentiel', 'arrêté ministériel',
    # Institutions
    'Assemblée Nationale', 'Sénat', 'Présidence de la République',
    'Premier Ministre', 'Gouvernement', 'Ministère',
    'Tribunal de Grande Instance', 'Cour d\'Appel',
    'Cour Suprême', 'Tribunal Administratif',
    # Concepts juridiques camerounais
    'OHADA', 'CEMAC', 'BEAC', 'CIMA',
    'matricule', 'indice', 'échelon', 'grade', 'catégorie',
    'avancement', 'promotion', 'notation', 'détachement',
    'mise en disponibilité', 'mise à la retraite',
    'rémunération de base', 'indemnité de résidence',
    # Codes et lois
    'AUDCG', 'AUSC', 'AUS', 'AUVE', 'Code Civil',
    'Code Pénal', 'Code du Travail', 'Code de Commerce',
]


class CamTokenizer:
    """Tokenizer français avec enrichissement camerounais."""

    def __init__(self, base_tokenizer=None):
        self.base_tokenizer = base_tokenizer
        self._loaded = False

    def load(self, model_path: Optional[str] = None) -> bool:
        """Charge le tokenizer depuis un chemin ou depuis HuggingFace."""
        try:
            from transformers import AutoTokenizer
            if model_path:
                self.base_tokenizer = AutoTokenizer.from_pretrained(
                    model_path, local_files_only=True
                )
                logger.info(f"CamTokenizer chargé depuis: {model_path}")
            else:
                self.base_tokenizer = AutoTokenizer.from_pretrained('asi/gpt-fr-cased-small')
                self._add_special_tokens()
                logger.info("CamTokenizer initialisé depuis HuggingFace.")
            self._loaded = True
            return True
        except Exception as e:
            logger.warning(f"CamTokenizer: impossible de charger — {e}")
            return False

    def _add_special_tokens(self):
        """Ajoute les tokens spéciaux CamLaw au tokenizer."""
        if self.base_tokenizer is None:
            return
        self.base_tokenizer.add_special_tokens(SPECIAL_TOKENS)
        if self.base_tokenizer.pad_token is None:
            self.base_tokenizer.pad_token = self.base_tokenizer.eos_token

    def encode(self, text: str, max_length: int = 512, **kwargs):
        """Encode un texte en tokens."""
        if self.base_tokenizer is None:
            return None
        return self.base_tokenizer(
            text,
            max_length=max_length,
            truncation=True,
            padding='max_length',
            return_tensors='pt',
            **kwargs
        )

    def decode(self, token_ids, skip_special_tokens: bool = True) -> str:
        """Décode des tokens en texte."""
        if self.base_tokenizer is None:
            return ''
        return self.base_tokenizer.decode(token_ids, skip_special_tokens=skip_special_tokens)

    def is_loaded(self) -> bool:
        return self._loaded

    def get_vocab_size(self) -> int:
        if self.base_tokenizer:
            return len(self.base_tokenizer)
        return 0

    def save(self, path: str):
        """Sauvegarde le tokenizer."""
        if self.base_tokenizer:
            self.base_tokenizer.save_pretrained(path)
            logger.info(f"CamTokenizer sauvegardé: {path}")
