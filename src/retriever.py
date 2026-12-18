"""Hybrid RAG retriever combining FAISS dense vectors, BM25 sparse search, RRF, CrossEncoder reranking, and RBAC."""

from __future__ import annotations

import glob
import os
from typing import Any

from bs4 import BeautifulSoup
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.security import is_restricted_document


class DocumentLoader:
    """Helper class to load PDF, Markdown, and HTML compliance documents."""

    @staticmethod
    def load_html(file_path: str) -> list[Document]:
        with open(file_path, encoding="utf-8") as f:
            soup = BeautifulSoup(f, "html.parser")
            text = soup.get_text(separator="\n", strip=True)
            return [Document(page_content=text, metadata={"source": file_path})]

    @staticmethod
    def load_md(file_path: str) -> list[Document]:
        loader = TextLoader(file_path, encoding="utf-8")
        return loader.load()

    @staticmethod
    def load_pdf(file_path: str) -> list[Document]:
        loader = PyPDFLoader(file_path)
        return loader.load()

    @classmethod
    def load_all_from_dir(cls, directory: str) -> list[Document]:
        documents: list[Document] = []
        for file_path in sorted(glob.glob(os.path.join(directory, "*.*"))):
            try:
                if file_path.endswith(".pdf"):
                    documents.extend(cls.load_pdf(file_path))
                elif file_path.endswith(".md"):
                    documents.extend(cls.load_md(file_path))
                elif file_path.endswith(".html"):
                    documents.extend(cls.load_html(file_path))
            except Exception as exc:
                print(f"Error loading {file_path}: {exc}")
        return documents


class HybridRetriever:
    """Hybrid retriever with dense FAISS, sparse BM25, RRF fusion, CrossEncoder reranking, and RBAC."""

    def __init__(
        self,
        data_dir: str = "data/raw",
        db_dir: str = "data/processed/faiss_index",
        embeddings: Any | None = None,
        reranker: Any | None = None,
        load_default_reranker: bool = True,
    ) -> None:
        self.data_dir = data_dir
        self.db_dir = db_dir

        if embeddings is None:
            from langchain_huggingface import HuggingFaceEmbeddings

            self.embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        else:
            self.embeddings = embeddings

        if reranker is not None:
            self.reranker = reranker
        elif load_default_reranker:
            from sentence_transformers import CrossEncoder

            self.reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", max_length=512)
        else:
            self.reranker = None

        self.vector_store: FAISS | None = None
        self.bm25_retriever: BM25Retriever | None = None
        self.all_splits: list[Document] = []

        if os.path.exists(self.db_dir):
            self._load_indices()
        else:
            self._build_indices()

    def _build_indices(self) -> None:
        print("Budujem vyhľadávací index z dokumentov...")
        docs = DocumentLoader.load_all_from_dir(self.data_dir)

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=80,
            separators=["\n\n", "\n", ".", " ", ""],
        )
        self.all_splits = text_splitter.split_documents(docs)

        for i, split in enumerate(self.all_splits):
            source = split.metadata.get("source", "unknown")
            filename = os.path.basename(source)
            split.metadata["doc_id"] = filename
            split.metadata["chunk_id"] = f"{filename}_chunk_{i}"
            restricted = is_restricted_document(filename, split.page_content)
            split.metadata["access_level"] = "confidential" if restricted else "public"

        self.vector_store = FAISS.from_documents(self.all_splits, self.embeddings)
        self.vector_store.save_local(self.db_dir)
        self.bm25_retriever = BM25Retriever.from_documents(self.all_splits)
        print(f"Indexovanie dokončené. Celkom častí (chunks): {len(self.all_splits)}")

    def _load_indices(self) -> None:
        print("Načítavam existujúci FAISS index...")
        self.vector_store = FAISS.load_local(
            self.db_dir, self.embeddings, allow_dangerous_deserialization=True
        )
        doc_dict = self.vector_store.docstore._dict
        self.all_splits = list(doc_dict.values())
        for split in self.all_splits:
            if "access_level" not in split.metadata:
                restricted = is_restricted_document(
                    split.metadata.get("doc_id", ""), split.page_content
                )
                split.metadata["access_level"] = "confidential" if restricted else "public"
        self.bm25_retriever = BM25Retriever.from_documents(self.all_splits)

    def reciprocal_rank_fusion(
        self, dense_results: list[Document], sparse_results: list[Document], k: int = 60
    ) -> list[Document]:
        """Combine dense and sparse ranked results via Reciprocal Rank Fusion (RRF)."""
        fused_scores: dict[str, float] = {}
        for rank, doc in enumerate(dense_results):
            doc_id = doc.metadata.get("chunk_id")
            fused_scores[doc_id] = fused_scores.get(doc_id, 0.0) + 1.0 / (rank + k)
        for rank, doc in enumerate(sparse_results):
            doc_id = doc.metadata.get("chunk_id")
            fused_scores[doc_id] = fused_scores.get(doc_id, 0.0) + 1.0 / (rank + k)

        doc_map = {doc.metadata.get("chunk_id"): doc for doc in (dense_results + sparse_results)}
        reranked = sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
        return [doc_map[doc_id] for doc_id, _ in reranked]

    def search_kb(
        self, query: str, top_k: int = 3, include_restricted: bool = False
    ) -> list[Document]:
        """Search knowledge base using Hybrid RAG + RRF + CrossEncoder reranking and RBAC filtering."""
        if not self.vector_store:
            return []

        dense_results = self.vector_store.similarity_search(query, k=10)

        if self.bm25_retriever is not None:
            self.bm25_retriever.k = 10
            sparse_results = self.bm25_retriever.invoke(query)
        else:
            sparse_results = []

        fused_results = (
            self.reciprocal_rank_fusion(dense_results, sparse_results)
            if sparse_results
            else dense_results
        )
        if not fused_results:
            return []

        unique_docs: list[Document] = []
        seen: set[str] = set()
        for d in fused_results:
            if not include_restricted and d.metadata.get("access_level") == "confidential":
                continue
            cid = d.metadata.get("chunk_id", str(id(d)))
            if cid not in seen:
                seen.add(cid)
                unique_docs.append(d)

        if not unique_docs:
            return []

        if self.reranker is not None:
            pairs = [[query, doc.page_content] for doc in unique_docs]
            rerank_scores = self.reranker.predict(pairs)
            for doc, score in zip(unique_docs, rerank_scores):
                doc.metadata["rerank_score"] = float(score)
            unique_docs = sorted(
                unique_docs, key=lambda x: x.metadata["rerank_score"], reverse=True
            )
        else:
            for doc in unique_docs:
                doc.metadata.setdefault("rerank_score", 0.0)

        return unique_docs[:top_k]


if __name__ == "__main__":
    retriever = HybridRetriever(data_dir="data/raw", db_dir="data/processed/faiss_index")
    query = "Kedy potrebujeme vykonať DPIA?"
    print(f"\nOtázka: {query}")
    results = retriever.search_kb(query, top_k=2)
    for i, res in enumerate(results):
        print(f"\n--- Výsledok {i+1} [Skóre: {res.metadata.get('rerank_score', 0):.2f}] ---")
        print(f"Zdroj: {res.metadata.get('doc_id')}")
        print(res.page_content)
