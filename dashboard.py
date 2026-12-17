import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium
from app.gps_validator import validate_trajectory

st.set_page_config(
    page_title="Navigation Telemetry Validator",
    page_icon="🛰️",
    layout="wide"
)

st.title("Navigation Telemetry Validator")
st.caption(
    "GPS data quality monitoring and trajectory anomaly detection"
)

uploaded = st.file_uploader(
    "Upload GPS telemetry CSV", type=["csv"]
)

max_speed = st.sidebar.slider(
    "Maximum expected speed (km/h)", 10, 350, 180
)

max_gap = st.sidebar.slider(
    "Maximum telemetry gap (seconds)", 10, 3600, 300
)

try:
    if uploaded is not None:
        df = pd.read_csv(uploaded, sep=None, engine="python")
        st.info("Analyzing uploaded telemetry")
    else:
        demo = st.sidebar.selectbox(
            "Demo dataset",
            ["Liverpool Bus GPS", "Microsoft GeoLife"]
        )

        if demo == "Liverpool Bus GPS":
            df = pd.read_csv(
                "https://raw.githubusercontent.com/movingpandas/movingpandas-examples/main/data/liverpool_bus/route14_outbound.csv"
            )
            st.info("UK Bus Open Data Service — Crown copyright, Open Government Licence")
        else:
            df = pd.read_csv(
                "https://raw.githubusercontent.com/movingpandas/movingpandas/main/tutorials/data/demodata_geolife.csv",
                sep=";"
            )
            st.info("Demo dataset: Microsoft GeoLife via MovingPandas")

    df = df.rename(columns={
        "X": "longitude",
        "Y": "latitude",
        "t": "timestamp",
        "lat": "latitude",
        "lon": "longitude",
        "datetime": "timestamp"
    })

    required = {"latitude", "longitude", "timestamp"}

    if not required.issubset(df.columns):
        st.error("CSV requires latitude, longitude and timestamp columns.")
        st.stop()

    if {"vehicle_id", "trip_id"}.issubset(df.columns):
        df["trajectory_id"] = (
            df["vehicle_id"].astype(str)
            + "-"
            + df["trip_id"].astype(str)
        )

    result = validate_trajectory(df, max_speed, max_gap)

    anomalies = result[result["anomaly"] != ""]
    total = len(result)
    rate = 100 * len(anomalies) / max(total, 1)

    a, b, c, d = st.columns(4)
    a.metric("GPS observations", f"{total:,}")
    b.metric("Flagged observations", f"{len(anomalies):,}")
    c.metric("Anomaly rate", f"{rate:.2f}%")
    d.metric("Unflagged observations", f"{100-rate:.2f}%")

    st.subheader("Trajectory visualization")

    valid = result[
        result["latitude"].between(-90, 90)
        & result["longitude"].between(-180, 180)
    ]

    if not valid.empty:
        m = folium.Map(
            location=[
                valid["latitude"].median(),
                valid["longitude"].median()
            ],
            zoom_start=12
        )

        for _, group in valid.groupby(
            "trajectory_id", dropna=False
        ):
            points = group[
                ["latitude", "longitude"]
            ].values.tolist()

            if len(points) > 1:
                folium.PolyLine(
                    points, color="blue", weight=3
                ).add_to(m)

        flagged = valid[valid["anomaly"] != ""]

        for _, row in flagged.head(500).iterrows():
            folium.CircleMarker(
                location=[row["latitude"], row["longitude"]],
                radius=5,
                color="red",
                fill=True,
                popup=row["anomaly"]
            ).add_to(m)

        st_folium(m, width=1200, height=500)

    st.subheader("Anomaly breakdown")

    if not anomalies.empty:
        counts = (
            anomalies["anomaly"]
            .str.split("; ")
            .explode()
            .value_counts()
        )
        st.bar_chart(counts)
    else:
        st.success("No anomalies detected at current thresholds.")

    st.subheader("Flagged telemetry")
    st.dataframe(anomalies)

    st.download_button(
        "Download validation report",
        result.to_csv(index=False),
        file_name="telemetry_validation_report.csv",
        mime="text/csv"
    )

except Exception as exc:
    st.error(f"Unable to analyze telemetry: {exc}")
