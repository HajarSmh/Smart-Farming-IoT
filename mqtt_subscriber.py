import paho.mqtt.client as mqtt
from pymongo import MongoClient
import re

# MongoDB Atlas
client = MongoClient("mongodb+srv://hajarsamouh123_db_user:tk4V3tg7kNjZqUkH@cluster0.xocelf0.mongodb.net/?appName=Cluster0")
db = client["iot_irrigation"]
collection = db["soil_data"]

# Paramètres MQTT
MQTT_SERVER = "1ce520eab52a4627914aef266aff8647.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_USER = "emsi1234"
MQTT_PASS = "Emsi1234"
MQTT_TOPIC = "irrigation/soil"

def on_connect(client, userdata, flags, rc, properties=None):  # ✅ 5 args
    print(f"✅ Connecté avec code : {rc}")
    client.subscribe(MQTT_TOPIC)
    print(f"📡 Abonné au topic : {MQTT_TOPIC}")

def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8")
    print(f"📩 Message reçu : {payload}")
    
    match = re.search(r"Humidite du sol:\s*(\d+)%.*Date:\s*([\d\-: ]+)", payload)
    if match:
        humidity = int(match.group(1))
        timestamp = match.group(2).strip()
        doc = {"humidity": humidity, "timestamp": timestamp}
        collection.insert_one(doc)
        print(f"✅ Inséré dans MongoDB : {doc}")
    else:
        print("⚠️ Format non reconnu")

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
mqtt_client.tls_set()
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

print("🔄 Connexion au broker MQTT...")
mqtt_client.connect(MQTT_SERVER, MQTT_PORT, 60)
mqtt_client.loop_forever()