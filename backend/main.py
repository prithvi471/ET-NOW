import json
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from backend import config
from backend.agents.flow import orchestrator
from backend.agents.compliance import compliance_agent
from backend.agents.patterns import pattern_engine
from backend.graph.manager import graph_manager

app = FastAPI(
    title="PlantBrain API",
    description="Industrial Knowledge Intelligence Platform - Backend API Services",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For hackathon/local prototyping, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    query: str
    session_id: str = "default"

@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "PlantBrain Backend",
        "llm_provider": config.LLM_PROVIDER
    }

@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    """Unified Expert Copilot Chat Endpoint."""
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    try:
        response = orchestrator.run_agent_workflow(request.query, request.session_id)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in chat execution: {str(e)}")

@app.get("/api/graph")
async def get_graph(query: str = Query(None, description="Fuzzy match for subgraph centering")):
    """Exposes full graph or filtered interactive subgraphs."""
    try:
        # Build graph dynamically if it's empty
        if len(graph_manager.graph.nodes) == 0:
            from backend.rag.chunker import load_and_chunk_all
            chunks = load_and_chunk_all()
            graph_manager.build_graph_from_chunks(chunks)
            
        if query:
            subgraph = graph_manager.get_subgraph_by_element(query, depth=1)
            return subgraph
        else:
            return graph_manager.get_full_graph_json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving graph: {str(e)}")

@app.get("/api/compliance")
async def get_compliance():
    """Retrieve active compliance gap flags."""
    try:
        gaps = compliance_agent.run_compliance_check()
        return gaps
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking compliance: {str(e)}")

@app.get("/api/patterns")
async def get_patterns():
    """Retrieve recurring failure pattern insights."""
    try:
        patterns = pattern_engine.analyze_patterns()
        return patterns
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing patterns: {str(e)}")

@app.get("/api/eval")
async def get_eval():
    """Retrieve stored evaluation harness scores, or run evaluation on demand."""
    try:
        if config.EVAL_RESULTS_PATH.exists():
            with open(config.EVAL_RESULTS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            # Run eval on demand if not present
            from backend.rag.eval import run_evaluation
            summary = run_evaluation()
            return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching eval: {str(e)}")

@app.post("/api/ingest")
async def trigger_ingestion():
    """Triggers clean chunking, uploads to ChromaDB, index updates, and runs eval."""
    try:
        from backend.rag.chunker import load_and_chunk_all
        from backend.database import db_manager
        from backend.rag.retriever import retriever
        from backend.rag.eval import run_evaluation
        
        # Load and chunk
        chunks = load_and_chunk_all()
        
        # Reset and add chunks
        ids = [c["id"] for c in chunks]
        docs = [c["content"] for c in chunks]
        metas = [c["metadata"] for c in chunks]
        db_manager.add_chunks(ids, docs, metas)
        
        # Rebuild BM25
        retriever.rebuild_bm25_index()
        
        # Build Graph
        graph_manager.build_graph_from_chunks(chunks)
        
        # Run eval
        summary = run_evaluation()
        
        return {
            "status": "success",
            "message": f"Successfully ingested {len(chunks)} chunks, updated indices, and rebuilt graph.",
            "evaluation_accuracy": summary.get("overall_accuracy", 0.0)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
