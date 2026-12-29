import json
import os
import time

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError, EndpointConnectionError
from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "meteo_topic")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_USER = os.getenv("MINIO_ROOT_USER")
MINIO_PASSWORD = os.getenv("MINIO_ROOT_PASSWORD")
BUCKET = os.getenv("MINIO_BUCKET", "meteo-donnees")


def connect_minio():
    """Se connecte à MinIO et crée le bucket s'il n'existe pas."""
    s3 = boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_USER,
        aws_secret_access_key=MINIO_PASSWORD,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        region_name="us-east-1",
    )
    while True:
        try:
            try:
                s3.head_bucket(Bucket=BUCKET)
            except ClientError:
                s3.create_bucket(Bucket=BUCKET)
                print(f"Bucket {BUCKET} créé", flush=True)
            return s3
        except EndpointConnectionError:
            print("MinIO pas prêt, nouvel essai dans 5 s...", flush=True)
            time.sleep(5)


def connect_kafka():
    while True:
        try:
            return KafkaConsumer(
                KAFKA_TOPIC,
                bootstrap_servers=KAFKA_BROKER,
                group_id="consumer-minio",
                auto_offset_reset="earliest",
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            )
        except NoBrokersAvailable:
            print("Kafka pas prêt, nouvel essai dans 5 s...", flush=True)
            time.sleep(5)


def main():
    if not MINIO_USER or not MINIO_PASSWORD:
        raise SystemExit("MINIO_ROOT_USER et MINIO_ROOT_PASSWORD doivent être définies")

    s3 = connect_minio()
    consumer = connect_kafka()
    print(f"En écoute sur {KAFKA_TOPIC}, écriture dans {BUCKET}", flush=True)

    for message in consumer:
        mesure = message.value
        horodatage = mesure["validity_time"].replace("-", "").replace(":", "")
        cle = f"raw/meteo_lille_{horodatage}.json"
        s3.put_object(
            Bucket=BUCKET,
            Key=cle,
            Body=json.dumps(mesure).encode("utf-8"),
            ContentType="application/json",
        )
        print(f"Écrit dans MinIO : {cle}", flush=True)


if __name__ == "__main__":
    main()