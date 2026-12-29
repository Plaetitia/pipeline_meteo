import json
import os
import time

import requests
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

API_KEY = os.getenv("METEO_API_KEY")
API_URL = os.getenv("METEO_API_URL")
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "meteo_topic")
STATION_ID = os.getenv("STATION_ID", "59343001")  # Lille
INTERVAL = int(os.getenv("INTERVAL_SECONDS", "3600"))  # 1 heure


def connect_kafka():
    """Attend que Kafka soit prêt, puis retourne le producer."""
    while True:
        try:
            return KafkaProducer(
                bootstrap_servers=KAFKA_BROKER,
                key_serializer=lambda k: k.encode("utf-8"),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
        except NoBrokersAvailable:
            print("Kafka pas prêt, nouvel essai dans 5 s...", flush=True)
            time.sleep(5)


def fetch_meteo():
    r = requests.get(
        API_URL,
        headers={"apikey": API_KEY},
        params={"id_station": STATION_ID, "format": "json"},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def main():
    if not API_KEY or not API_URL:
        raise SystemExit("METEO_API_KEY et METEO_API_URL doivent être définies")

    producer = connect_kafka()
    print(f"Connecté à {KAFKA_BROKER}, topic {KAFKA_TOPIC}", flush=True)

    while True:
        try:
            mesures = fetch_meteo()
            for m in mesures:
                producer.send(KAFKA_TOPIC, key=str(m["validity_time"]), value=m)
            producer.flush()
            print(f"{len(mesures)} mesure(s) envoyée(s) dans Kafka", flush=True)
        except Exception as e:
            print(f"Erreur : {e}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()