import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import col


def process():
    # 1. Identifiants MinIO lus dans l'environnement (plus rien en dur)
    minio_endpoint = os.getenv("MINIO_ENDPOINT")
    minio_user = os.getenv("MINIO_ROOT_USER")
    minio_password = os.getenv("MINIO_ROOT_PASSWORD")

    # 2. Session Spark : driver PostgreSQL + connecteur S3A pour MinIO
    spark = SparkSession.builder \
        .appName("MeteoTransformation") \
        .config(
            "spark.jars.packages",
            "org.postgresql:postgresql:42.6.0,"
            "org.apache.hadoop:hadoop-aws:3.3.4,"
            "com.amazonaws:aws-java-sdk-bundle:1.12.262",
        ) \
        .config("spark.hadoop.fs.s3a.endpoint", minio_endpoint) \
        .config("spark.hadoop.fs.s3a.access.key", minio_user) \
        .config("spark.hadoop.fs.s3a.secret.key", minio_password) \
        .config("spark.hadoop.fs.s3a.path.style.access", "true") \
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false") \
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem") \
        .getOrCreate()

    host = os.getenv("POSTGRES_HOST")
    db = os.getenv("POSTGRES_DB")
    url = f"jdbc:postgresql://{host}:5432/{db}"
    props = {
        "user": os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
        "driver": "org.postgresql.Driver",
    }

    # 3. Lecture des données brutes dans MinIO (Data Lake)
    input_path = "s3a://meteo-donnees/raw/*.json"
    try:
        df = spark.read.option("multiLine", "true").json(input_path)
    except Exception as e:
        print(f"Aucun fichier trouvé à lire pour l'instant : {e}")
        return

    # 4. Nettoyage
    df_clean = df.dropna(subset=["validity_time", "t"]) \
        .filter(col("t") > -50) \
        .dropDuplicates(["validity_time"])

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
    