import os
import chromadb
from chromadb.utils import embedding_functions
from .config import EMBED_MODEL, CHROMA_DIR, COLLECTION_NAME

def load_pdf(path: str) -> list[str]:
    import fitz
    lines = []
    doc = fitz.open(path)
    for page in doc:
        for line in page.get_text().splitlines():
            lines.append(line.strip())
    return lines

def load_docx(path: str) -> list[str]:
    from docx import Document
    doc = Document(path)
    return [p.text.strip() for p in doc.paragraphs]

def load_document(path: str) -> list[str]:
    ext = os.path.splitext(path)[-1].lower()
    if ext == ".pdf":
        return load_pdf(path)
    elif ext in [".docx", ".doc"]:
        return load_docx(path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def parse_faq_chunks(lines: list[str]) -> list[dict]:
    chunks    = []
    current_q = None
    current_a = None

    for line in lines:
        line = line.strip()

        if not line:
            if current_q and current_a:
                chunks.append({"question": current_q, "answer": current_a})
                current_q = None
                current_a = None
            continue

        if line.startswith("Q:"):
            if current_q and current_a:
                chunks.append({"question": current_q, "answer": current_a})
            current_q = line[2:].strip()
            current_a = None

        elif line.startswith("A:"):
            current_a = line[2:].strip()

    if current_q and current_a:
        chunks.append({"question": current_q, "answer": current_a})

    return chunks

def ingest(file_path: str):
    print(f"Loading document: {file_path}")
    lines  = load_document(file_path)
    chunks = parse_faq_chunks(lines)

    if not chunks:
        print("No Q&A pairs found. Make sure your doc uses Q:/A: format.")
        return

    print(f"Found {len(chunks)} FAQ entries. Embedding...")

    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBED_MODEL
    )
    client     = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef
    )

    existing = collection.get()
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        print(f"Cleared {len(existing['ids'])} old entries.")

    collection.add(
        ids       = [str(i) for i in range(len(chunks))],
        documents = [c["question"] for c in chunks],
        metadatas = [{"answer": c["answer"], "question": c["question"]} for c in chunks]
    )

    print(f"✅ Ingested {len(chunks)} FAQs into ChromaDB at {CHROMA_DIR}")
    print("\nSample entries:")
    for c in chunks[:3]:
        print(f"  Q: {c['question']}")
        print(f"  A: {c['answer']}")
        print()

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m app.ingest <path_to_faq.pdf or .docx>")
    else:
        ingest(sys.argv[1])