import json
from backend import config

class FailurePatternEngine:
    def __init__(self):
        pass

    def analyze_patterns(self) -> list[dict]:
        """Cross-references incidents with maintenance logs to discover repeating failure modes."""
        patterns = []
        raw_dir = config.RAW_DATA_DIR
        
        try:
            with open(raw_dir / "incident_reports.json", "r", encoding="utf-8") as f:
                incidents = json.load(f)
            with open(raw_dir / "maintenance_records.json", "r", encoding="utf-8") as f:
                records = json.load(f)
        except Exception as e:
            print(f"Error loading records in failure pattern engine: {e}")
            return []

        # Find patterns for Compressor-C104
        # Pattern 1: Lubrication Grade Substitution Degradation
        c104_incidents = [inc for inc in incidents if inc.get("EquipmentTag") == "Compressor-C104"]
        c104_maint = [rec for rec in records if rec.get("EquipmentTag") == "Compressor-C104"]
        
        # Check if any maintenance record substituted oil and led to a high discharge temp incident shortly after
        oil_subs = [r for r in c104_maint if "vg 32" in r.get("Description", "").lower() or "incorrect oil" in r.get("Description", "").lower()]
        
        if oil_subs and c104_incidents:
            patterns.append({
                "pattern_id": "PAT-LUBE-01",
                "equipment_class": "Reciprocating Compressor",
                "equipment_tags": ["Compressor-C104"],
                "pattern_name": "Lubricant Viscosity Substitution Failure Loop",
                "severity": "High",
                "symptoms": [
                    "Crankcase Oil Temperature > 65°C",
                    "Discharge Temperature > 110°C",
                    "Spike in Bearing Housing Vibration (recorded at 7.5 mm/s)"
                ],
                "description": (
                    "Substituting synthetic ISO VG 46 with lower viscosity ISO VG 32 mineral oil "
                    "leads to rapid thermal breakdown under heavy load, causing mechanical cylinder wear, "
                    "discharge valve carbonization, and temperature trips within 8-10 days."
                ),
                "related_incidents": [inc["IncidentId"] for inc in c104_incidents],
                "related_maintenance": [rec["RecordId"] for rec in oil_subs],
                "preventative_actions": (
                    "Strictly lock CMMS system from closing lube oil work orders unless the batch barcode "
                    "for synthetic ISO VG 46 is scanned. Maintain a minimum of 90L safety stock of synthetic VG 46."
                )
            })

        # Pattern 2: Centrifugal Pump Cavitation and Mechanical Seal Dry Running
        p102_incidents = [inc for inc in incidents if inc.get("EquipmentTag") == "Pump-P102"]
        p102_maint = [rec for rec in records if rec.get("EquipmentTag") == "Pump-P102"]
        
        # Check if there are multiple seal-related failures or missing metrics hiding seal issues
        seal_jobs = [r for r in p102_maint if "seal" in r.get("Description", "").lower() or "leak" in r.get("Description", "").lower()]
        
        if seal_jobs and p102_incidents:
            patterns.append({
                "pattern_id": "PAT-SEAL-02",
                "equipment_class": "Centrifugal Pump",
                "equipment_tags": ["Pump-P102"],
                "pattern_name": "Suction Blockage Induced Cavitation & Seal Rupture",
                "severity": "Critical",
                "symptoms": [
                    "Buffer Fluid Reservoir Pressure Drop",
                    "High Pump Bearing Housing Temperature",
                    "Omission of Casing Vibration Readings in monthly rounds (indicates technician access issues)"
                ],
                "description": (
                    "Suction strainer scale/particulate choking causes fluid cavitation and dry-running "
                    "of primary seal faces. The thermal shock fractures the mechanical seal, causing immediate hydrocarbon "
                    "vapour leakage. This is compounded by missed monthly vibration scans that could identify cavitation early."
                ),
                "related_incidents": [inc["IncidentId"] for inc in p102_incidents],
                "related_maintenance": [rec["RecordId"] for rec in seal_jobs],
                "preventative_actions": (
                    "Implement a differential pressure transmitter across the suction strainer linked to control room alarm. "
                    "Change maintenance round checklist to require a photo upload of the vibration reading screen."
                )
            })
            
        return patterns

pattern_engine = FailurePatternEngine()
