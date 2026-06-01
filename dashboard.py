import streamlit as st
from pymongo import MongoClient
import pandas as pd
import numpy as np
from streamlit_autorefresh import st_autorefresh
import requests

# ---- CONFIG PAGE ----
st.set_page_config(
    page_title="Dashboard Irrigation IoT",
    page_icon="🌱",
    layout="wide"
)

# ---- MONGODB ----
MONGO_URI = "mongodb+srv://hajarsamouh123_db_user:tk4V3tg7kNjZqUkH@cluster0.xocelf0.mongodb.net/?appName=Cluster0"

@st.cache_resource
def get_collection():
    mongo_client = MongoClient(MONGO_URI)
    return mongo_client["iot_irrigation"]["soil_data"]

collection = get_collection()

# ---- METEO ----
def get_meteo():
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=33.5731&longitude=-7.5898"
        "&current=temperature_2m,relative_humidity_2m,"
        "precipitation,wind_speed_10m,weather_code"
        "&timezone=Africa%2FCasablanca"
    )
    try:
        response = requests.get(url, timeout=5)
        data = response.json()
        current = data["current"]
        code = current["weather_code"]
        if code == 0:
            description = "☀️ Ciel dégagé"
        elif code in [1, 2, 3]:
            description = "⛅ Partiellement nuageux"
        elif code in [45, 48]:
            description = "🌫️ Brouillard"
        elif code in [51, 53, 55, 61, 63, 65]:
            description = "🌧️ Pluie"
        elif code in [71, 73, 75]:
            description = "❄️ Neige"
        elif code in [80, 81, 82]:
            description = "🌦️ Averses"
        elif code in [95, 96, 99]:
            description = "⛈️ Orage"
        else:
            description = "🌤️ Variable"
        return {
            "temperature":  current["temperature_2m"],
            "humidity_air": current["relative_humidity_2m"],
            "precipitation": current["precipitation"],
            "wind_speed":   current["wind_speed_10m"],
            "description":  description
        }
    except:
        return None

# ---- LOAD DATA ----
def load_data():
    pipeline = [
        {
            "$addFields": {
                "ts": {
                    "$dateFromString": {
                        "dateString": "$timestamp",
                        "format": "%Y-%m-%d %H:%M:%S"
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "$dateToString": {
                        "format": "%Y-%m-%d %H:%M",
                        "date": "$ts"
                    }
                },
                "humidity":     {"$avg": "$humidity"},
                "min_humidity": {"$min": "$humidity"},
                "max_humidity": {"$max": "$humidity"},
                "count":        {"$sum": 1}
            }
        },
        {
            "$project": {
                "_id": 0,
                "timestamp":    "$_id",
                "humidity":     {"$round": ["$humidity", 1]},
                "min_humidity": 1,
                "max_humidity": 1,
                "count":        1
            }
        },
        {"$sort":  {"timestamp": 1}},
        {"$limit": 200}
    ]
    docs = list(collection.aggregate(pipeline))
    if not docs:
        return pd.DataFrame()
    df = pd.DataFrame(docs)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df

# ================================================================
# ---- AUTO REFRESH ----
st_autorefresh(interval=60000, key="autorefresh")

# ---- TITRE ----
st.title("🌱 Dashboard Supervision Irrigation IoT")
st.markdown("---")

# ---- CHARGER LES DONNÉES D'ABORD ----
df = load_data()
meteo = get_meteo()

col_ref, col_count = st.columns([1, 4])
with col_ref:
    st.success("🔄 Auto refresh : 1 min")
with col_count:
    st.info(f"📦 {len(df)} minutes agrégées depuis MongoDB")

if df.empty:
    st.error("❌ Aucune donnée trouvée dans MongoDB.")
    st.stop()

latest = df.iloc[-1]

# ================================================================
# ---- SECTION 1 : MÉTÉO ----
st.subheader("🌤️ Météo actuelle — Casablanca")

if meteo is None:
    st.warning("⚠️ Impossible de récupérer la météo")
else:
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("🌡️ Température",   f"{meteo['temperature']}°C")
    m2.metric("💧 Humidité air",   f"{meteo['humidity_air']}%")
    m3.metric("🌧️ Précipitations", f"{meteo['precipitation']} mm")
    m4.metric("💨 Vent",           f"{meteo['wind_speed']} km/h")
    m5.metric("☁️ Ciel",           meteo['description'])

    st.info(
        f"🌱 Humidité sol : **{latest['humidity']}%** — "
        f"Humidité air : **{meteo['humidity_air']}%** — "
        f"Précipitations : **{meteo['precipitation']} mm**"
    )

st.markdown("---")

# ================================================================
# ---- SECTION 2 : INDICATEURS SOL EN TEMPS RÉEL ----
st.subheader("📊 Indicateurs sol en temps réel")

col1, col2, col3, col4 = st.columns(4)

delta_value = None
if len(df) > 1:
    delta_value = f"{round(float(latest['humidity']) - float(df.iloc[-2]['humidity']), 1)}%"

with col1:
    st.metric(
        label="💧 Humidité Actuelle (moy/min)",
        value=f"{latest['humidity']}%",
        delta=delta_value
    )
with col2:
    st.metric(
        label="🕒 Dernière Minute",
        value=latest["timestamp"].strftime("%H:%M"),
        help=latest["timestamp"].strftime("%Y-%m-%d %H:%M")
    )
with col3:
    avg = df["humidity"].mean()
    st.metric(label="📈 Moyenne globale", value=f"{avg:.1f}%")
with col4:
    total_mesures = int(df["count"].sum()) if "count" in df.columns else len(df)
    st.metric(label="📦 Total mesures brutes", value=total_mesures)

# ---- ALERTE ----
if latest["humidity"] < 30:
    st.error(f"⚠️ ALERTE CRITIQUE — Humidité : {latest['humidity']}% (seuil : 30%)")
else:
    st.success(f"✅ Statut Normal — Humidité : {latest['humidity']}% — Irrigation non requise")

st.markdown("---")

# ================================================================
# ---- SECTION 3 : GRAPHIQUES ----
st.subheader("📈 Historique des mesures (moyenne par minute)")
chart_df = df.set_index("timestamp")[["humidity"]].tail(100)
st.line_chart(chart_df)

if "min_humidity" in df.columns and "max_humidity" in df.columns:
    st.subheader("📊 Min / Max par minute")
    minmax_df = df.set_index("timestamp")[["min_humidity", "max_humidity"]].tail(100)
    st.line_chart(minmax_df)

st.markdown("---")

# ================================================================
# ---- SECTION 4 : VALEURS ABERRANTES ----
st.subheader("🔍 Détection des Valeurs Aberrantes (méthode IQR)")

humidities = df["humidity"].values
q1    = float(np.percentile(humidities, 25))
q3    = float(np.percentile(humidities, 75))
iqr   = q3 - q1
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Q1",             f"{q1:.1f}%")
c2.metric("Q3",             f"{q3:.1f}%")
c3.metric("IQR",            f"{iqr:.1f}%")
c4.metric("📉 Borne basse", f"{lower:.1f}%")
c5.metric("📈 Borne haute", f"{upper:.1f}%")

df["statut"] = df["humidity"].apply(
    lambda h: "🔴 Aberrante" if h < lower or h > upper else "🟢 Normale"
)

outliers_df = df[df["statut"] == "🔴 Aberrante"]

st.markdown(f"**Total aberrantes : `{len(outliers_df)}` sur `{len(df)}` minutes**")

if outliers_df.empty:
    st.success("✅ Aucune valeur aberrante détectée")
else:
    st.warning(f"⚠️ {len(outliers_df)} valeur(s) aberrante(s) détectée(s)")
    st.dataframe(
        outliers_df[["timestamp", "humidity", "min_humidity", "max_humidity", "count", "statut"]]
        .reset_index(drop=True),
        use_container_width=True
    )

st.markdown("---")

# ================================================================
# ---- SECTION 5 : TABLEAU COMPLET ----
st.subheader("📋 Toutes les mesures agrégées par minute")
st.dataframe(
    df[["timestamp", "humidity", "min_humidity", "max_humidity", "count", "statut"]]
    .sort_values("timestamp", ascending=False)
    .reset_index(drop=True),
    use_container_width=True
)