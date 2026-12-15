import json
import time
from pathlib import Path
import pandas as pd
from app.gps_validator import validate_trajectory

df = pd.read_csv("data/geolife.csv", sep=";")

df = df.rename(columns={
    "X": "longitude",
    "Y": "latitude",
    "t": "timestamp"
})

started = time.perf_counter()
result = validate_trajectory(df)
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
    "dataset": "Microsoft GeoLife sample via MovingPandas",
    "observations": len(result),
    "trajectories": int(df["trajectory_id"].nunique()),
    "flagged_observations": len(flagged),
    "flagged_rate_percent": round(
        100 * len(flagged) / len(result), 4
    ),
    "max_speed_kmh": 180,
    "max_gap_seconds": 300,
    "anomaly_breakdown": counts,
    "processing_seconds": round(elapsed, 4),
    "observations_per_second": round(len(result) / elapsed, 2)
}

Path("results").mkdir(exist_ok=True)

Path("results/geolife_evaluation.json").write_text(
    json.dumps(report, indent=2)
)

print(json.dumps(report, indent=2))
