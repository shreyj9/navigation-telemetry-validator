import json
import random
import math
from pathlib import Path

import pandas as pd
from app.gps_validator import validate_trajectory

rng = random.Random(2026)

df = pd.read_csv("data/geolife.csv", sep=";").rename(
    columns={
        "X": "longitude",
        "Y": "latitude",
        "t": "timestamp"
    }
)

df["timestamp"] = pd.to_datetime(
    df["timestamp"], utc=True, errors="coerce"
)

baseline = validate_trajectory(df)

pairs = []

for _, group in baseline.groupby("trajectory_id"):
    group = group.reset_index(drop=True)

    for i in range(1, len(group)):
        a = group.iloc[i - 1]
        b = group.iloc[i]

        if (
            a["anomaly"] == ""
            and b["anomaly"] == ""
            and 0 < b["gap_seconds"] <= 30
        ):
            pairs.append((a, b))

selected = rng.sample(pairs, min(200, len(pairs)))

assert selected, "No eligible GPS pairs"

reports = []

for meters in [0, 5, 10, 25, 50, 100, 250, 500, 1000]:
    records = []

    for case_id, (a, b) in enumerate(selected):
        angle = rng.uniform(0, 2 * math.pi)

        lat_offset = meters * math.cos(angle) / 111320

        lon_offset = (
            meters * math.sin(angle)
            / (111320 * math.cos(math.radians(b["latitude"])))
        )

        records.extend([
            {
                "trajectory_id": case_id,
                "latitude": a["latitude"],
                "longitude": a["longitude"],
                "timestamp": a["timestamp"]
            },
            {
                "trajectory_id": case_id,
                "latitude": b["latitude"] + lat_offset,
                "longitude": b["longitude"] + lon_offset,
                "timestamp": b["timestamp"]
            }
        ])

    result = validate_trajectory(pd.DataFrame(records))

    evaluated = result.groupby("trajectory_id").tail(1)
    flagged = int((evaluated["anomaly"] != "").sum())

    reports.append({
        "injected_deviation_meters": meters,
        "cases": len(selected),
        "flagged": flagged,
        "flag_rate_percent": round(
            100 * flagged / len(selected), 2
        )
    })

report = {
    "dataset": "GeoLife GPS trajectories",
    "seed": 2026,
    "max_speed_kmh": 180,
    "max_gap_seconds": 300,
    "evaluation": reports,
    "limitations": (
        "Controlled position perturbations on real GPS data. "
        "Small deviations may represent normal GPS noise. "
        "Flag rates measure sensitivity, not detection accuracy."
    )
}

Path("results").mkdir(exist_ok=True)

Path("results/gps_robustness.json").write_text(
    json.dumps(report, indent=2)
)

print(json.dumps(report, indent=2))
