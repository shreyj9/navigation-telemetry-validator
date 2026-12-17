import json
import random
import hashlib
from pathlib import Path

import pandas as pd
from app.gps_validator import validate_trajectory

SEED = 42
SAMPLES_PER_TYPE = 100
rng = random.Random(SEED)

source = Path("data/geolife.csv")

df = pd.read_csv(source, sep=";").rename(columns={
    "X": "longitude",
    "Y": "latitude",
    "t": "timestamp"
})

df["timestamp"] = pd.to_datetime(
    df["timestamp"], utc=True, errors="coerce"
)

# Identify locally unflagged observations for controlled tests.
baseline = validate_trajectory(df)

pairs = []

for _, group in baseline.groupby("trajectory_id"):
    group = group.reset_index(drop=True)

    for i in range(1, len(group)):
        previous = group.iloc[i - 1]
        current = group.iloc[i]

        if (
            previous["anomaly"] == ""
            and current["anomaly"] == ""
            and current["gap_seconds"] > 0
        ):
            pairs.append((previous, current))

faults = {
    "invalid_latitude": "Invalid observation",
    "invalid_longitude": "Invalid observation",
    "invalid_timestamp": "Invalid observation",
    "duplicate_timestamp": "Duplicate timestamp",
    "out_of_order": "Out-of-order timestamp",
    "gps_jump": "Suspicious speed",
    "telemetry_gap": "Telemetry gap"
}

sample_size = min(SAMPLES_PER_TYPE, len(pairs))
assert sample_size > 0, "No usable observation pairs"

selected = rng.sample(pairs, sample_size)

records = []
labels = []
case_id = 0

for previous, current in selected:
    for fault in ["clean"] + list(faults):
        case_id += 1

        a = {
            "latitude": previous["latitude"],
            "longitude": previous["longitude"],
            "timestamp": previous["timestamp"].isoformat(),
            "trajectory_id": case_id
        }

        b = {
            "latitude": current["latitude"],
            "longitude": current["longitude"],
            "timestamp": current["timestamp"].isoformat(),
            "trajectory_id": case_id
        }

        if fault == "invalid_latitude":
            b["latitude"] = 95

        elif fault == "invalid_longitude":
            b["longitude"] = 190

        elif fault == "invalid_timestamp":
            b["timestamp"] = "invalid"

        elif fault == "duplicate_timestamp":
            b["timestamp"] = a["timestamp"]

        elif fault == "out_of_order":
            b["timestamp"] = (
                previous["timestamp"]
                - pd.Timedelta(seconds=10)
            ).isoformat()

        elif fault == "gps_jump":
            b["latitude"] = (
                previous["latitude"] + 1
                if previous["latitude"] < 89
                else previous["latitude"] - 1
            )
            b["timestamp"] = (
                previous["timestamp"]
                + pd.Timedelta(seconds=1)
            ).isoformat()

        elif fault == "telemetry_gap":
            b["timestamp"] = (
                previous["timestamp"]
                + pd.Timedelta(seconds=600)
            ).isoformat()

        records.extend([a, b])

        labels.append({
            "trajectory_id": case_id,
            "fault": fault,
            "expected": faults.get(fault, "")
        })

# Evaluate all controlled test trajectories.
result = validate_trajectory(pd.DataFrame(records))

# Only the second observation contains the injected fault.
predictions = (
    result.groupby("trajectory_id")
    .tail(1)
    .set_index("trajectory_id")["anomaly"]
    .to_dict()
)

tp = fp = tn = fn = 0
details = {}

for label in labels:
    fault = label["fault"]
    expected = label["expected"]
    predicted = predictions[label["trajectory_id"]]

    actual_positive = bool(expected)
    predicted_positive = bool(predicted)

    if actual_positive and predicted_positive:
        tp += 1
    elif actual_positive:
        fn += 1
    elif predicted_positive:
        fp += 1
    else:
        tn += 1

    entry = details.setdefault(fault, {
        "cases": 0,
        "correct_classification": 0
    })

    entry["cases"] += 1

    correct = (
        expected in predicted.split("; ")
        if expected
        else predicted == ""
    )

    entry["correct_classification"] += int(correct)


def divide(a, b):
    return a / b if b else 0.0


precision = divide(tp, tp + fp)
recall = divide(tp, tp + fn)
f1 = divide(2 * precision * recall, precision + recall)

for entry in details.values():
    entry["classification_rate"] = round(
        divide(entry["correct_classification"], entry["cases"]), 4
    )

report = {
    "dataset": "GeoLife-derived controlled fault injection",
    "dataset_sha256": hashlib.sha256(
        source.read_bytes()
    ).hexdigest(),
    "seed": SEED,
    "source_observations": len(df),
    "evaluation_cases": len(labels),
    "injected_faults": tp + fn,
    "negative_controls": tn + fp,
    "true_positives": tp,
    "false_positives": fp,
    "true_negatives": tn,
    "false_negatives": fn,
    "precision": round(precision, 4),
    "recall": round(recall, 4),
    "f1_score": round(f1, 4),
    "false_positive_rate": round(divide(fp, fp + tn), 4),
    "accuracy": round(divide(tp + tn, len(labels)), 4),
    "per_fault_results": details,
    "limitations": (
        "Controlled injected faults on real GPS observations. "
        "Negative controls are selected using baseline rules, "
        "not independent ground-truth annotations. "
        "Results do not establish natural anomaly detection accuracy."
    )
}

Path("results").mkdir(exist_ok=True)

Path("results/gps_accuracy_evaluation.json").write_text(
    json.dumps(report, indent=2)
)

print(json.dumps(report, indent=2))
