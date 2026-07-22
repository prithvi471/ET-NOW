import json
import re
from pathlib import Path
from backend import config

def parse_txt_sections(file_path: Path, doc_name: str) -> list[dict]:
    """Parse manual text files into section-aware chunks."""
    content = file_path.read_text(encoding="utf-8")
    
    # Split content by headers like "SECTION X: ..."
    pattern = r"(SECTION \d+:[^\n]+)"
    parts = re.split(pattern, content)
    
    chunks = []
    
    # The first element is the document header before SECTION 1
    doc_header = parts[0].strip()
    equipment_tag = "Unknown"
    # Try to extract equipment tag from header
    tag_match = re.search(r"Equipment Tag:\s*([\w\-]+)", doc_header)
    if tag_match:
        equipment_tag = tag_match.group(1)
        
    # Create a chunk for the document header/intro
    if doc_header:
        chunks.append({
            "id": f"{doc_name}-header",
            "content": doc_header,
            "metadata": {
                "source": doc_name,
                "section": "Header",
                "equipment_tag": equipment_tag,
                "type": "manual_header"
            }
        })
        
    # Iterate through parts and pair sections with contents
    for i in range(1, len(parts), 2):
        section_title = parts[i].strip()
        section_content = parts[i+1].strip() if i+1 < len(parts) else ""
        
        # Combine section title and content for retrieval context
        full_chunk_text = f"{section_title}\n{section_content}"
        
        # Clean section key
        section_key = section_title.split(":")[0].strip()
        
        chunks.append({
            "id": f"{doc_name}-{section_key.lower().replace(' ', '-')}",
            "content": full_chunk_text,
            "metadata": {
                "source": doc_name,
                "section": section_title,
                "equipment_tag": equipment_tag,
                "type": "manual_section"
            }
        })
        
    return chunks

def parse_json_records(file_path: Path, doc_name: str) -> list[dict]:
    """Parse JSON data files (maintenance, incidents, regulations, SOPs) into semantic chunks."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    chunks = []
    
    for idx, item in enumerate(data):
        # Determine the item identifier
        item_id = item.get("RecordId") or item.get("IncidentId") or item.get("ClauseId") or item.get("ProcedureId") or f"{doc_name}-{idx}"
        
        # Build metadata and format queryable text representation
        metadata = {
            "source": doc_name,
            "id": item_id,
            "type": "unknown"
        }
        
        text_parts = []
        
        # Format based on the object schema
        if "RecordId" in item:
            metadata["type"] = "maintenance_log"
            metadata["equipment_tag"] = item.get("EquipmentTag", "Unknown")
            metadata["date"] = item.get("Date", "")
            metadata["status"] = item.get("Status", "Normal")
            
            text_parts = [
                f"MAINTENANCE RECORD: {item_id}",
                f"Equipment Tag: {item.get('EquipmentTag')}",
                f"Date: {item.get('Date')}",
                f"Technician: {item.get('Technician')}",
                f"Activity Type: {item.get('ActivityType')}",
                f"Status: {item.get('Status')}",
                f"Description: {item.get('Description')}"
            ]
            if "Parameters" in item:
                params_str = ", ".join([f"{k}: {v}" for k, v in item["Parameters"].items()])
                text_parts.append(f"Recorded Parameters: {params_str}")
                
        elif "IncidentId" in item:
            metadata["type"] = "incident_report"
            metadata["equipment_tag"] = item.get("EquipmentTag", "Unknown")
            metadata["date"] = item.get("Date", "")
            metadata["severity"] = item.get("Severity", "High")
            
            text_parts = [
                f"INCIDENT REPORT: {item_id}",
                f"Title: {item.get('Title')}",
                f"Equipment Tag: {item.get('EquipmentTag')}",
                f"Date: {item.get('Date')}",
                f"Severity: {item.get('Severity')}",
                f"Incident Description: {item.get('Description')}",
                f"Investigation Findings: {item.get('Investigation')}",
                f"Corrective Actions: {item.get('CorrectiveActions')}"
            ]
            
        elif "ClauseId" in item:
            metadata["type"] = "regulation"
            metadata["clause_id"] = item_id
            
            text_parts = [
                f"REGULATION CLAUSE: {item_id}",
                f"Source: {item.get('Source')}",
                f"Title: {item.get('Title')}",
                f"Effective Date: {item.get('EffectiveDate')}",
                f"Requirements:"
            ]
            for req in item.get("Requirements", []):
                text_parts.append(f"- {req}")
                
        elif "ProcedureId" in item:
            metadata["type"] = "procedure"
            metadata["equipment_tag"] = item.get("EquipmentTag", "Unknown")
            metadata["reference_clause"] = item.get("ReferenceClause", "")
            
            text_parts = [
                f"PROCEDURE: {item_id}",
                f"Title: {item.get('Title')}",
                f"Equipment Tag: {item.get('EquipmentTag')}",
                f"Author: {item.get('Author')}",
                f"Revision Date: {item.get('RevisionDate')}",
                f"Reference Clause: {item.get('ReferenceClause')}",
                f"Operational Steps:"
            ]
            for step_idx, step in enumerate(item.get("Steps", [])):
                text_parts.append(f"{step_idx + 1}. {step}")
                
        # Merge formatted text
        content_text = "\n".join(text_parts)
        
        chunks.append({
            "id": item_id,
            "content": content_text,
            "metadata": metadata
        })
        
    return chunks

def load_and_chunk_all() -> list[dict]:
    """Scans raw data directory and splits all resources into structured chunks."""
    raw_dir = config.RAW_DATA_DIR
    all_chunks = []
    
    for path in raw_dir.glob("*"):
        if path.suffix == ".txt":
            # Treat as manual txt section chunks
            doc_name = path.name
            sections = parse_txt_sections(path, doc_name)
            all_chunks.extend(sections)
        elif path.suffix == ".json":
            # Treat as structured logs
            doc_name = path.name
            records = parse_json_records(path, doc_name)
            all_chunks.extend(records)
            
    return all_chunks
