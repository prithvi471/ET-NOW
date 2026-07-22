import json
from backend import config
from backend.agents.flow import orchestrator

# Pre-defined domain-expert benchmark dataset
BENCHMARK_QA = [
    {
        "query": "What is the recommended lube oil grade for Compressor C-104?",
        "expected_keywords": ["ISO VG 46", "synthetic"],
        "expected_sources": ["c104_manual.txt"],
        "category": "Equipment Specifications"
    },
    {
        "query": "What are the Factory Act safety requirements for pressure plants like C-104?",
        "expected_keywords": ["hydrostatic", "24 months", "1.5 times", "safety valves"],
        "expected_sources": ["regulations.json"],
        "category": "Regulatory Safety"
    },
    {
        "query": "Why did Compressor C-104 fail in July 2025?",
        "expected_keywords": ["ISO VG 32", "viscosity", "high discharge temperature", "wear", "clogged filter"],
        "expected_sources": ["incident_reports.json", "maintenance_records.json"],
        "category": "Incident Investigation"
    },
    {
        "query": "What is the bearing housing vibration limit for centrifugal feed pump P-102?",
        "expected_keywords": ["2.8 mm/s", "Alarm Limit: 4.5 mm/s"],
        "expected_sources": ["p102_manual.txt"],
        "category": "Equipment Mechanical Limits"
    },
    {
        "query": "What type of mechanical seal is required for Pump-P102 and what is its flushing plan?",
        "expected_keywords": ["tandem mechanical seal", "Plan 52", "buffer fluid"],
        "expected_sources": ["p102_manual.txt", "regulations.json"],
        "category": "Mechanical Integrity"
    }
]

def run_evaluation() -> dict:
    """Run all benchmark queries against the orchestrator and score the responses."""
    results = []
    total_keyword_score = 0.0
    total_citation_score = 0.0
    
    for qa in BENCHMARK_QA:
        query = qa["query"]
        expected_kws = qa["expected_keywords"]
        expected_srcs = qa["expected_sources"]
        
        # Invoke the active RAG orchestrator pipeline
        response = orchestrator.run_agent_workflow(query, session_id="eval-harness-session")
        
        answer = response["answer"]
        citations = response.get("citations", [])
        
        # 1. Score Keywords (Case Insensitive)
        matched_kws = []
        answer_lower = answer.lower()
        for kw in expected_kws:
            if kw.lower() in answer_lower:
                matched_kws.append(kw)
        
        kw_score = len(matched_kws) / len(expected_kws) if expected_kws else 1.0
        total_keyword_score += kw_score
        
        # 2. Score Citations
        matched_srcs = []
        cited_files = [c.get("source", "").lower() for c in citations]
        for src in expected_srcs:
            # Check if any cited file name contains the expected source string
            if any(src.lower() in cf for cf in cited_files):
                matched_srcs.append(src)
                
        citation_score = len(matched_srcs) / len(expected_srcs) if expected_srcs else 1.0
        total_citation_score += citation_score
        
        results.append({
            "query": query,
            "category": qa["category"],
            "expected_keywords": expected_kws,
            "matched_keywords": matched_kws,
            "keyword_score": round(kw_score, 2),
            "expected_sources": expected_srcs,
            "matched_sources": matched_srcs,
            "citation_score": round(citation_score, 2),
            "confidence_score": response.get("confidence_score", 0.0),
            "answer_snippet": answer[:150] + "..." if len(answer) > 150 else answer
        })

    num_queries = len(BENCHMARK_QA)
    avg_kw_score = total_keyword_score / num_queries if num_queries else 0.0
    avg_citation_score = total_citation_score / num_queries if num_queries else 0.0
    overall_accuracy = (avg_kw_score + avg_citation_score) / 2.0
    
    summary = {
        "overall_accuracy": round(overall_accuracy, 2),
        "average_keyword_score": round(avg_kw_score, 2),
        "average_citation_score": round(avg_citation_score, 2),
        "total_queries_run": num_queries,
        "results": results
    }
    
    # Save the output to JSON
    try:
        with open(config.EVAL_RESULTS_PATH, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"Evaluation report written successfully to {config.EVAL_RESULTS_PATH}")
    except Exception as e:
        print(f"Failed to write evaluation report: {e}")
        
    return summary

if __name__ == "__main__":
    # If run directly as a script
    print("Starting PlantBrain Ingestion & Evaluation Run...")
    # Import locally to avoid circular dependencies
    from backend.rag.chunker import load_and_chunk_all
    from backend.database import db_manager
    from backend.rag.retriever import retriever
    
    print("Step 1: Chunking raw document corpus...")
    chunks = load_and_chunk_all()
    print(f"Found {len(chunks)} chunks.")
    
    print("Step 2: Uploading chunks to ChromaDB...")
    ids = [c["id"] for c in chunks]
    docs = [c["content"] for c in chunks]
    metas = [c["metadata"] for c in chunks]
    db_manager.add_chunks(ids, docs, metas)
    
    print("Step 3: Rebuilding BM25 Sparse Index...")
    retriever.rebuild_bm25_index()
    
    print("Step 4: Building Knowledge Graph relationships...")
    from backend.graph.manager import graph_manager
    graph_manager.build_graph_from_chunks(chunks)
    
    print("Step 5: Executing RAG evaluation harness...")
    summary = run_evaluation()
    print(f"Done! Overall Accuracy: {summary['overall_accuracy'] * 100}%")
