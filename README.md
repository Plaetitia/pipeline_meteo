# 🌤️ Pipeline Météo - Lille

Pipeline ETL de bout en bout : collecte, traitement et visualisation de données météorologiques.

---

## 🏗️ Sujet & Architecture

Le pipeline collecte chaque heure les observations de la station de Lille (API Météo-France), les nettoie avec PySpark, les stocke dans PostgreSQL et les affiche sur Grafana, le tout orchestré par Apache Airflow.

```text
API Météo-France → Airflow (collecte) → src/data/meteo_raw.json → PySpark → PostgreSQL → Grafana
                          └─ déclenche le DAG de traitement à la fin de la collecte
```

## 🛠️ Technologies

- **Apache Airflow** : orchestration (2 DAGs)
- **Apache Spark (PySpark)** : nettoyage et insertion sans doublons
- **PostgreSQL** : stockage relationnel
- **Grafana** : dashboard « Météo Lille »
- **Docker & Docker Compose** : conteneurisation
- **Git / GitHub** : versionnage

## 📁 Structure du projet

```text
pipeline_meteo/
├── airflow/dags/
│   ├── collect_meteo_lille.py   # collecte API, puis déclenche le traitement
│   └── traitement_spark.py      # lance le job Spark
├── src/
│   ├── data/                    # meteo_raw.json (donnée brute, non versionnée)
│   └── spark/spark_job.py       # nettoyage + écriture PostgreSQL
├── sql/init.sql
├── Dockerfile                   # image Airflow avec Java et PySpark
├── docker-compose.yml
└── README.md
```

## 🚀 Lancement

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
POSTGRES_HOST, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB
```

### 4. Démarrage

```bash
docker compose up -d
docker compose ps
```

### 5. Interfaces

| Service | URL | Identifiants |
|---|---|---|
| Airflow | http://localhost:8080 | admin / admin |
| Grafana | http://localhost:3000 | admin / admin |
| PostgreSQL | localhost:5432 | base `airflow` |

### 6. Exécution
1. Dans Airflow, active `collect_meteo_lille` et `traitement_spark` (bouton ON).
2. Déclenche `collect_meteo_lille` (▶). À la fin, il lance automatiquement `traitement_spark`.
3. Ensuite, la collecte tourne toute seule chaque heure.

### 7. Dashboard Grafana
Source de données PostgreSQL (hôte `postgres:5432`), puis trois panneaux Time series :

```sql
SELECT validity_time::timestamptz AS time, t - 273.15 AS temperature_c FROM meteo_lille ORDER BY 1;
SELECT validity_time::timestamptz AS time, u AS humidite FROM meteo_lille ORDER BY 1;
SELECT validity_time::timestamptz AS time, ff AS vent FROM meteo_lille ORDER BY 1;
```

## 🛑 Arrêt

```bash
docker compose down
```

Les données PostgreSQL et le dashboard Grafana sont conservés dans leurs volumes.