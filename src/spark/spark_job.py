import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import col


def process():
    # 1. Session Spark avec le driver JDBC PostgreSQL
    spark = SparkSession.builder \
        .appName("MeteoTransformation") \
        .config("spark.jars.packages", "org.postgresql:postgresql:42.6.0") \
        .getOrCreate()

    # 2. Identifiants lus dans l'environnement (plus rien en dur)
    host = os.getenv("POSTGRES_HOST")
    db = os.getenv("POSTGRES_DB")
    url = f"jdbc:postgresql://{host}:5432/{db}"
    props = {
        "user": os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
        "driver": "org.postgresql.Driver",
    }

    # 3. Lecture des données brutes
    input_path = "/opt/airflow/src/data/meteo_raw.json"
    try:
        df = spark.read.json(input_path)
    except Exception as e:
        print(f"Aucun fichier trouvé à lire pour l'instant : {e}")
        return

    # 4. Nettoyage
    df_clean = df.dropna(subset=["validity_time", "t"]).filter(col("t") > -50)

    # 5. Anti-doublons : on retire les mesures déjà présentes dans la table
    try:
        existing = spark.read.jdbc(url=url, table="meteo_lille", properties=props) \
            .select("validity_time").distinct()
        df_new = df_clean.join(existing, on="validity_time", how="left_anti")
    except Exception:
        # La table n'existe pas encore : tout est nouveau
        df_new = df_clean

    # 6. Écriture
    nb = df_new.count()
    if nb == 0:
        print("Aucune nouvelle mesure à insérer.")
        return

    df_new.write.jdbc(url=url, table="meteo_lille", mode="append", properties=props)
    print(f"{nb} nouvelle(s) mesure(s) insérée(s) dans PostgreSQL !")


if __name__ == "__main__":
    process()
    