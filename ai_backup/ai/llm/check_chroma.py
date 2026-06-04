import chromadb
from chromadb.utils import embedding_functions

ef = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)
client = chromadb.PersistentClient(path="app/chroma_db")
col    = client.get_collection(name="faq", embedding_function=ef)

results = col.get()
total   = len(results["ids"])
print(f"Total entries in ChromaDB: {total}")

if total == 0:
    print("Nothing was ingested! Check your FAQ document format.")
else:
    for i, doc in enumerate(results["documents"][:5]):
        print(f"\n--- Entry {i+1} ---")
        print(f"Q: {doc}")
        print(f"A: {results['metadatas'][i]['answer']}")