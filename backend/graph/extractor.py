import re
import json
from backend import config

class EntityExtractor:
    def __init__(self):
        # Compiled regexes for standard industrial entity tokens
        self.equip_regex = re.compile(r'\b(Compressor-C104|Pump-P102|C-104|P-102)\b', re.IGNORECASE)
        self.personnel_regex = re.compile(
            r'\b(Alex Mercer|Siddharth Sharma|Karan Malhotra|John Doe|R\.\s*K\.\s*Sen|V\.\s*Prasad)\b', 
            re.IGNORECASE
        )
        self.reg_regex = re.compile(
            r'\b(REG-FACTORY-ACT-S31|REG-OISD-129-S53|REG-OISD-116-S62|Factory Act|OISD-129|OISD-116)\b', 
            re.IGNORECASE
        )
        self.param_regex = re.compile(
            r'\b(vibration|temperature|pressure|oil pressure|flow rate|discharge temperature|bearing temperature|mechanical seal)\b',
            re.IGNORECASE
        )

    def extract_from_chunk(self, chunk_id: str, content: str, metadata: dict) -> dict:
        """Extract nodes and edges from a given document/log chunk using rules."""
        nodes = []
        edges = []
        
        # Determine the primary context node based on chunk type
        chunk_type = metadata.get("type", "unknown")
        
        # 1. Extract Equipment
        equip_matches = self.equip_regex.findall(content)
        equip_tags = list(set([self._normalize_tag(t) for t in equip_matches]))
        for eq in equip_tags:
            nodes.append({
                "id": eq,
                "label": eq,
                "type": "Equipment",
                "properties": {"status": "Active" if eq == "Pump-P102" else "Warning"}
            })

        # 2. Extract Personnel
        people_matches = self.personnel_regex.findall(content)
        people = list(set([p.strip() for p in people_matches]))
        for person in people:
            nodes.append({
                "id": person,
                "label": person,
                "type": "Personnel",
                "properties": {"role": "Technician" if "Manager" not in person else "Manager"}
            })

        # 3. Extract Regulatory Reference
        reg_matches = self.reg_regex.findall(content)
        regs = list(set([self._normalize_reg(r) for r in reg_matches]))
        for reg in regs:
            nodes.append({
                "id": reg,
                "label": reg,
                "type": "RegulatoryClause",
                "properties": {"source": "OISD" if "OISD" in reg else "Factory Act"}
            })

        # 4. Contextual primary node mapping
        primary_node_id = chunk_id
        primary_node_label = chunk_id
        
        if chunk_type == "maintenance_log":
            primary_node_label = f"Maint Log {metadata.get('date', chunk_id)}"
            status = metadata.get("status", "Normal")
            nodes.append({
                "id": primary_node_id,
                "label": primary_node_label,
                "type": "MaintenanceRecord",
                "properties": {
                    "date": metadata.get("date"),
                    "status": status,
                    "technician": metadata.get("technician", "Unknown")
                }
            })
            
            # Create edges from maintenance record
            for eq in equip_tags:
                edges.append({
                    "source": primary_node_id,
                    "target": eq,
                    "type": "ASSOCIATED_WITH",
                    "properties": {}
                })
            for person in people:
                edges.append({
                    "source": primary_node_id,
                    "target": person,
                    "type": "MAINTAINED_BY",
                    "properties": {}
                })
                
        elif chunk_type == "incident_report":
            primary_node_label = f"Incident {metadata.get('date', chunk_id)}"
            nodes.append({
                "id": primary_node_id,
                "label": primary_node_label,
                "type": "IncidentReport",
                "properties": {
                    "date": metadata.get("date"),
                    "severity": metadata.get("severity", "High")
                }
            })
            
            for eq in equip_tags:
                edges.append({
                    "source": primary_node_id,
                    "target": eq,
                    "type": "TRIGGERED",
                    "properties": {}
                })
                
        elif chunk_type == "procedure":
            primary_node_label = f"SOP {chunk_id}"
            nodes.append({
                "id": primary_node_id,
                "label": primary_node_label,
                "type": "Procedure",
                "properties": {
                    "author": metadata.get("author", "Unknown"),
                    "ref_clause": metadata.get("reference_clause", "")
                }
            })
            
            for eq in equip_tags:
                edges.append({
                    "source": primary_node_id,
                    "target": eq,
                    "type": "RELIANT_ON",
                    "properties": {}
                })
            # Link SOP to the regulation it references
            ref_clause = metadata.get("reference_clause", "")
            if ref_clause:
                norm_clause = self._normalize_reg(ref_clause)
                edges.append({
                    "source": primary_node_id,
                    "target": norm_clause,
                    "type": "COMPLIES_WITH",
                    "properties": {}
                })

        # Relate Equipment and Regulations if found in the same context
        if chunk_type == "regulation":
            for eq in equip_tags:
                edges.append({
                    "source": eq,
                    "target": primary_node_id,
                    "type": "INSPECTED_UNDER",
                    "properties": {}
                })

        return {"nodes": nodes, "edges": edges}

    def _normalize_tag(self, tag: str) -> str:
        tag_clean = tag.lower()
        if "c104" in tag_clean or "c-104" in tag_clean:
            return "Compressor-C104"
        if "p102" in tag_clean or "p-102" in tag_clean:
            return "Pump-P102"
        return tag

    def _normalize_reg(self, reg: str) -> str:
        reg_clean = reg.lower()
        if "factory" in reg_clean or "s31" in reg_clean:
            return "REG-FACTORY-ACT-S31"
        if "129" in reg_clean:
            return "REG-OISD-129-S53"
        if "116" in reg_clean:
            return "REG-OISD-116-S62"
        return reg

extractor = EntityExtractor()
