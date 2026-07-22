import re
from rank_bm25 import BM25Okapi
from backend import config
from backend.database import db_manager

def tokenize(text: str) -> list[str]:
    """Tokenize text for BM25 (lowercased, alphanumeric tokens)."""
    return re.findall(r'\b\w+\b', text.lower())

class HybridRetriever:
    def __init__(self):
        self.bm25 = None
        self.chunks = []
        self.rebuild_bm25_index()

    def rebuild_bm25_index(self):
        """Build/rebuild the BM25 index from all currently stored chunks in ChromaDB."""
        try:
            # Query all chunks from ChromaDB
            results = db_manager.collection.get()
            if not results or not results["documents"]:
                self.chunks = []
                self.bm25 = None
                return

            self.chunks = []
            corpus_tokens = []
            
            for i in range(len(results["documents"])):
                chunk = {
                    "id": results["ids"][i],
                    "content": results["documents"][i],
                    "metadata": results["metadatas"][i]
                }
                self.chunks.append(chunk)
                corpus_tokens.append(tokenize(chunk["content"]))
                
            if corpus_tokens:
                self.bm25 = BM25Okapi(corpus_tokens)
        except Exception as e:
            print(f"Error building BM25 index: {e}")
            self.bm25 = None

    def query_sparse(self, query: str, limit=10) -> list[dict]:
        """Query BM25 for sparse retrieval scores."""
        if not self.bm25 or not self.chunks:
            return []
            
        tokenized_query = tokenize(query)
        scores = self.bm25.get_scores(tokenized_query)
        
        # Pair chunks with scores
        scored_chunks = []
        for idx, score in enumerate(scores):
            if score > 0:
                chunk = self.chunks[idx].copy()
                chunk["score"] = float(score)
                scored_chunks.append(chunk)
                
        # Sort by score descending
        scored_chunks.sort(key=lambda x: x["score"], reverse=True)
        return scored_chunks[:limit]

    def retrieve(self, query: str, limit=5, rr_constant=60) -> list[dict]:
        """Perform hybrid retrieval using RRF and exact equipment tag boosting."""
        # 1. Query Vector store (Dense)
        dense_results = db_manager.query_dense(query, limit=limit * 2)
        
        # 2. Query BM25 (Sparse)
        sparse_results = self.query_sparse(query, limit=limit * 2)
        
        # 3. Reciprocal Rank Fusion (RRF)
        rrf_scores = {}
        all_items = {}
        
        # Process dense ranks
        for rank, item in enumerate(dense_results):
            doc_id = item["id"]
            all_items[doc_id] = item
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (1.0 / (rr_constant + rank + 1))
            
        # Process sparse ranks
        for rank, item in enumerate(sparse_results):
            doc_id = item["id"]
            if doc_id not in all_items:
                all_items[doc_id] = item
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (1.0 / (rr_constant + rank + 1))
            
        # Compile fusion list
        fused_results = []
        for doc_id, score in rrf_scores.items():
            item = all_items[doc_id].copy()
            item["rrf_score"] = score
            fused_results.append(item)
            
        # 4. Reranking: Equipment Tag exact match boosting
        # Extract potential tags from query (e.g. C-104, P-102, Compressor-C104, etc.)
        # Match pattern for typical equipment tags like C-104, P-102
        query_tags = set(re.findall(r'(?:[cC]ompressor|[pP]ump|[vV]essel|[vV]alve)?-?[cC]\d{3}|[pP]\d{3}', query))
        # Add basic string splits to match tags like "C-104" or "P-102"
        tag_matches = re.findall(r'\b[a-zA-Z]+-\d+\b', query)
        for t in tag_matches:
            query_tags.add(t.lower())
        # Also direct equipment tags like "c104", "p102"
        short_codes = re.findall(r'\b[cp]\d{3}\b', query.lower())
        for c in short_codes:
            # Normalize to have a dash (e.g. c104 -> c-104)
            norm = f"{c[0]}-{c[1:]}"
            query_tags.add(norm)
            query_tags.add(c)
            
        # Boost items matching query tags
        for item in fused_results:
            content = item["content"].lower()
            metadata = item.get("metadata", {})
            eq_tag = str(metadata.get("equipment_tag", "")).lower()
            
            boost = 1.0
            
            # Check if metadata tag matches query tags
            if eq_tag:
                # Normalise eq_tag for check
                eq_tag_norm = eq_tag.replace("compressor-", "").replace("pump-", "")
                for q_tag in query_tags:
                    if q_tag in eq_tag or eq_tag in q_tag or q_tag in eq_tag_norm:
                        boost += 0.5  # Heavy metadata tag match boost
                        
            # Check if exact tags are present in chunk text content
            for q_tag in query_tags:
                if q_tag in content:
                    boost += 0.2
                    
            item["final_score"] = item["rrf_score"] * boost

        # Sort by final boosted score
        fused_results.sort(key=lambda x: x["final_score"], reverse=True)
        return fused_results[:limit]

# Initialize singleton instance (will need index load)
retriever = HybridRetriever()
