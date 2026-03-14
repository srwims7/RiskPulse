"""
RiskPulse — action_engine.py
-----------------------------
Automated workflow engine. When a risk is detected, this module
decides what to do and writes to two simulated external systems:

  System 1 — maintenance_log.csv
    Simulates a CMMS (Computerized Maintenance Management System).
    Each row is one work order / maintenance ticket.

  System 2 — equipment_status.json
    Simulates a real-time equipment registry.
    Each pump entry is updated with its current state.

In a real deployment these would be API calls to SAP PM or IBM Maximo.
For this prototype, writing to local files demonstrates the same
cross-system coordination logic.
"""

import csv
import json
import os
import uuid
from datetime import datetime

MAINTENANCE_LOG  = "maintenance_log.csv"
EQUIPMENT_STATUS = "equipment_status.json"

# What action to take at each risk level
WORKFLOW = {
    "normal":   {"action": "monitor",            "load_cut": 0,   "escalate": False, "status": "OPERATIONAL"},
    "warning":  {"action": "schedule_inspection","load_cut": 10,  "escalate": False, "status": "WATCH"},
    "high":     {"action": "maintenance_alert",  "load_cut": 20,  "escalate": True,  "status": "REDUCED"},
    "critical": {"action": "emergency_shutdown", "load_cut": 100, "escalate": True,  "status": "OFFLINE"},
}


def _init_csv():
    """Create the CSV with headers if it doesn't exist yet."""
    if not os.path.exists(MAINTENANCE_LOG):
        with open(MAINTENANCE_LOG, "w", newline="") as f:
            csv.writer(f).writerow([
                "ticket_id", "pump_id", "risk_level", "risk_score",
                "temperature_c", "pressure_psi", "vibration_g", "flow_rate_gpm",
                "likely_cause", "recommended_action", "priority",
                "load_reduction_pct", "status", "created_at",
            ])


def _load_status() -> dict:
    if os.path.exists(EQUIPMENT_STATUS):
        with open(EQUIPMENT_STATUS) as f:
            return json.load(f)
    return {}


def _save_status(data: dict):
    with open(EQUIPMENT_STATUS, "w") as f:
        json.dump(data, f, indent=2)


def create_ticket(pump_id: str, risk: dict, features: dict, ai_result: dict) -> dict:
    """
    Write one work order row to maintenance_log.csv (System 1).
    Returns the ticket dict so callers can reference the ticket ID.
    """
    _init_csv()
    wf        = WORKFLOW.get(risk["level"], WORKFLOW["warning"])
    ticket_id = f"WO-{uuid.uuid4().hex[:6].upper()}"

    row = {
        "ticket_id":         ticket_id,
        "pump_id":           pump_id,
        "risk_level":        risk["level"],
        "risk_score":        risk["score"],
        "temperature_c":     features["temperature"],
        "pressure_psi":      features["pressure"],
        "vibration_g":       features["vibration"],
        "flow_rate_gpm":     features["flow_rate"],
        "likely_cause":      ai_result.get("likely_cause", "Unknown"),
        "recommended_action":ai_result.get("action", "Inspect"),
        "priority":          ai_result.get("priority", 3),
        "load_reduction_pct":wf["load_cut"],
        "status":            "OPEN",
        "created_at":        datetime.now().isoformat(),
    }

    with open(MAINTENANCE_LOG, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(row.keys())).writerow(row)

    print(f"  [ACT] Ticket {ticket_id} → {MAINTENANCE_LOG}  ({pump_id} | {risk['level'].upper()} | P{row['priority']})")
    return row


def update_status(pump_id: str, risk: dict, features: dict, ticket_id: str) -> dict:
    """
    Update equipment_status.json (System 2) with the pump's current state.
    """
    wf     = WORKFLOW.get(risk["level"], WORKFLOW["warning"])
    status = _load_status()

    status[pump_id] = {
        "pump_id":        pump_id,
        "status":         wf["status"],
        "risk_level":     risk["level"],
        "risk_score":     risk["score"],
        "temperature_c":  features["temperature"],
        "pressure_psi":   features["pressure"],
        "vibration_g":    features["vibration"],
        "flow_rate_gpm":  features["flow_rate"],
        "load_pct":       max(0, features["load_pct"] - wf["load_cut"]),
        "hours_to_breach":risk["trend"]["hours_to_breach"],
        "open_ticket":    ticket_id,
        "escalated":      wf["escalate"],
        "last_updated":   datetime.now().isoformat(),
    }
    _save_status(status)
    print(f"  [ACT] {pump_id} status → {wf['status']}  ({EQUIPMENT_STATUS})")
    return status[pump_id]


def run_workflow(pump_id: str, risk: dict, features: dict, ai_result: dict) -> dict:
    """
    Decision engine: decide what to do based on risk level, then do it.
    Returns a summary of every action taken.
    """
    level   = risk["level"]
    wf      = WORKFLOW[level]
    actions = []

    if level == "normal":
        actions.append("No action required — continuing to monitor")
        return {"actions": actions, "ticket": None}

    # System 1: maintenance ticket
    ticket = create_ticket(pump_id, risk, features, ai_result)
    actions.append(f"Work order {ticket['ticket_id']} written to {MAINTENANCE_LOG} (Priority P{ticket['priority']})")

    # System 2: equipment status
    eq = update_status(pump_id, risk, features, ticket["ticket_id"])
    actions.append(f"Equipment status updated to {eq['status']} in {EQUIPMENT_STATUS}")

    if wf["load_cut"] > 0:
        actions.append(f"Pump load reduced by {wf['load_cut']}% (simulated control command)")

    if wf["escalate"]:
        actions.append(f"Escalation flag set — supervisor notification triggered")

    return {"actions": actions, "ticket": ticket, "eq_status": eq}


if __name__ == "__main__":
    from sensor_engine import simulate_sensor_data, extract_features
    from risk_engine   import evaluate_risk
    from ai_engine     import analyze

    df       = simulate_sensor_data("P-101", n=30, scenario="escalating")
    features = extract_features(df)
    risk     = evaluate_risk(features)
    ai_res   = analyze("P-101", risk, features)
    result   = run_workflow("P-101", risk, features, ai_res)

    print("\n=== Actions Taken ===")
    for a in result["actions"]:
        print(f"  • {a}")
