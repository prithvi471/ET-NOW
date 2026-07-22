import re
from backend.rag.retriever import retriever
from backend.rag.llm import generate_llm_response
from backend.agents.compliance import compliance_agent
from backend.agents.patterns import pattern_engine

# Simulated in-memory session store
sessions = {}

def get_session_memory(session_id: str) -> dict:
    """Retrieve or initialize conversational memory for a given session."""
    if session_id not in sessions:
        sessions[session_id] = {
            "history": [],
            "last_equipment_tag": None
        }
    return sessions[session_id]

def resolve_query_context(query: str, session_mem: dict) -> str:
    """Resolve pronouns and implicit references using conversational state."""
    query_lower = query.lower()
    
    # 1. Inspect query for explicit equipment tag mentions
    tag = None
    if "c-104" in query_lower or "c104" in query_lower or "compressor" in query_lower:
        tag = "Compressor-C104"
    elif "p-102" in query_lower or "p102" in query_lower or "pump" in query_lower:
        tag = "Pump-P102"
        
    if tag:
        session_mem["last_equipment_tag"] = tag
        return query
        
    # 2. If no explicit equipment tag, but pronouns are used, inject the last tag
    pronouns = ["its", "it", "the machine", "the pump", "the compressor", "this equipment", "history", "logs"]
    last_tag = session_mem.get("last_equipment_tag")
    
    if last_tag and any(p in query_lower for p in pronouns):
        # Inject the tag explicitly
        resolved_query = f"{query} (concerning {last_tag})"
        return resolved_query
        
    return query

class PlantBrainOrchestrator:
    def __init__(self):
        pass

    def run_agent_workflow(self, query: str, session_id="default") -> dict:
        """Route the query to the correct agent node and compile the final response."""
        session_mem = get_session_memory(session_id)
        
        # 1. Resolve conversational pronouns
        resolved_query = resolve_query_context(query, session_mem)
        
        query_lower = query.lower()
        
        # 2. Route by intent
        # Route to Compliance Agent
        if any(w in query_lower for w in ["compliance", "gap", "violation", "audit", "factory act", "oisd"]):
            gaps = compliance_agent.run_compliance_check()
            
            # Format a text response explaining the gaps
            summary_parts = [
                "### Compliance Gap Summary Report",
                f"Active compliance checks executed against the asset inventory. **{len(gaps)}** gap(s) identified:\n"
            ]
            for idx, gap in enumerate(gaps):
                summary_parts.append(
                    f"{idx+1}. **[{gap['severity']}]** {gap['title']} ({gap['equipment_tag']})\n"
                    f"   - **Description:** {gap['description']}\n"
                    f"   - **Remediation:** {gap['remediation']}\n"
                )
                
            response_text = "\n".join(summary_parts)
            
            # Append to session history
            session_mem["history"].append({"role": "user", "content": query})
            session_mem["history"].append({"role": "assistant", "content": response_text})
            
            return {
                "answer": response_text,
                "citations": [
                    {"source": "regulations.json", "section": "Compliance Agent Run", "chunk_id": "compliance-agent", "content_snippet": "Active rules check against OISD & Factories Act."}
                ],
                "confidence_score": 0.95,
                "low_confidence_warning": False,
                "intent": "compliance_check",
                "data": gaps
            }
            
        # Route to Failure Pattern Engine
        elif any(w in query_lower for w in ["pattern", "failure mode", "incident recurring", "lessons learned", "why did it fail"]):
            patterns = pattern_engine.analyze_patterns()
            
            summary_parts = [
                "### Failure Pattern & Lessons Learned Analysis",
                f"Surfaced **{len(patterns)}** recurring failure patterns by cross-referencing maintenance logs with historical incident reports:\n"
            ]
            for idx, pat in enumerate(patterns):
                summary_parts.append(
                    f"{idx+1}. **[{pat['severity']}]** {pat['pattern_name']} ({', '.join(pat['equipment_tags'])})\n"
                    f"   - **Description:** {pat['description']}\n"
                    f"   - **Symptoms:** {', '.join(pat['symptoms'])}\n"
                    f"   - **Preventative Actions:** {pat['preventative_actions']}\n"
                )
                
            response_text = "\n".join(summary_parts)
            
            session_mem["history"].append({"role": "user", "content": query})
            session_mem["history"].append({"role": "assistant", "content": response_text})
            
            return {
                "answer": response_text,
                "citations": [
                    {"source": "incident_reports.json", "section": "Failure Analysis Node", "chunk_id": "failure-pattern-engine", "content_snippet": "Cross-reference check of logs and incidents."}
                ],
                "confidence_score": 0.9,
                "low_confidence_warning": False,
                "intent": "failure_patterns",
                "data": patterns
            }
            
        # Default Route: Retrieval / QA Agent (RAG)
        else:
            # Retrieve top-k chunks
            retrieved_chunks = retriever.retrieve(resolved_query, limit=4)
            
            # Generate answer
            llm_res = generate_llm_response(resolved_query, retrieved_chunks)
            
            # Append to session history
            session_mem["history"].append({"role": "user", "content": query})
            session_mem["history"].append({"role": "assistant", "content": llm_res["answer"]})
            
            # Pack response
            return {
                "answer": llm_res["answer"],
                "citations": llm_res["citations"],
                "confidence_score": llm_res["confidence_score"],
                "low_confidence_warning": llm_res["low_confidence_warning"],
                "intent": "retrieval_qa",
                "data": retrieved_chunks
            }

orchestrator = PlantBrainOrchestrator()
