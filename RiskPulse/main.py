"""
RiskPulse — main.py
--------------------
Runs the full four-step pipeline for one or all pumps.

Usage:
  python main.py                      # P-101, escalating scenario
  python main.py --pump P-102         # different pump
  python main.py --scenario critical  # different scenario
  python main.py --all                # all 5 pumps
"""

import argparse
from datetime import datetime

from sensor_engine import simulate_sensor_data, extract_features, PUMP_IDS
from risk_engine   import evaluate_risk
from ai_engine     import analyze
from action_engine import run_workflow

SCENARIOS = {
    "P-101": "escalating",
    "P-102": "critical",
    "P-103": "warning",
    "P-104": "normal",
    "P-105": "normal",
}

ICONS = {"normal": "✅", "warning": "⚠️ ", "high": "🔶", "critical": "🚨"}


def run_pump(pump_id: str, scenario: str):
    print(f"\n{'─'*55}")
    print(f"  RiskPulse — {pump_id}  |  Scenario: {scenario.upper()}")
    print(f"{'─'*55}")

    # ── DETECT ──────────────────────────────────────────────────────────────
    print("\n  [1/4] DETECT — Reading sensor data...")
    df       = simulate_sensor_data(pump_id, n=30, scenario=scenario)
    features = extract_features(df)
    print(f"        Temperature : {features['temperature']}°C  (rate of change: {features['temp_roc']:+.2f}°C/hr)")
    print(f"        Pressure    : {features['pressure']} psi  (instability σ={features['press_std']:.2f})")
    print(f"        Vibration   : {features['vibration']} g   (z-score={features['vib_z']:.2f})")
    print(f"        Flow Rate   : {features['flow_rate']} gpm")
    print(f"        Load        : {features['load_pct']}%")

    # ── DECIDE ──────────────────────────────────────────────────────────────
    print("\n  [2/4] DECIDE — Evaluating risk (3 methods)...")
    risk = evaluate_risk(features)
    icon = ICONS.get(risk["level"], "⚪")
    print(f"        {icon} Risk level  : {risk['level'].upper()}  (score: {risk['score']}/100)")
    print(f"        Rule check  : {risk['rule_level'].upper()}")
    print(f"        Trend slope : {risk['trend']['slope']} °C/hr")
    if risk["trend"]["hours_to_breach"]:
        print(f"        ⏱  Hours to breach: {risk['trend']['hours_to_breach']} hrs")
    if risk["violations"]:
        print(f"        Violations  : {risk['violations'][0]}")
    if risk["anomaly"]["anomalies"]:
        print(f"        Anomaly     : {risk['anomaly']['anomalies'][0]}")

    # ── AI ANALYSIS ──────────────────────────────────────────────────────────
    print("\n  [3/4] AI — Generating explanation...")
    ai_result = analyze(pump_id, risk, features)
    mode = "Claude API" if ai_result.get("ai_powered") else "Rule-based fallback (no API key)"
    print(f"        Mode        : {mode}")
    print(f"        Likely cause: {ai_result['likely_cause']}")
    print(f"        Action      : {ai_result['action']}")

    # ── ACT ──────────────────────────────────────────────────────────────────
    print("\n  [4/4] ACT — Running automated workflow...")
    result = run_workflow(pump_id, risk, features, ai_result)
    for a in result["actions"]:
        print(f"        • {a}")

    # ── EXPLAIN ──────────────────────────────────────────────────────────────
    print(f"\n  SUMMARY: {ai_result['summary']}")
    print()


def main():
    parser = argparse.ArgumentParser(description="RiskPulse — pump monitoring pipeline")
    parser.add_argument("--pump",     default="P-101", choices=PUMP_IDS)
    parser.add_argument("--scenario", default="escalating",
                        choices=["normal", "warning", "escalating", "critical"])
    parser.add_argument("--all",      action="store_true", help="Run all 5 pumps")
    args = parser.parse_args()

    print(f"""
╔══════════════════════════════════════════════╗
║   RiskPulse — Pump Monitoring System         ║
║   Hack Island · Chevron Hackathon 2026       ║
║   Detect → Decide → Act → Explain            ║
╚══════════════════════════════════════════════╝
  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
""")

    if args.all:
        for pid, scen in SCENARIOS.items():
            run_pump(pid, scen)
        print("═" * 55)
        print("  FLEET SUMMARY")
        print("═" * 55)
        for pid, scen in SCENARIOS.items():
            df = simulate_sensor_data(pid, n=30, scenario=scen)
            f  = extract_features(df)
            r  = evaluate_risk(f)
            print(f"  {ICONS.get(r['level'],'⚪')} {pid} — {r['level'].upper():8s} | "
                  f"Score: {r['score']:3d}/100 | T: {f['temperature']:.0f}°C")
    else:
        run_pump(args.pump, args.scenario)

    print(f"\n  Output files: maintenance_log.csv  |  equipment_status.json\n")


if __name__ == "__main__":
    main()
