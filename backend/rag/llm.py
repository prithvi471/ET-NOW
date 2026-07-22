import re
import os
from backend import config

# Try to import SDKs but handle missing modules gracefully
try:
    from groq import Groq
except ImportError:
    Groq = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None


def generate_mock_response(query: str, retrieved_chunks: list[dict]) -> dict:
    """Generate a highly contextual mock response by extracting relevant sentences from chunks."""
    if not retrieved_chunks:
        return {
            "answer": "No relevant documents found in the database. I cannot answer this query.",
            "citations": [],
            "confidence_score": 0.0,
            "low_confidence_warning": True
        }

    # Extract keywords from query
    keywords = [w.lower() for w in re.findall(r'\b\w{4,}\b', query)]
    
    sentences = []
    citations = []
    seen_sources = set()
    
    # Simple extraction loop
    for chunk in retrieved_chunks:
        content = chunk["content"]
        source = chunk["metadata"].get("source", "Unknown Document")
        section = chunk["metadata"].get("section") or chunk["metadata"].get("id") or "General"
        
        # Split content into sentences/lines
        lines = [line.strip() for line in content.split("\n") if line.strip()]
        
        relevant_lines = []
        for line in lines:
            # Check if line matches query keywords or equipment tags
            line_lower = line.lower()
            match_count = sum(1 for kw in keywords if kw in line_lower)
            if match_count > 0 or any(code in line_lower for code in ["c-104", "p-102", "c104", "p102"]):
                # Clean prefix lists
                clean_line = re.sub(r'^-\s*', '', line)
                relevant_lines.append(clean_line)
                
        if relevant_lines:
            citation_label = f"[{source}, {section}]"
            # Join relevant lines and append citation
            paragraph = " ".join(relevant_lines)
            sentences.append(f"{paragraph} {citation_label}")
            
            citation_info = {
                "source": source,
                "section": section,
                "chunk_id": chunk["id"],
                "content_snippet": paragraph[:150] + "..." if len(paragraph) > 150 else paragraph
            }
            if (source, section) not in seen_sources:
                citations.append(citation_info)
                seen_sources.add((source, section))

    # If no specific lines match, just grab the first line of the top 2 chunks
    if not sentences:
        for chunk in retrieved_chunks[:2]:
            source = chunk["metadata"].get("source", "Unknown Document")
            section = chunk["metadata"].get("section") or chunk["metadata"].get("id") or "General"
            text = chunk["content"].split("\n")[0]
            citation_label = f"[{source}, {section}]"
            sentences.append(f"{text} {citation_label}")
            
            citations.append({
                "source": source,
                "section": section,
                "chunk_id": chunk["id"],
                "content_snippet": text
            })

    # Estimate confidence based on top chunk score
    top_score = retrieved_chunks[0].get("final_score", 0.5)
    # Normalize score to 0.0 - 1.0 range
    confidence_score = min(max(top_score * 10, 0.1), 0.98)
    
    # If the top score is very low, raise the low confidence warning
    low_confidence_warning = confidence_score < 0.35

    # Assemble answer
    intro = f"Based on industrial documentation, here is what I found regarding your query:\n\n"
    body = "\n\n".join(sentences)
    
    if low_confidence_warning:
        body += "\n\n*Warning: The retrieved references had low relevance scores. Please verify with field engineers.*"

    return {
        "answer": intro + body,
        "citations": citations,
        "confidence_score": round(confidence_score, 2),
        "low_confidence_warning": low_confidence_warning
    }


def generate_llm_response(query: str, retrieved_chunks: list[dict]) -> dict:
    """Generate RAG response using Groq, Gemini, or Mock fallback."""
    provider = config.LLM_PROVIDER
    
    # If API keys are missing, override provider to mock
    if provider == "groq" and not config.GROQ_API_KEY:
        provider = "mock"
    elif provider == "gemini" and not config.GEMINI_API_KEY:
        provider = "mock"
        
    if provider == "mock":
        return generate_mock_response(query, retrieved_chunks)

    # Format context for live LLM
    context_blocks = []
    citations_lookup = []
    
    for idx, chunk in enumerate(retrieved_chunks):
        ref_id = idx + 1
        src = chunk["metadata"].get("source", "Unknown")
        sect = chunk["metadata"].get("section") or chunk["metadata"].get("id") or "General"
        
        context_blocks.append(
            f"Reference [{ref_id}]:\n"
            f"Source: {src}\n"
            f"Section: {sect}\n"
            f"Content:\n{chunk['content']}\n"
            f"----------------------------------------"
        )
        
        citations_lookup.append({
            "ref_id": ref_id,
            "source": src,
            "section": sect,
            "chunk_id": chunk["id"],
            "content_snippet": chunk["content"][:150] + "..."
        })

    context_str = "\n".join(context_blocks)
    
    system_prompt = (
        "You are PlantBrain, an AI-powered industrial intelligence specialist for asset-intensive plants.\n"
        "Your task is to answer the user's technical query strictly using the provided context references.\n"
        "Rules:\n"
        "1. Every claim, limit, parameter, and event must be cited back to the context using bracketed index numbers, e.g. [1] or [2, 3].\n"
        "2. Do not generalize or make up values. If details are not in the context, explicitly say they are not documented.\n"
        "3. Keep descriptions factual, concise, and structured for maintenance technicians.\n"
        "4. If the references do not contain enough information to answer the question, state that clearly.\n"
        "5. Output format must be clear Markdown."
    )
    
    user_prompt = (
        f"Context References:\n{context_str}\n\n"
        f"User Query: {query}\n\n"
        f"Answer:"
    )

    answer_text = ""
    
    # Groq Llama 3.3 70B Generation
    if provider == "groq":
        try:
            client = Groq(api_key=config.GROQ_API_KEY)
            completion = client.chat.completions.create(
                model="llama3-70b-8192",  # Standard Llama 3 70B model identifier on Groq
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                max_tokens=1024
            )
            answer_text = completion.choices[0].message.content
        except Exception as e:
            print(f"Groq API error: {e}. Falling back to mock response.")
            return generate_mock_response(query, retrieved_chunks)

    # Gemini Generation
    elif provider == "gemini":
        try:
            genai.configure(api_key=config.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-1.5-flash')
            response = model.generate_content(
                f"{system_prompt}\n\n{user_prompt}"
            )
            answer_text = response.text
        except Exception as e:
            print(f"Gemini API error: {e}. Falling back to mock response.")
            return generate_mock_response(query, retrieved_chunks)

    # Map bracketed numbers in LLM response back to citations
    active_citations = []
    ref_matches = re.findall(r'\[(\d+)\]', answer_text)
    # Also support comma separated citations like [1, 2]
    comma_matches = re.findall(r'\[(\d+(?:\s*,\s*\d+)*)\]', answer_text)
    
    citation_ids = set()
    for match in ref_matches:
        citation_ids.add(int(match))
    for match in comma_matches:
        for idx_str in match.split(","):
            try:
                citation_ids.add(int(idx_str.strip()))
            except ValueError:
                pass

    for ref_id in sorted(list(citation_ids)):
        if 0 < ref_id <= len(citations_lookup):
            active_citations.append(citations_lookup[ref_id - 1])

    # If LLM didn't format citations but answered, link the top 2 sources anyway
    if not active_citations and len(citations_lookup) > 0:
        active_citations = citations_lookup[:min(2, len(citations_lookup))]

    top_score = retrieved_chunks[0].get("final_score", 0.5)
    confidence_score = min(max(top_score * 10, 0.1), 0.98)
    low_confidence_warning = confidence_score < 0.35

    return {
        "answer": answer_text,
        "citations": active_citations,
        "confidence_score": round(confidence_score, 2),
        "low_confidence_warning": low_confidence_warning
    }
