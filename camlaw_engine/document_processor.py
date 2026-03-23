"""
CamLaw AI Assistant — Processeur de documents (PDF, TXT, DOCX)
Extraction de texte, découpage en chunks, détection d'articles juridiques
"""
import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger('camlaw')


class DocumentProcessor:
    """Extrait et découpe le texte de documents juridiques en chunks indexables."""

    CHUNK_SIZE    = 500   # tokens approximatifs
    CHUNK_OVERLAP = 50

    # Regex de détection d'articles législatifs camerounais
    ARTICLE_REGEX = re.compile(
        r'(?:^|\n)\s*(?:ARTICLE|Article|Art\.?)\s+(\d+(?:\s*(?:bis|ter|quater))?)\s*[.:-]?\s*',
        re.MULTILINE | re.IGNORECASE
    )

    # Regex de nettoyage
    PAGE_HEADER_RE = re.compile(r'^\s*(?:Page\s+\d+|[-\d]+)\s*$', re.MULTILINE)
    MULTI_SPACE_RE = re.compile(r'\s{3,}')
    MULTI_NL_RE    = re.compile(r'\n{3,}')

    def process_pdf(self, pdf_path: str) -> List[Dict[str, Any]]:
        """Extrait le texte d'un PDF et le découpe en chunks."""
        path = Path(pdf_path)
        if not path.exists():
            logger.error(f"DocumentProcessor: PDF introuvable: {pdf_path}")
            return []

        texte = self._extract_text_pdf(str(path))
        if not texte:
            return []

        texte = self._nettoyer(texte)
        metadata_base = {
            'source': path.name,
            'chemin': str(path),
            'type': 'pdf',
        }
        return self._chunker(texte, metadata_base)

    def process_txt(self, txt_path: str) -> List[Dict[str, Any]]:
        """Extrait et découpe un fichier texte."""
        path = Path(txt_path)
        try:
            texte = path.read_text(encoding='utf-8', errors='replace')
        except Exception as e:
            logger.error(f"DocumentProcessor TXT: {e}")
            return []

        texte = self._nettoyer(texte)
        metadata_base = {
            'source': path.name,
            'chemin': str(path),
            'type': 'txt',
        }
        return self._chunker(texte, metadata_base)

    def process_docx(self, docx_path: str) -> List[Dict[str, Any]]:
        """Extrait et découpe un fichier DOCX."""
        try:
            from docx import Document
            doc  = Document(docx_path)
            texte = '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
            texte = self._nettoyer(texte)
            metadata_base = {
                'source': Path(docx_path).name,
                'chemin': docx_path,
                'type': 'docx',
            }
            return self._chunker(texte, metadata_base)
        except Exception as e:
            logger.error(f"DocumentProcessor DOCX: {e}")
            return []

    def extract_articles(self, texte: str, source: str = '') -> List[Dict[str, Any]]:
        """
        Extrait les articles individuellement d'un texte législatif.
        Chaque article devient un chunk indépendant avec ses métadonnées.
        """
        chunks = []
        matches = list(self.ARTICLE_REGEX.finditer(texte))

        for i, match in enumerate(matches):
            article_num = match.group(1).strip()
            debut = match.start()
            fin   = matches[i + 1].start() if i + 1 < len(matches) else len(texte)
            contenu = texte[debut:fin].strip()

            if len(contenu) < 20:
                continue

            chunks.append({
                'texte': contenu,
                'metadata': {
                    'source': source,
                    'article': f'Art. {article_num}',
                    'type': 'article_legislatif',
                    'longueur': len(contenu),
                }
            })

        return chunks if chunks else self._chunker(texte, {'source': source})

    def extract_qa_pairs(
        self,
        texte: str,
        metadata: Dict[str, Any] = None,
    ) -> List[Dict[str, Any]]:
        """
        Extrait chaque paire <question>/<reponse> comme un chunk indépendant.
        Garantit que chaque Q&A a son propre vecteur embedding (pas de dilution).
        """
        blocs = re.findall(
            r'(<question>.*?</question>\s*<reponse>.*?</reponse>'
            r'(?:\s*<reference>.*?</reference>)?)',
            texte,
            re.DOTALL | re.IGNORECASE,
        )
        if not blocs:
            return []

        source = (metadata or {}).get('source', '')
        chunks = []
        for i, bloc in enumerate(blocs):
            bloc = bloc.strip()
            if len(bloc) < 20:
                continue
            chunks.append({
                'texte': bloc,
                'metadata': {
                    'source': source,
                    'type': 'qa',
                    'chunk_index': i,
                    'longueur': len(bloc),
                },
            })
        return chunks

    def _extract_text_pdf(self, pdf_path: str) -> str:
        """Extrait le texte d'un PDF via PyMuPDF (priorité) puis pdfplumber."""
        # Tentative 1 : PyMuPDF (fitz)
        try:
            import fitz
            doc   = fitz.open(pdf_path)
            pages = [page.get_text('text') for page in doc]
            doc.close()
            return '\n'.join(pages)
        except ImportError:
            logger.debug("PyMuPDF non disponible, essai pdfplumber.")
        except Exception as e:
            logger.warning(f"PyMuPDF erreur: {e}")

        # Tentative 2 : pdfplumber
        try:
            import pdfplumber
            with pdfplumber.open(pdf_path) as pdf:
                pages = [p.extract_text() or '' for p in pdf.pages]
            return '\n'.join(pages)
        except Exception as e:
            logger.error(f"pdfplumber erreur: {e}")
            return ''

    def _nettoyer(self, texte: str) -> str:
        """Nettoie un texte extrait (en-têtes, espaces, etc.)."""
        texte = self.PAGE_HEADER_RE.sub('', texte)
        texte = self.MULTI_SPACE_RE.sub(' ', texte)
        texte = self.MULTI_NL_RE.sub('\n\n', texte)
        return texte.strip()

    def _chunker(
        self,
        texte: str,
        metadata_base: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        Découpe un texte en chunks avec overlap.
        Préfère couper aux fins de phrases/paragraphes.
        """
        # Découper d'abord par paragraphes
        paragraphes = re.split(r'\n{2,}', texte)
        chunks  = []
        current = ''

        for para in paragraphes:
            if len(current.split()) + len(para.split()) <= self.CHUNK_SIZE:
                current = current + '\n\n' + para if current else para
            else:
                if current:
                    chunks.append(current.strip())
                # Si le paragraphe seul est trop grand, le découper
                if len(para.split()) > self.CHUNK_SIZE:
                    mots = para.split()
                    for j in range(0, len(mots), self.CHUNK_SIZE - self.CHUNK_OVERLAP):
                        bloc = ' '.join(mots[j:j + self.CHUNK_SIZE])
                        if bloc.strip():
                            chunks.append(bloc.strip())
                    current = ' '.join(mots[-(self.CHUNK_OVERLAP):]) if mots else ''
                else:
                    current = para

        if current.strip():
            chunks.append(current.strip())

        return [
            {
                'texte': chunk,
                'metadata': {**metadata_base, 'chunk_index': i, 'longueur': len(chunk)},
            }
            for i, chunk in enumerate(chunks)
            if len(chunk) > 30
        ]

    def get_metadata_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Extrait les métadonnées d'un PDF (titre, auteur, date...)."""
        try:
            import fitz
            doc  = fitz.open(pdf_path)
            meta = doc.metadata
            doc.close()
            return {
                'titre':  meta.get('title', ''),
                'auteur': meta.get('author', ''),
                'sujet':  meta.get('subject', ''),
                'nb_pages': doc.page_count if hasattr(doc, 'page_count') else 0,
            }
        except Exception:
            return {}
