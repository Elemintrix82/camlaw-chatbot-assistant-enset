"""
CamLaw AI Assistant — Gestionnaire d'embeddings multilingues
Modèle : paraphrase-multilingual-MiniLM-L12-v2 (384 dimensions, CPU ok)
"""
import logging
import numpy as np
from typing import List, Optional

logger = logging.getLogger('camlaw')

EMBEDDING_MODEL_NAME = 'paraphrase-multilingual-MiniLM-L12-v2'


class EmbeddingsManager:
    """Gère la création et la recherche par similarité d'embeddings vectoriels."""

    def __init__(self):
        self.model  = None
        self._loaded = False

    def initialize(self) -> bool:
        """Charge le modèle d'embeddings."""
        try:
            import os
            os.environ.setdefault('USE_TF', '0')
            os.environ.setdefault('USE_JAX', '0')
            from sentence_transformers import SentenceTransformer
            logger.info(f"EmbeddingsManager: Chargement {EMBEDDING_MODEL_NAME}...")
            self.model   = SentenceTransformer(EMBEDDING_MODEL_NAME)
            self._loaded = True
            logger.info("EmbeddingsManager: Modèle d'embeddings prêt.")
            return True
        except Exception as e:
            logger.error(f"EmbeddingsManager: Erreur chargement: {e}")
            return False

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> Optional[np.ndarray]:
        """Encode une liste de textes en vecteurs numpy (shape: N x 384)."""
        if not self._loaded:
            logger.warning("EmbeddingsManager: Modèle non chargé.")
            return None
        try:
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return embeddings.astype(np.float32)
        except Exception as e:
            logger.error(f"EmbeddingsManager embed_texts: {e}")
            return None

    def embed_query(self, query: str) -> Optional[np.ndarray]:
        """Encode une seule query en vecteur numpy (shape: 1 x 384)."""
        if not self._loaded:
            return None
        try:
            vec = self.model.encode(
                [query],
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return vec.astype(np.float32)
        except Exception as e:
            logger.error(f"EmbeddingsManager embed_query: {e}")
            return None

    def similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Cosine similarity entre deux vecteurs."""
        if vec1 is None or vec2 is None:
            return 0.0
        return float(np.dot(vec1.flatten(), vec2.flatten()))

    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def dimension(self) -> int:
        return 384
