import json
from pathlib import Path

from fastapi.encoders import jsonable_encoder
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from typing import List, Optional
from langchain.retrievers import EnsembleRetriever
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS

from config import EMB_CONFIG_LIST


def text_to_chunks(text: str,
                     chunk_size: int = 200,
                     chunk_overlap: int = 20) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""]
    )
    text_list = splitter.split_text(text)
    return splitter.create_documents(text_list)

def create_ensemble_retriever(
        doc_list: List[Document],
        faiss_vectorstore: FAISS,
        bm25_k: int = 10,
        faiss_k: int = 10,
        weights: Optional[List[float]] = None
) -> EnsembleRetriever:
    """
    Create an ensemble retriever using local Ollama embeddings and BM25/FAISS.

    Args:
        doc_list: Documents for retriever
        bm25_k: Number of BM25 results to return
        faiss_k: Number of FAISS results to return
        weights: Weights for ensemble combination

    Returns:
        Initialized EnsembleRetriever
    """
    bm25_retriever = BM25Retriever.from_documents(doc_list)
    bm25_retriever.k = bm25_k

    faiss_retriever = faiss_vectorstore.as_retriever(search_kwargs={"k": faiss_k})

    if weights is None:
        weights = [0.2, 0.8]

    return EnsembleRetriever(
        retrievers=[bm25_retriever, faiss_retriever],
        weights=weights
    )


def load_source_cache(path: Path):
    vector_store_path = path / "vector_store"
    documents_path = path / "text_documents.json"

    if not vector_store_path.exists() or not documents_path.exists():
        raise FileNotFoundError(f"No saved company data found for {path.name}")

    with vector_store_path.open("rb") as file:
        vector_store = FAISS.deserialize_from_bytes(
            file.read(),
            OllamaEmbeddings(
                base_url=EMB_CONFIG_LIST[0]["base_url"],
                model=EMB_CONFIG_LIST[0]["model"],
            ),
        )
    with documents_path.open("r", encoding="utf-8") as file:
        data = json.load(file)
        text_documents = [Document(**doc) for doc in data]

    print("Loaded from storage")
    return vector_store, text_documents


def save_source(vector_store, text_documents, path):
    path.mkdir(parents=True, exist_ok=True)

    with (path / "vector_store").open("wb") as file:
        file.write(vector_store.serialize_to_bytes())

    with (path / "text_documents.json").open("w", encoding="utf-8") as file:
        json_string = json.dumps(jsonable_encoder(text_documents), indent=4)
        file.write(json_string)
