import json
from datetime import datetime
from pathlib import Path
from backend import config

def calculate_months_between(date1_str: str, date2_str: str) -> float:
    """Calculate the number of months between two YYYY-MM-DD dates."""
    d1 = datetime.strptime(date1_str, "%Y-%m-%d")
    d2 = datetime.strptime(date2_str, "%Y-%m-%d")
    return abs((d1.year - d2.year) * 12 + d1.month - d2.month)

class ComplianceAgent:
    def __init__(self, current_date="2026-07-22"):
        self.current_date = current_date

    def run_compliance_check(self) -> list[dict]:
        """Examine data corpus and detect regulatory and operational compliance gaps."""
        gaps = []
        
        # Load raw files dynamically
        raw_dir = config.RAW_DATA_DIR
        
        try:
            with open(raw_dir / "maintenance_records.json", "r", encoding="utf-8") as f:
                records = json.load(f)
            with open(raw_dir / "procedures.json", "r", encoding="utf-8") as f:
                procedures = json.load(f)
            with open(raw_dir / "regulations.json", "r", encoding="utf-8") as f:
                regs = json.load(f)
        except Exception as e:
            print(f"Error loading records in compliance agent: {e}")
            return []

        # -------------------------------------------------------------
        # GAP 1: Outdated Standard Operating Procedures (SOPs)
        # Check if SOP references outdated revision editions
        # -------------------------------------------------------------
        for proc in procedures:
            ref_clause = proc.get("ReferenceClause", "")
            title = proc.get("Title", "")
            sop_id = proc.get("ProcedureId", "")
            
            # Check for OISD-129 outdated reference (e.g. edition 2012 vs 2022)
            if "oisd-129" in ref_clause.lower() and "2012" in ref_clause:
                gaps.append({
                    "gap_id": f"GAP-SOP-{sop_id}-01",
                    "type": "outdated_procedure",
                    "equipment_tag": proc.get("EquipmentTag", "Unknown"),
                    "severity": "High",
                    "title": "Outdated OISD-129 Reference in SOP",
                    "description": (
                        f"Procedure '{title}' ({sop_id}) references the 2012 edition of OISD-STD-129. "
                        "The standard has been amended and superseded by the 2022 edition, which "
                        "enforces stricter vibration monitoring thresholds and lube oil sampling parameters."
                    ),
                    "remediation": "Update the SOP to align with OISD-STD-129 (October 2022 Amendment) and adjust thresholds."
                })

        # -------------------------------------------------------------
        # GAP 2: Missing Required Parameters in Inspection Logs
        # e.g., OISD-129-S53 requires vibration logging on monthly rounds.
        # Check if monthly rounds are missing parameter readings.
        # -------------------------------------------------------------
        for rec in records:
            eq_tag = rec.get("EquipmentTag", "")
            params = rec.get("Parameters", {})
            rec_id = rec.get("RecordId", "")
            activity_type = rec.get("ActivityType", "")
            
            if eq_tag == "Pump-P102" and "Inspection" in activity_type:
                # OISD-129 and P-102 manual requires logging vibration velocity
                if "VibrationVelocity_mms" not in params:
                    gaps.append({
                        "gap_id": f"GAP-LOG-{rec_id}-02",
                        "type": "missing_parameter",
                        "equipment_tag": eq_tag,
                        "severity": "Medium",
                        "title": "Missing Vibration Reading in Operational Inspection",
                        "description": (
                            f"Inspection record '{rec_id}' dated {rec.get('Date')} did not record the bearing "
                            "housing vibration level. Per OISD-129 Section 5.3, logging vibration velocity "
                            "is mandatory on rotating machinery handling flammable hydrocarbons to prevent dry-run/seal failure."
                        ),
                        "remediation": "Retrain field technicians to ensure vibration probes are carried and logs are filled."
                    })

        # -------------------------------------------------------------
        # GAP 3: Overdue Inspections
        # Check interval between the current date and the last record of:
        # - Hydrostatic testing (Factory Act, 24 months)
        # - Vibration / Oil analysis (OISD, 3 / 6 months)
        # -------------------------------------------------------------
        # Gather all inspection dates per equipment tag
        logs_by_eq = {}
        for rec in records:
            tag = rec.get("EquipmentTag", "")
            if tag not in logs_by_eq:
                logs_by_eq[tag] = []
            logs_by_eq[tag].append(rec)
            
        for tag in ["Compressor-C104", "Pump-P102"]:
            eq_logs = logs_by_eq.get(tag, [])
            # Sort logs by date descending
            eq_logs.sort(key=lambda x: x["Date"], reverse=True)
            
            # (A) Check Vibration Analysis frequency (OISD-129: every 3 months)
            vib_logs = [l for l in eq_logs if "VibrationVelocity_mms" in l.get("Parameters", {})]
            if not vib_logs:
                # Never inspected
                gaps.append({
                    "gap_id": f"GAP-OVERDUE-{tag}-01",
                    "type": "overdue_inspection",
                    "equipment_tag": tag,
                    "severity": "Critical",
                    "title": "Vibration Analysis Overdue",
                    "description": f"No record of vibration analysis found for {tag}. OISD-129 requires 3-month vibration intervals.",
                    "remediation": "Schedule immediate diagnostic vibration scanning."
                })
            else:
                last_vib_date = vib_logs[0]["Date"]
                months_elapsed = calculate_months_between(self.current_date, last_vib_date)
                limit = config.INSPECTION_INTERVALS_MONTHS.get(tag.split("-")[0], 3)
                if months_elapsed > limit:
                    gaps.append({
                        "gap_id": f"GAP-OVERDUE-{tag}-01",
                        "type": "overdue_inspection",
                        "equipment_tag": tag,
                        "severity": "Critical",
                        "title": f"Vibration Analysis Overdue by {round(months_elapsed - limit, 1)} Months",
                        "description": (
                            f"Last vibration analysis for {tag} was on {last_vib_date} ({round(months_elapsed, 1)} months ago). "
                            f"This violates OISD-STD-129 Section 5.3 which mandates vibration analysis every {limit} months."
                        ),
                        "remediation": f"Initiate vibration measurement on {tag} and enter results in the CMMS system."
                    })
                    
            # (B) Check Hydrostatic Pressure Testing (Factory Act S31: every 24 months)
            # Find if any log references hydrostatic testing or cylinder pressure test
            hydro_logs = [l for l in eq_logs if "hydrostatic" in l.get("Description", "").lower() or "pressure test" in l.get("Description", "").lower()]
            if not hydro_logs:
                # No records of hydrostatic testing found
                gaps.append({
                    "gap_id": f"GAP-OVERDUE-{tag}-02",
                    "type": "overdue_inspection",
                    "equipment_tag": tag,
                    "severity": "Critical",
                    "title": "Pressure Vessel Hydrostatic Test Overdue",
                    "description": (
                        f"No record of mandatory hydrostatic pressure testing found for {tag}. "
                        "The Factories Act 1948 Section 31 requires all pressure vessels operating above atmospheric pressure "
                        "to be hydrostatically tested to 1.5x design pressure every 24 months."
                    ),
                    "remediation": "Schedule plant shutdown window to perform cylinder hydrostatic testing at 22.5 barg."
                })
            else:
                last_hydro_date = hydro_logs[0]["Date"]
                months_elapsed = calculate_months_between(self.current_date, last_hydro_date)
                if months_elapsed > 24:
                    gaps.append({
                        "gap_id": f"GAP-OVERDUE-{tag}-02",
                        "type": "overdue_inspection",
                        "equipment_tag": tag,
                        "severity": "Critical",
                        "title": f"Hydrostatic Test Overdue by {round(months_elapsed - 24, 1)} Months",
                        "description": (
                            f"Last hydrostatic test for {tag} was completed on {last_hydro_date}. "
                            f"It is currently {round(months_elapsed, 1)} months elapsed, violating Section 31 of the Factories Act (24-month limit)."
                        ),
                        "remediation": "Prioritize pressure cylinder hydrostatic testing during next planned maintenance outage."
                    })
                    
        return gaps

compliance_agent = ComplianceAgent()
