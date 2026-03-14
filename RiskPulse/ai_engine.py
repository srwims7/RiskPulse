"""
RiskPulse — ai_engine.py
------------------------
Sends structured incident data to the Claude API and receives:
  - A plain-language explanation of what is happening
  - The most likely root cause based on sensor patterns
  - A recommended maintenance action
  - A short operator summary
  - A full technician report

If no API key is set, the module falls back to a deterministic
rule-based response with the same output structure — the rest of
the system works identically either way.
"""

import json
import os
import re
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# ── Historical failure data (from failures.csv — Microsoft Azure PdM dataset) ─
# Each entry: (failure description, component, number of historical occurrences)
FAILURE_HISTORY = {
    "P-101": [("Impeller failure",      "comp4", 4), ("Bearing wear",     "comp2", 2)],
    "P-102": [("Pump seal failure",     "comp1", 3), ("Motor overload",   "comp3", 1)],
    "P-103": [("Bearing wear",          "comp2", 3), ("Impeller erosion", "comp4", 2)],
    "P-104": [("Electrical fault",      "comp3", 2), ("Seal degradation", "comp1", 1)],
    "P-105": [("Drive shaft wear",      "comp2", 1)],
}


def _failure_context(pump_id: str) -> str:
    history = FAILURE_HISTORY.get(pump_id, [])
    if not history:
        return "No prior failure history on record."
    return "Prior failures: " + ", ".join(f"{desc} ({count}x)" for desc, _, count in history)


def _call_api(prompt: str) -> str | None:
    """Make one call to the Anthropic Claude API. Returns raw text or None."""
    try:
        import urllib.request
        payload = json.dumps({
            "model":      "claude-sonnet-4-20250514",
            "max_tokens": 900,
            "system": (
                "You are RiskPulse, an AI engine embedded in a prototype pump monitoring system "
                "for Chevron's Hack Island. Analyze the sensor data and return ONLY valid JSON — "
                "no markdown, no preamble. Keys required: "
                "likely_cause (string), action (string), summary (string), "
                "technician_report (string), priority (integer 1-4)."
            ),
            "messages": [{"role": "user", "content": prompt}],
        }).encode()

        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "Content-Type":      "application/json",
                "x-api-key":         ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())["content"][0]["text"]
    except Exception:
        return None


def _fallback(pump_id: str, risk: dict, features: dict) -> dict:
    """
    Rule-based fallback — same output shape as the API response.
    Used when no API key is present or when the API call fails.
    """
    level = risk["level"]
    history = FAILURE_HISTORY.get(pump_id, [])
    top_cause = history[0][0] if history else "mechanical wear"
    temp  = features["temperature"]
    vib   = features["vibration"]
    slope = risk["trend"]["slope"]
    htb   = risk["trend"]["hours_to_breach"]

    causes = {
        "normal":   f"All sensors within normal range. No cause for concern.",
        "warning":  f"Slow thermal rise ({slope:.2f}°C/hr) consistent with early-stage {top_cause}. Monitor closely.",
        "high":     f"Sustained temperature increase and elevated vibration pattern consistent with {top_cause}.",
        "critical": f"Multiple threshold breaches — strong indicator of {top_cause}. Immediate intervention required.",
    }
    actions = {
        "normal":   "Continue routine monitoring. Next scheduled check as normal.",
        "warning":  "Schedule preventive inspection within 48 hours. Reduce load by 10%.",
        "high":     "Dispatch technician within 4 hours. Reduce pump load by 20%. Log incident.",
        "critical": "IMMEDIATE SHUTDOWN. Emergency maintenance dispatch. Notify shift supervisor.",
    }
    priorities = {"normal": 4, "warning": 3, "high": 2, "critical": 1}

    htb_line = f"Trend predicts threshold breach in {htb} hours." if htb else "No imminent breach predicted by trend."

    summary = (
        f"Pump {pump_id} is showing {level.upper()} risk. "
        f"Temperature: {temp:.1f}°C, Vibration: {vib:.3f}g. "
        f"{htb_line} {actions[level]}."
    )

    report = (
        f"RISKPULSE INCIDENT REPORT\n"
        f"{'─'*36}\n"
        f"Pump ID:         {pump_id}\n"
        f"Risk Level:      {level.upper()}\n"
        f"Risk Score:      {risk['score']}/100\n"
        f"Timestamp:       {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
        f"SENSOR READINGS\n"
        f"  Temperature:   {temp:.1f}°C   (limit: 105°C)\n"
        f"  Pressure:      {features['pressure']:.1f} psi  (limit: 135 psi)\n"
        f"  Vibration:     {vib:.3f} g    (limit: 0.75 g)\n"
        f"  Flow Rate:     {features['flow_rate']:.1f} gpm  (floor: 12 gpm)\n"
        f"  Load:          {features['load_pct']:.1f}%\n\n"
        f"ANALYSIS\n"
        f"  Trend slope:   {slope:.3f} °C/hr\n"
        f"  Hours to breach: {htb if htb else 'N/A'}\n"
        f"  {_failure_context(pump_id)}\n\n"
        f"LIKELY CAUSE\n"
        f"  {causes[level]}\n\n"
        f"RECOMMENDED ACTION\n"
        f"  {actions[level]}\n\n"
        f"{'─'*36}\n"
        f"Generated autonomously by RiskPulse\n"
        f"Hack Island Operations — Chevron 2026"
    )

    return {
        "likely_cause": causes[level],
        "action":       actions[level],
        "summary":      summary,
        "technician_report": report,
        "priority":     priorities[level],
        "ai_powered":   False,
    }


def analyze(pump_id: str, risk: dict, features: dict) -> dict:
    """
    Main entry point. Tries the Claude API first, falls back gracefully.
    """
    if not ANTHROPIC_API_KEY:
        return _fallback(pump_id, risk, features)

    prompt = (
        f"Pump {pump_id} — {risk['level'].upper()} risk (score {risk['score']}/100)\n\n"
        f"Readings: temp={features['temperature']}°C, pressure={features['pressure']}psi, "
        f"vibration={features['vibration']}g, flow={features['flow_rate']}gpm, load={features['load_pct']}%\n"
        f"Trend: slope={risk['trend']['slope']}°C/hr, hours_to_breach={risk['trend']['hours_to_breach']}\n"
        f"Violations: {risk['violations']}\n"
        f"Anomalies: {risk['anomaly']['anomalies']}\n"
        f"Temp history (last 10): {features['temp_history']}\n"
        f"{_failure_context(pump_id)}\n\n"
        f"Return JSON only."
    )

    raw = _call_api(prompt)
    if not raw:
        return _fallback(pump_id, risk, features)

    try:
        clean  = re.sub(r"```(?:json)?|```", "", raw).strip()
        parsed = json.loads(clean)
        parsed["ai_powered"] = True
        parsed.setdefault("priority", {"normal":4,"warning":3,"high":2,"critical":1}.get(risk["level"],3))
        return parsed
    except Exception:
        return _fallback(pump_id, risk, features)


if __name__ == "__main__":
    from sensor_engine import simulate_sensor_data, extract_features
    from risk_engine   import evaluate_risk

    df       = simulate_sensor_data("P-101", n=30, scenario="escalating")
    features = extract_features(df)
    risk     = evaluate_risk(features)
    result   = analyze("P-101", risk, features)

    print(f"AI-powered : {result['ai_powered']}")
    print(f"Cause      : {result['likely_cause']}")
    print(f"Action     : {result['action']}")
    print(f"\n{result['technician_report']}")
