"""
RiskPulse — risk_engine.py
--------------------------
Hybrid risk detection using three complementary methods:

  1. Rule-based checks   — hard threshold violations
  2. Trend analysis      — linear regression on recent temperature history
  3. Anomaly detection   — z-score flagging for unusual vibration / pressure

Each method votes independently. The final risk level is the highest
vote across all three. This is intentionally over-redundant for a prototype
— in production you would tune the weights per sensor and site.
"""

import numpy as np
from sklearn.linear_model import LinearRegression

RISK_LEVELS = ["normal", "warning", "high", "critical"]

# Safe operating limits — same values referenced in sensor_engine.py
THRESHOLDS = {
    "temperature": {"warning": 90,  "high": 105, "critical": 118},
    "pressure":    {"warning": 115, "high": 135, "critical": 152},
    "vibration":   {"warning": 0.50, "high": 0.75, "critical": 0.95},
    "flow_rate":   {"warning": 18,   "high": 12,   "critical": 6},   # low is bad
}


# ── Method 1: Rule-based threshold checks ───────────────────────────────────
def rule_check(features: dict) -> tuple[str, list[str]]:
    """
    Compare each sensor reading against its safe operating limit.
    Returns the highest violated level and a list of human-readable violations.
    """
    level_idx  = 0
    violations = []

    for sensor, invert in [("temperature", False), ("pressure", False),
                            ("vibration", False), ("flow_rate", True)]:
        val = features[sensor]
        t   = THRESHOLDS[sensor]

        if not invert:
            if val >= t["critical"]:   level_idx = max(level_idx, 3); violations.append(f"{sensor} {val} ≥ critical limit {t['critical']}")
            elif val >= t["high"]:     level_idx = max(level_idx, 2); violations.append(f"{sensor} {val} ≥ high limit {t['high']}")
            elif val >= t["warning"]:  level_idx = max(level_idx, 1); violations.append(f"{sensor} {val} ≥ warning limit {t['warning']}")
        else:
            if val <= t["critical"]:   level_idx = max(level_idx, 3); violations.append(f"{sensor} {val} ≤ critical floor {t['critical']}")
            elif val <= t["high"]:     level_idx = max(level_idx, 2); violations.append(f"{sensor} {val} ≤ high floor {t['high']}")
            elif val <= t["warning"]:  level_idx = max(level_idx, 1); violations.append(f"{sensor} {val} ≤ warning floor {t['warning']}")

    return RISK_LEVELS[level_idx], violations


# ── Method 2: Trend analysis ─────────────────────────────────────────────────
def trend_check(features: dict) -> dict:
    """
    Fit a linear regression to the last 10 temperature readings.
    If slope is positive and current temp is below the HIGH threshold,
    estimate how many hours until breach.
    """
    temps = features.get("temp_history", [])
    if len(temps) < 3:
        return {"trend_level": "normal", "slope": 0, "hours_to_breach": None}

    X = np.arange(len(temps)).reshape(-1, 1)
    y = np.array(temps)
    model = LinearRegression().fit(X, y)
    slope = float(model.coef_[0])

    hours_to_breach = None
    breach_temp = THRESHOLDS["temperature"]["high"]
    current     = temps[-1]
    if slope > 0.05 and current < breach_temp:
        hours_to_breach = round((breach_temp - current) / slope, 1)

    if slope > 1.8:   trend_level = "critical"
    elif slope > 0.9: trend_level = "high"
    elif slope > 0.3: trend_level = "warning"
    else:             trend_level = "normal"

    return {
        "trend_level":      trend_level,
        "slope":            round(slope, 3),
        "hours_to_breach":  hours_to_breach,
    }


# ── Method 3: Anomaly detection ──────────────────────────────────────────────
def anomaly_check(features: dict) -> dict:
    """
    Flag statistically unusual behaviour using z-scores and pressure instability.
    A z-score > 2 means the current vibration reading is 2 standard deviations
    above the pump's own historical average — that's unusual regardless of
    whether it has crossed a hard threshold yet.
    """
    vib_z    = abs(features.get("vib_z", 0))
    press_std = features.get("press_std", 0)
    anomalies = []
    level_idx = 0

    if vib_z > 3.0:   level_idx = max(level_idx, 3); anomalies.append(f"Extreme vibration anomaly (z={vib_z:.1f})")
    elif vib_z > 2.0: level_idx = max(level_idx, 2); anomalies.append(f"Vibration anomaly detected (z={vib_z:.1f})")
    elif vib_z > 1.5: level_idx = max(level_idx, 1); anomalies.append(f"Elevated vibration (z={vib_z:.1f})")

    if press_std > 14:   level_idx = max(level_idx, 2); anomalies.append(f"High pressure instability (σ={press_std:.1f} psi)")
    elif press_std > 8:  level_idx = max(level_idx, 1); anomalies.append(f"Pressure instability (σ={press_std:.1f} psi)")

    return {"anomaly_level": RISK_LEVELS[level_idx], "anomalies": anomalies}


# ── Combined score ────────────────────────────────────────────────────────────
def evaluate_risk(features: dict) -> dict:
    """
    Run all three methods and combine into a final risk level + 0-100 score.
    The score is used by the dashboard gauge.
    """
    rule_level, violations = rule_check(features)
    trend_result           = trend_check(features)
    anomaly_result         = anomaly_check(features)

    votes = [
        RISK_LEVELS.index(rule_level),
        RISK_LEVELS.index(trend_result["trend_level"]),
        RISK_LEVELS.index(anomaly_result["anomaly_level"]),
    ]
    final_level = RISK_LEVELS[max(votes)]
    score       = min(100, int((max(votes) / 3) * 100) + len(violations) * 4)

    return {
        "level":              final_level,
        "score":              score,
        "rule_level":         rule_level,
        "violations":         violations,
        "trend":              trend_result,
        "anomaly":            anomaly_result,
    }


if __name__ == "__main__":
    from sensor_engine import simulate_sensor_data, extract_features
    df       = simulate_sensor_data("P-101", n=30, scenario="escalating")
    features = extract_features(df)
    result   = evaluate_risk(features)

    print("=== Risk Assessment ===")
    print(f"  Final level  : {result['level'].upper()}")
    print(f"  Score        : {result['score']}/100")
    print(f"  Violations   : {result['violations']}")
    print(f"  Trend slope  : {result['trend']['slope']} °C/hr")
    print(f"  Hours to breach: {result['trend']['hours_to_breach']}")
    print(f"  Anomalies    : {result['anomaly']['anomalies']}")
