"""Clause-tagged Chroma retrieval for the local return-policy corpus."""

from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from pydantic import BaseModel
from common.schemas import PolicyCitation, SharedState


PROJECT_ROOT = Path(__file__).resolve().parents[1]
POLICY_DIR = PROJECT_ROOT / "data" / "policies"
CLAUSE_INDEX_PATH = POLICY_DIR / "clause_index.json"
CHROMA_DIR = PROJECT_ROOT / "chroma"
COLLECTION_NAME = "return_policy_clauses"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Dataset category names intentionally differ slightly from the policy labels.
CATEGORY_ALIASES = {"apparel": "apparel_footwear", "footwear": "apparel_footwear"}


class SentenceTransformerEmbedding(EmbeddingFunction[Documents]):
    """Small local embedding adapter so Chroma persists no remote dependency."""

    def __init__(self, model_name: str = EMBEDDING_MODEL, *, local_files_only: bool = True) -> None:
        # Request-time retrieval must use the cached artifact and never attempt
        # a network call. The explicit build CLI may download it once.  Import
        # lazily: importing torch/transformers on Python 3.14 is expensive,
        # while cached evaluation runs do not need an embedding model at all.
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name, local_files_only=local_files_only)

    def __call__(self, input: Documents) -> Embeddings:
        return self.model.encode(list(input), normalize_embeddings=True).tolist()


@lru_cache(maxsize=1)
def _embedding_function() -> SentenceTransformerEmbedding:
    return SentenceTransformerEmbedding()


def _load_clause_index() -> list[dict[str, Any]]:
    return json.loads(CLAUSE_INDEX_PATH.read_text(encoding="utf-8"))["clauses"]


def _clause_text(clause: dict[str, Any]) -> str:
    """Extract the explicitly marked clause section from its source markdown."""
    document = (POLICY_DIR / clause["doc"]).read_text(encoding="utf-8")
    clause_id = re.escape(clause["clause_id"])
    match = re.search(
        rf"^## \[{clause_id}\].*?(?=^## |\Z)", document, flags=re.MULTILINE | re.DOTALL
    )
    if not match:
        raise ValueError(f"Could not find section for clause {clause['clause_id']}")
    return match.group(0).strip()


def _policy_category(category: str) -> str:
    return CATEGORY_ALIASES.get(category.strip().lower(), category.strip().lower())


def build_policy_index() -> int:
    """Create/rebuild the local, persistent Chroma collection from policy markdown."""
    clauses = _load_clause_index()
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    client.delete_collection(COLLECTION_NAME) if COLLECTION_NAME in {
        item.name for item in client.list_collections()
    } else None
    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=SentenceTransformerEmbedding(local_files_only=False),
        metadata={"hnsw:space": "cosine"},
    )
    collection.add(
        ids=[clause["clause_id"] for clause in clauses],
        documents=[_clause_text(clause) for clause in clauses],
        metadatas=[
            {
                "clause_id": clause["clause_id"],
                "category": _policy_category(clause["category"]),
                "source_doc": clause["doc"],
            }
            for clause in clauses
        ],
    )
    return collection.count()


@lru_cache(maxsize=1)
def _collection():
    if not CHROMA_DIR.exists():
        raise FileNotFoundError(
            f"Policy index is missing at {CHROMA_DIR}. "
            "Build it once with: python -m agents.policy_rag_agent --build-index"
        )
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_collection(COLLECTION_NAME, embedding_function=_embedding_function())


def run_policy_rag_agent(state: SharedState) -> SharedState:
    """Retrieve and cite the category-governing policy clause for the request."""
    order = state.request.order
    category = _policy_category(order.category)
    query = (
        f"Category: {category}. Days since delivery: {order.days_since_delivery}. "
        f"Return reason: {state.request.reason_text}"
    )
    result = _collection().query(query_texts=[query], n_results=1, where={"category": category})
    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    if not documents or not metadatas:
        # The corpus currently covers every mock-data category, but retain a
        # vector-only fallback for future category additions.
        result = _collection().query(query_texts=[query], n_results=1)
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
    if not documents or not metadatas:
        raise LookupError("No policy clause could be retrieved from the Chroma collection.")
    state.policy_citation = PolicyCitation(
        clause_id=str(metadatas[0]["clause_id"]), text=str(documents[0])
    )
    state.run_log.append("policy_rag_agent: retrieved clause from Chroma")
    # RAG generation: feed the RETRIEVED clause + case facts to the LLM to generate a
    # grounded compliance judgment (this is the "generation" half of retrieval-augmented
    # generation). Degrades gracefully — retrieval already succeeded above.
    state.policy_assessment = _assess_compliance(state, str(documents[0]))
    return state


def _assess_compliance(state: SharedState, clause_text: str) -> dict[str, Any]:
    """LLM reasons over the retrieved policy clause to judge this specific return."""
    from common.llm_client import LLMClient
    order = state.request.order
    prompt = (
        "You are a policy-compliance checker for e-commerce returns. Using ONLY the retrieved "
        "policy clause below, judge whether THIS return complies with it. Respond as JSON with "
        '"status" (one of: compliant, violation, unclear) and a one-sentence "rationale" that '
        "references the clause. Do not invent policy beyond the clause.\n\n"
        f"RETRIEVED POLICY CLAUSE:\n{clause_text}\n\n"
        f"RETURN CASE:\n- category: {order.category}\n- days since delivery: {order.days_since_delivery}\n"
        f"- delivery scan confirmed: {order.delivery_scan_confirmed}\n"
        f"- customer reason: \"{state.request.reason_text}\""
    )

    class _Assessment(BaseModel):
        status: str
        rationale: str

    try:
        result = LLMClient().structured_json(prompt, _Assessment)
        return {"status": result.status.strip().lower(), "rationale": result.rationale.strip()}
    except Exception as error:
        return {"status": "unavailable", "rationale": f"LLM policy assessment unavailable ({type(error).__name__})."}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the local Chroma return-policy index")
    parser.add_argument("--build-index", action="store_true", help="write the index to chroma/")
    args = parser.parse_args()
    if not args.build_index:
        parser.error("pass --build-index to create the index")
    count = build_policy_index()
    _collection.cache_clear()
    print(f"Built {count} clause chunks in {CHROMA_DIR}")


if __name__ == "__main__":
    main()


run = run_policy_rag_agent
