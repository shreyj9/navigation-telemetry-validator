import math
import pandas as pd


def haversine(lat1, lon1, lat2, lon2):
    """Calculate geographic distance in kilometers."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2)
        * math.sin(dl / 2) ** 2
    )

    return 6371 * 2 * math.asin(math.sqrt(min(1, a)))


def validate_trajectory(df, max_speed=180, max_gap=300):
    """Identify suspicious GPS observations."""
    df = df.copy().reset_index(drop=True)

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )
    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )
    df["timestamp"] = pd.to_datetime(
        df["timestamp"], errors="coerce", utc=True
    )

    if "trajectory_id" not in df.columns:
        df["trajectory_id"] = "default"

    df["distance_km"] = 0.0
    df["speed_kmh"] = 0.0
    df["gap_seconds"] = 0.0
    df["anomaly"] = ""

    for _, group in df.groupby("trajectory_id", dropna=False):
        previous = None

        for i, row in group.iterrows():
            lat = row["latitude"]
            lon = row["longitude"]
            ts = row["timestamp"]
            flags = []

            if (
                not (-90 <= lat <= 90)
                or not (-180 <= lon <= 180)
                or pd.isna(ts)
            ):
                df.at[i, "anomaly"] = "Invalid observation"
                continue

            if previous is not None:
                old_lat, old_lon, old_ts = previous
                dt = (ts - old_ts).total_seconds()
                distance = haversine(
                    old_lat, old_lon, lat, lon
                )

                df.at[i, "distance_km"] = distance
                df.at[i, "gap_seconds"] = dt

                if dt == 0:
                    flags.append("Duplicate timestamp")
                elif dt < 0:
                    flags.append("Out-of-order timestamp")
                else:
                    speed = distance * 3600 / dt
                    df.at[i, "speed_kmh"] = speed

                    if speed > max_speed:
                        flags.append("Suspicious speed")

                    if dt > max_gap:
                        flags.append("Telemetry gap")

            df.at[i, "anomaly"] = "; ".join(flags)
            previous = (lat, lon, ts)

    return df
