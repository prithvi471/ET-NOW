import chromadb
from backend import config

class DatabaseManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
            cls._instance._init_db()
        return cls._instance

    def _init_db(self):
        # Initialize persistent ChromaDB client
        self.client = chromadb.PersistentClient(path=str(config.DB_DIR))
        # Create or get collection
        # Note: ChromaDB default embedding function runs locally and uses all-MiniLM-L6-v2.
        self.collection = self.client.get_or_create_collection(
            name=config.CHROMA_COLLECTION_NAME
        )

    def add_chunks(self, ids, documents, metadatas):
        """Add chunks to vector collection."""
        if not ids:
            return
        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas
        )

    def query_dense(self, query_text, limit=10):
        """Query vector database for similar chunks."""
        results = self.collection.query(
            query_texts=[query_text],
            n_results=limit
        )
        
        # Flatten and format results
        formatted_results = []
        if results and results["documents"] and len(results["documents"]) > 0:
            docs = results["documents"][0]
            metas = results["metadatas"][0]
            ids = results["ids"][0]
            distances = results["distances"][0] if "distances" in results else [0.0] * len(docs)
            
            for i in range(len(docs)):
                formatted_results.append({
                    "id": ids[i],
                    "content": docs[i],
                    "metadata": metas[i],
                    "distance": distances[i],
                    "score": 1.0 / (1.0 + distances[i])  # Convert distance to a similarity score
                })
        return formatted_results

    def get_all_documents(self):
        """Retrieve all documents in the database."""
        return self.collection.get()

# Singleton helper
db_manager = DatabaseManager()
