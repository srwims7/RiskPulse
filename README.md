RiskPulse — Autonomous Infrastructure Failure Prevention

Detect → Decide → Act → Explain — fully autonomous, zero human in the loop.

Built for Hack Island · Chevron Hackathon 2026

What It Does
RiskPulse monitors industrial pump systems in real time and autonomously detects, evaluates, and responds to potential failures — before they happen. It reads sensor telemetry, runs a 3-method hybrid risk analysis, files a maintenance work order, updates equipment records, and generates a plain-English technician report. No human required.

Quick Start
1. Install dependencies
bashpip install -r requirements.txt
2. (Optional) Add your Claude API key for AI-powered analysis
bash# Rename .env.example → .env
# Edit .env and replace the placeholder with your key
# Get a free key at: https://console.anthropic.com

Without a key, RiskPulse falls back to built-in rule-based logic — it still works fully.

3. Run the pipeline
bashpython main.py                        # Single pump (P-101, escalating scenario)
python main.py --pump P-102           # Different pump
python main.py --scenario critical    # Different scenario
python main.py --all                  # All 5 pumps with a fleet summary
Available scenarios: normal, warning, escalating, critical
Available pumps: P-101, P-102, P-103, P-104, P-105
4. Open the dashboard (no install needed)
Open RiskPulse.html in any browser. Done.
5. (Optional) Run the live API backend
bashpython api_server.py
# Starts at http://localhost:8000

The 4-Step Pipeline
StepWhat HappensDETECTReads 7 sensor fields: temperature, pressure, vibration, flow rate, load %, voltage, RPM. Computes derived features: rate-of-change, moving averages, pressure instability, vibration z-score.DECIDERuns 3 parallel methods — hard threshold rules, linear trend analysis, and z-score anomaly detection — and combines them into a 0–100 risk score and risk level.ACTIf risk is above normal: auto-creates a maintenance work order, updates equipment status, and generates an incident report. No human required.EXPLAINClaude API (or rule-based fallback) produces a plain-English operator summary, likely cause, recommended action, and full technician report.

Hybrid Risk Detection
RiskPulse uses three detection methods in parallel:
1. Rule-Based Thresholds
Hard limits per sensor trigger warning, high, or critical flags.
SensorWarningHighCriticalTemperature (°C)95105115Pressure (psi)120135150Vibration (g)0.550.750.95Flow Rate (gpm, low = bad)18126
2. Trend Analysis
Linear regression on the last 10 readings predicts time-to-breach and flags accelerating degradation.
3. Anomaly Detection
Z-score flagging on vibration and pressure instability catches irregular behavior even before thresholds are crossed.

Automated Actions by Risk Level
Risk LevelAction TakenLoad ReductionEscalateNormalMonitor only0%NoWarningSchedule inspection10%NoHighMaintenance alert20%YesCriticalEmergency shutdown100%Yes

Output Files
These are created automatically when the pipeline runs:
FileContentsmaintenance_log.csvWork orders — ticket ID, pump, risk score, readings, recommended actionequipment_status.jsonCurrent state of all monitored pumpsincident_reports.jsonAI-generated full technician reports

Project Structure
aegisai/
├── RiskPulse.html       ← Open in browser — full dashboard, no install needed
├── main.py              ← Orchestrates the full pipeline
├── sensor_engine.py     ← Generates and processes sensor telemetry
├── risk_engine.py       ← Hybrid risk detection (3 methods)
├── ai_engine.py         ← Claude API integration + rule-based fallback
├── action_engine.py     ← Auto-creates work orders, updates systems
├── api_server.py        ← FastAPI backend (optional, for live dashboard data)
├── requirements.txt     ← Python dependencies
├── .env.example         ← Rename to .env and add your API key
├── maintenance_log.csv  ← Auto-generated work orders
├── equipment_status.json ← Auto-generated equipment state
└── incident_reports.json ← Auto-generated technician reports

Dependencies
pandas>=2.0.0
numpy>=1.24.0
scikit-learn>=1.3.0
fastapi>=0.104.0
uvicorn>=0.24.0
python-dotenv>=1.0.0
Install all with:
bashpip install -r requirements.txt
Python 3.10+ recommended (uses union type hints).

Environment Variables
VariableDescriptionANTHROPIC_API_KEYYour Claude API key. Optional — system works without it.

How the AI Engine Works
When a Claude API key is present, ai_engine.py sends structured sensor data, risk scores, and pump failure history to the Claude API. The model returns a JSON object containing an operator summary, likely failure cause, recommended action, and a full technician report.
If no key is set (or the API call fails), the system falls back to rule-based logic that generates the same structured output using predefined patterns — so the pipeline always produces a complete result.

Demo Flow

Open RiskPulse.html in a browser
Select pump P-102 (Critical scenario)
View live sensor readings and the risk gauge
Click ▶ Run Full Pipeline
Check the Maintenance view — a work order was auto-filed
Open AI Analysis view — read the generated technician report
Switch to Fleet Overview — see all 5 pumps at a glance


License
Built for Hack Island · Chevron Hackathon 2026. See individual source files for attributions.
