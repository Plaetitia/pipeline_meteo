# 🌤️ Pipeline Météo - Lille

Pipeline de données de bout en bout : collecte en continu, Data Lake, traitement et visualisation de données météorologiques.

---

## Sujet & Architecture

Le pipeline collecte chaque heure les observations de la station de Lille (API Météo-France). Un producer les publie dans Kafka, un consumer les archive dans MinIO (Data Lake), puis PySpark les nettoie et les insère sans doublons dans PostgreSQL. Grafana affiche le résultat, et Apache Airflow orchestre le traitement.

```text
API Météo-France → Producer → Kafka (meteo_topic) → Consumer → MinIO (Data Lake)
                                                                    │
                                                  Airflow (@hourly) → PySpark → PostgreSQL → Grafana
```

## Technologies

- **Apache Kafka** : transport des mesures (topic `meteo_topic`)
- **MinIO** (fork Silo, compatible S3) : Data Lake, bucket `meteo-donnees`, dossier `raw/`
- **Apache Airflow** : orchestration du traitement horaire
- **Apache Spark (PySpark)** : lecture MinIO (S3A), nettoyage, insertion sans doublons
- **PostgreSQL** : stockage relationnel
- **Grafana** : dashboard « Météo Lille »
- **Docker & Docker Compose** : conteneurisation (9 services)
- **Git / GitHub** : versionnage

> Les images officielles de MinIO ont été retirées des registres publics. Le projet utilise le fork communautaire `pgsty/minio` (Silo), compatible S3.

## 📁 Structure du projet

```text
pipeline_meteo/
├── airflow/dags/
│   ├── traitement_spark.py      # DAG horaire : lance le job Spark
│   └── collect_meteo_lille.py   # ancienne collecte via Airflow (mise en pause, plan B)
├── src/
│   ├── producer/                # API Météo-France → Kafka
│   ├── consumer/                # Kafka → MinIO
│   └── spark/spark_job.py       # MinIO → nettoyage → PostgreSQL
├── sql/init.sql
├── Dockerfile                   # image Airflow avec Java et PySpark
├── docker-compose.yml
└── README.md
```

## Lancement

### 1. Prérequis
Docker Desktop lancé, Git, et une clé API Météo-France (portail-api.meteofrance.fr → *Mes API* → *Données d'observation* → *Générer Token*).

### 2. Récupération

```bash
git clone https://github.com/Plaetitia/pipeline_meteo.git
cd pipeline_meteo
```

### 3. Configuration
Crée un fichier `.env` à la racine (jamais versionné) avec ces variables :

```text
AIRFLOW_IMAGE_NAME, AIRFLOW__CORE__EXECUTOR, AIRFLOW__CORE__LOAD_EXAMPLES,
AIRFLOW__DATABASE__SQL_ALCHEMY_CONN, AIRFLOW__WEBSERVER__SECRET_KEY,
METEO_API_KEY, METEO_API_URL,
POSTGRES_HOST, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB,
MINIO_ROOT_USER, MINIO_ROOT_PASSWORD, MINIO_ENDPOINT
```

`MINIO_ENDPOINT` vaut `http://minio:9000`. L'identifiant MinIO doit faire au moins 3 caractères et le mot de passe au moins 8.

### 4. Démarrage

```bash
docker compose up -d
docker compose ps
```

À la première installation, crée le topic Kafka :

```bash
docker exec kafka kafka-topics --bootstrap-server kafka:9092 --create --if-not-exists --topic meteo_topic --partitions 1 --replication-factor 1
```

### 5. Interfaces

| Service | URL | Identifiants |
|---|---|---|
| Airflow | http://localhost:8080 | admin / admin |
| Grafana | http://localhost:3000 | admin / admin |
| Console MinIO | http://localhost:9001 | `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` |
| API S3 MinIO | http://localhost:9000 | idem |
| PostgreSQL | localhost:5432 | base `airflow` |
| Kafka (hôte) | localhost:29092 | — |

### 6. Exécution
1. Le producer interroge l'API chaque heure et publie la mesure dans Kafka. Le consumer l'écrit dans MinIO (`raw/meteo_lille_<date>.json`).
2. Dans Airflow, active `traitement_spark` (bouton ON) : il tourne toutes les heures et lit tous les fichiers du bucket.
3. L'anti-doublon se fait sur `validity_time` : relancer le traitement n'insère jamais deux fois la même mesure.
4. `collect_meteo_lille` reste en pause : il n'est plus nécessaire depuis l'arrivée du producer.

Pour lancer un traitement à la main :

```bash
docker exec airflow-scheduler airflow dags trigger traitement_spark
```

### 7. Dashboard Grafana
Source de données PostgreSQL (hôte `postgres:5432`), puis trois panneaux Time series :

```sql
SELECT validity_time::timestamptz AS time, t - 273.15 AS temperature_c FROM meteo_lille ORDER BY 1;
SELECT validity_time::timestamptz AS time, u AS humidite FROM meteo_lille ORDER BY 1;
SELECT validity_time::timestamptz AS time, ff AS vent FROM meteo_lille ORDER BY 1;
```

## Arrêt

```bash
docker compose down
```

Les données PostgreSQL, MinIO et le dashboard Grafana sont conservés dans leurs volumes.