import json
import time
import hashlib
from pathlib import Path

import pandas as pd
from app.gps_validator import validate_trajectory

source = Path("data/liverpool_bus.csv")
df = pd.read_csv(source)

# Keep separate bus trips isolated.
df["trajectory_id"] = (
    df["vehicle_id"].astype(str)
    + "-"
    + df["trip_id"].astype(str)
)

started = time.perf_counter()

result = validate_trajectory(
    df,
    max_speed=100,
    max_gap=120
)

elapsed = time.perf_counter() - started
flagged = result[result["anomaly"] != ""]

counts = (
    flagged["anomaly"]
    .str.split("; ")
    .explode()
    .value_counts()
    .to_dict()
)

report = {
    "dataset": "Liverpool Route 14 Bus GPS",
    "source": "UK Bus Open Data Service",
    "license": "Open Government Licence",
    "dataset_sha256": hashlib.sha256(
        source.read_bytes()
    ).hexdigest(),
    "observations": len(result),
    "vehicles": int(df["vehicle_id"].nunique()),
    "trajectories": int(df["trajectory_id"].nunique()),
    "flagged_observations": len(flagged),
    "flagged_rate_percent": round(
        100 * len(flagged) / len(result), 4
    ),
    "max_speed_kmh": 100,
    "max_gap_seconds": 120,
    "anomaly_breakdown": counts,
    "processing_seconds": round(elapsed, 4),
    "observations_per_second": round(
        len(result) / elapsed, 2
    ),
    "limitations": (
        "Rule-based potential anomalies, not "
        "independently confirmed GPS failures. "
        "Thresholds are configurable bus-specific assumptions."
    )
}

Path("results/liverpool_evaluation.json").write_text(
    json.dumps(report, indent=2)
)

result.to_csv(
    "data/liverpool_validation_report.csv",
    index=False
)

print(json.dumps(report, indent=2))
