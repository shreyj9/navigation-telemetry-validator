import pandas as pd
import pytest
from app.gps_validator import haversine, validate_trajectory


def make_data(latitudes, longitudes, timestamps):
    return pd.DataFrame({
        "latitude": latitudes,
        "longitude": longitudes,
        "timestamp": timestamps
    })


def test_distance():
    assert haversine(0, 0, 0, 0) == 0
    assert haversine(0, 0, 0, 1) == pytest.approx(
        111.19, abs=0.1
    )


@pytest.mark.parametrize("lat,lon,ts,expected", [
    (39.9001, 116.4, "2026-01-01 12:00:10", ""),
    (100, 116.4, "2026-01-01 12:00:10", "Invalid observation"),
    (39.9, 200, "2026-01-01 12:00:10", "Invalid observation"),
    (39.9, 116.4, "bad", "Invalid observation"),
    (39.9, 116.4, "2026-01-01 12:00:00", "Duplicate timestamp"),
    (39.9, 116.4, "2026-01-01 11:59:59", "Out-of-order timestamp"),
    (40.9, 116.4, "2026-01-01 12:00:01", "Suspicious speed"),
    (39.9, 116.4, "2026-01-01 12:10:00", "Telemetry gap"),
])
def test_anomaly_detection(lat, lon, ts, expected):
    df = make_data(
        [39.9, lat],
        [116.4, lon],
        ["2026-01-01 12:00:00", ts]
    )
    result = validate_trajectory(df)
    assert result.iloc[1]["anomaly"] == expected


def test_trajectory_isolation():
    df = make_data(
        [39.9, 45.0],
        [116.4, 120.0],
        ["2026-01-01 12:00:00",
         "2026-01-01 12:00:01"]
    )
    df["trajectory_id"] = ["A", "B"]
    result = validate_trajectory(df)
    assert (result["anomaly"] == "").all()
