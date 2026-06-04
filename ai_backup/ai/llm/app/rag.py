import chromadb
from chromadb.utils import embedding_functions
from .config import EMBED_MODEL, CHROMA_DIR, COLLECTION_NAME, TOP_K, MIN_SCORE

_client     = None
_collection = None

def _get_collection():
    global _client, _collection
    if _collection is None:
        ef          = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBED_MODEL
        )
        _client     = chromadb.PersistentClient(path=CHROMA_DIR)
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=ef
        )
    return _collection

def retrieve(query: str) -> list[dict]:
    """
    Returns top matching FAQ entries for a query.
    Each result: { question, answer, score }
    """
    collection = _get_collection()
    results    = collection.query(
        query_texts=[query],
        n_results=TOP_K
    )

    matches = []
    for i, doc in enumerate(results["documents"][0]):
        distance = results["distances"][0][i]
        score    = 1 - distance            # convert distance → similarity
        if score >= MIN_SCORE:
            matches.append({
                "question": results["metadatas"][0][i]["question"],
                "answer":   results["metadatas"][0][i]["answer"],
                "score":    round(score, 3)
            })

    return matches

def format_context(matches: list[dict]) -> str:
    """Format retrieved FAQs into a context block for the prompt."""
    if not matches:
        return ""
    lines = ["Relevant FAQ entries:"]
    for m in matches:
        lines.append(f"Q: {m['question']}\nA: {m['answer']}")
    return "\n\n".join(lines)