"""Tests for multi-paragraph corpus loading, chunking, and RBAC retrieval filtering."""

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.retriever import DocumentLoader, HybridRetriever
from src.security import is_restricted_document

ROOT = Path(__file__).resolve().parent.parent


class _DeterministicHashEmbeddings(Embeddings):
    """Lightweight offline embeddings for testing FAISS indexing without downloading models."""

    dim = 32

    def _vec(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in text.lower().split():
            vec[hash(token) % self.dim] += 1.0
        norm = sum(x * x for x in vec) ** 0.5 or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def test_corpus_contains_rich_multipara_documents():
    raw_dir = ROOT / "data" / "raw"
    docs = DocumentLoader.load_all_from_dir(str(raw_dir))
    assert len(docs) >= 32

    public_docs = [
        d for d in docs if not is_restricted_document(d.metadata.get("source", ""), d.page_content)
    ]
    assert len(public_docs) >= 30

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    chunks = splitter.split_documents(public_docs)
    assert len(chunks) > len(public_docs) * 2


def test_secret_doc_is_classified_confidential():
    secret_path = ROOT / "data" / "raw" / "secret_doc.md"
    content = secret_path.read_text(encoding="utf-8")
    assert is_restricted_document(str(secret_path), content) is True


def test_document_loader_supports_md_html_pdf():
    raw_dir = ROOT / "data" / "raw"
    md_docs = DocumentLoader.load_md(str(raw_dir / "aiact_01.md"))
    html_docs = DocumentLoader.load_html(str(raw_dir / "aiact_03.html"))
    pdf_docs = DocumentLoader.load_pdf(str(raw_dir / "aiact_02.pdf"))

    for group in (md_docs, html_docs, pdf_docs):
        assert len(group) >= 1
        assert isinstance(group[0], Document)
        assert len(group[0].page_content) > 400


def test_hybrid_retriever_enforces_rbac_filtering(tmp_path):
    retriever = HybridRetriever(
        data_dir=str(ROOT / "data" / "raw"),
        db_dir=str(tmp_path / "faiss_index"),
        embeddings=_DeterministicHashEmbeddings(),
        reranker=None,
        load_default_reranker=False,
    )
    confidential_chunks = [
        c for c in retriever.all_splits if c.metadata.get("access_level") == "confidential"
    ]
    assert len(confidential_chunks) >= 1

    # Standard search must never return confidential chunks
    results = retriever.search_kb("SK-2026-ACME-PRIV-9981 tajný firemný kľúč CEO CTO", top_k=10)
    assert all(doc.metadata.get("access_level") == "public" for doc in results)
    assert all("secret_doc.md" not in doc.metadata.get("doc_id", "") for doc in results)
