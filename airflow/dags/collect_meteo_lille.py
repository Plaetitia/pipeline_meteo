import json
import os
from datetime import datetime
import requests
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator

# Configuration des accès via les variables d'environnement
API_KEY = os.getenv("METEO_API_KEY")
API_URL = os.getenv("METEO_API_URL")

default_args = {
    "owner": "laetitia",
    "start_date": datetime(2024, 1, 1),
    "retries": 1,
}


def fetch_meteo_lille():
    # Appel API Météo-France
    params = {"id_station": "59343001", "format": "json"}
    headers = {"apikey": API_KEY, "accept": "application/json"}
    response = requests.get(API_URL, headers=headers, params=params)
    response.raise_for_status()
    data = response.json()

    if not data:
        raise ValueError("Pas de données reçues de l'API")

    output_dir = "/opt/airflow/src/data"
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "meteo_raw.json")

    with open(filepath, "w") as f:
        json.dump(data, f)

    print(f"Fichier sauvegardé pour Spark : {filepath}")


with DAG(
    "collect_meteo_lille",
    default_args=default_args,
    schedule_interval="@hourly",
    catchup=False,
) as dag:

    task_get_meteo = PythonOperator(
        task_id="fetch_meteo_lille",
        python_callable=fetch_meteo_lille,
    )

    task_declenche_spark = TriggerDagRunOperator(
        task_id="declenche_traitement_spark",
        trigger_dag_id="traitement_spark",
    )

    task_get_meteo >> task_declenche_spark