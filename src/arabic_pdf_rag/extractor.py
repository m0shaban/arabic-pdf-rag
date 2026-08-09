from dataclasses import dataclass
from typing import List, Optional
import pypdf
from .normalizer import normalize_arabic_text, fix_bidi_text

@dataclass
class ExtractedPage:
    page_number: int
    raw_text: str
    clean_text: str

@dataclass
class RAGChunk:
    chunk_id: str
    text: str
    page_number: int
    metadata: dict

class ArabicRAGExtractor:
    """
    Arabic-First PDF Extractor for RAG Pipelines.
    """
    def __init__(self, reshape_bidi: bool = True):
        self.reshape_bidi = reshape_bidi

    def extract_pdf(self, pdf_path: str) -> List[ExtractedPage]:
        pages = []
        reader = pypdf.PdfReader(pdf_path)
        
        for idx, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            clean = normalize_arabic_text(raw)
            if self.reshape_bidi:
                clean = fix_bidi_text(clean)
            pages.append(ExtractedPage(page_number=idx, raw_text=raw, clean_text=clean))
            
        return pages

    def chunk_document(self, pages: List[ExtractedPage], chunk_size: int = 500, overlap: int = 50) -> List[RAGChunk]:
        chunks = []
        chunk_idx = 0
        
        for p in pages:
            text = p.clean_text
            if not text:
                continue
            
            words = text.split()
            step = chunk_size - overlap if chunk_size > overlap else chunk_size
            
            for i in range(0, len(words), step):
                chunk_words = words[i:i + chunk_size]
                chunk_str = " ".join(chunk_words)
                chunk_idx += 1
                
                chunks.append(RAGChunk(
                    chunk_id=f"doc-p{p.page_number}-c{chunk_idx}",
                    text=chunk_str,
                    page_number=p.page_number,
                    metadata={"word_count": len(chunk_words), "source_page": p.page_number}
                ))
                
        return chunks
