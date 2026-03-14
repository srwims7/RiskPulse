"""
RiskPulse — sensor_engine.py
----------------------------
Simulates incoming pump sensor readings and extracts
behavioral features from raw data.

In a real deployment this would read from a live SCADA or OPC-UA feed.
For this prototype we generate realistic sensor histories based on
four operational scenarios.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ── Pump IDs on Hack Island ──────────────────────────────────────────────────
PUMP_IDS = ["P-101", "P-102", "P-103", "P-104", "P-105"]

# ── Safe operating limits (what a real Chevron engineer would set) ───────────
SAFE_LIMITS = {
    "temperature": 105,   # °C — above this is HIGH risk
    "pressure":    135,   # psi
    "vibration":   0.75,  # g
    "flow_rate":   12,    # gpm — BELOW this is dangerous (low = bad)
}


def simulate_sensor_data(pump_id: str = "P-101", n: int = 30,
                         scenario: str = "escalating") -> pd.DataFrame:
    """
    Generate n hourly readings for a pump.

    Scenarios represent different stages of pump health:
      normal     — healthy baseline, all values within limits
      warning    — slow upward drift, approaching thresholds
      escalating — clear rising trend, some thresholds exceeded
      critical   — multiple thresholds breached, failure imminent
    """
    base_time = datetime.now() - timedelta(hours=n)
    timestamps = [base_time + timedelta(hours=i) for i in range(n)]
    rng = np.random.default_rng(seed=hash(pump_id) % 9999)
    pct = np.linspace(0, 1, n)  # 0 → 1 progress through scenario

    if scenario == "normal":
        temp     = 76 + pct * 3  + rng.normal(0, 1.5, n)
        pressure = 92 + pct * 2  + rng.normal(0, 2.5, n)
        vibration= 0.16 + pct * 0.02 + rng.normal(0, 0.01, n)
        flow     = 43 - pct * 1  + rng.normal(0, 1.0, n)
        load     = 52 + pct * 2  + rng.normal(0, 2.0, n)

    elif scenario == "warning":
        temp     = 86 + pct * 10 + rng.normal(0, 1.8, n)
        pressure = 104 + pct * 12 + rng.normal(0, 3.0, n)
        vibration= 0.34 + pct * 0.20 + rng.normal(0, 0.015, n)
        flow     = 38 - pct * 6  + rng.normal(0, 1.2, n)
        load     = 63 + pct * 8  + rng.normal(0, 2.5, n)

    elif scenario == "escalating":
        temp     = 84 + pct * 30 + rng.normal(0, 2.0, n)
        pressure = 98 + pct * 32 + rng.normal(0, 3.5, n)
        vibration= 0.24 + pct * 0.56 + rng.normal(0, 0.02, n)
        flow     = 40 - pct * 22 + rng.normal(0, 1.5, n)
        load     = 58 + pct * 24 + rng.normal(0, 3.0, n)

    else:  # critical
        temp     = 106 + pct * 18 + rng.normal(0, 2.5, n)
        pressure = 128 + pct * 22 + rng.normal(0, 4.5, n)
        vibration= 0.68 + pct * 0.32 + rng.normal(0, 0.03, n)
        flow     = 22 - pct * 14 + rng.normal(0, 2.0, n)
        load     = 78 + pct * 14 + rng.normal(0, 4.0, n)

    return pd.DataFrame({
        "timestamp":   timestamps,
        "pump_id":     pump_id,
        "temperature": np.round(temp, 1),
        "pressure":    np.round(pressure, 1),
        "vibration":   np.round(np.abs(vibration), 3),
        "flow_rate":   np.round(np.clip(flow, 0, None), 1),
        "load_pct":    np.round(np.clip(load, 0, 100), 1),
    })


def extract_features(df: pd.DataFrame) -> dict:
    """
    Pull the latest reading and compute derived behavioral features
    from the last 10 readings. These features feed the risk engine.
    """
    latest = df.iloc[-1]
    window = df.tail(10)

    # Rate of change — how fast is temperature rising per hour?
    temp_roc = (window["temperature"].iloc[-1] - window["temperature"].iloc[0]) / len(window)

    # Pressure stability — high std dev means something is fluctuating
    press_std = window["pressure"].std()

    # Vibration z-score — how abnormal is current vibration vs the full history?
    vib_mean = df["vibration"].mean()
    vib_std  = df["vibration"].std()
    vib_z    = (latest["vibration"] - vib_mean) / (vib_std + 1e-6)

    return {
        "pump_id":          latest["pump_id"],
        "timestamp":        latest["timestamp"].isoformat(),
        # Current readings
        "temperature":      float(round(latest["temperature"], 1)),
        "pressure":         float(round(latest["pressure"], 1)),
        "vibration":        float(round(latest["vibration"], 3)),
        "flow_rate":        float(round(latest["flow_rate"], 1)),
        "load_pct":         float(round(latest["load_pct"], 1)),
        # Derived features
        "temp_roc":         round(float(temp_roc), 3),     # °C per hour
        "press_std":        round(float(press_std), 2),    # psi standard deviation
        "vib_z":            round(float(vib_z), 2),        # z-score
        # History for trend prediction (last 10 readings)
        "temp_history":     df["temperature"].tail(10).round(1).tolist(),
    }


if __name__ == "__main__":
    df = simulate_sensor_data("P-101", n=30, scenario="escalating")
    f  = extract_features(df)
    print("=== Latest Sensor Reading ===")
    for k, v in f.items():
        if not isinstance(v, list):
            print(f"  {k:<22}: {v}")
