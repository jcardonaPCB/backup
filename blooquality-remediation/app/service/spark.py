import math

import psycopg2
from injector import inject
from pyspark.sql import SparkSession, DataFrame

from app.config.settings import CLIArgs, AppSettings
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.utils.app_logger import logger


class SparkService:
    @inject
    def __init__(self, db_config_provider: DatabaseConfigProvider, cli: CLIArgs, settings: AppSettings):
        self.settings = settings
        self.spark = (SparkSession.builder
                      .appName("BlooqualityDiagnosis")
                      .config("spark.jars.packages", ",".join([
                            "org.postgresql:postgresql:42.7.7",
                            "com.google.cloud.sql:postgres-socket-factory:1.27.0",
                            "commons-logging:commons-logging:1.3.5",
                            # Hadoop GCS connector: registers the gs:// scheme for
                            # checkpoint dirs and parquet writes (google-cloud-storage
                            # alone is the Java client API, not a Hadoop FileSystem).
                            # NOTE: only effective when the session is created without
                            # spark-submit; under spark-submit the jar comes from the
                            # image (ivy.xml) or --jars on the CLI.
                            "com.google.cloud.bigdataoss:gcs-connector:3.1.18"])
                        )
                      .config("spark.hadoop.fs.gs.impl",
                              "com.google.cloud.hadoop.fs.gcs.GoogleHadoopFileSystem")
                      .config("spark.hadoop.fs.AbstractFileSystem.gs.impl",
                              "com.google.cloud.hadoop.fs.gcs.GoogleHadoopFS")
                      .config("spark.hadoop.fs.gs.auth.type", "APPLICATION_DEFAULT")
                      .config("spark.network.timeout", "300s")
                      .config("spark.sql.broadcastTimeout", "300")
                      .config("spark.executor.heartbeatInterval", "60s")
                      .config("spark.kubernetes.executor.deleteOnTermination", "true")
                      # AQE auto-coalesces small shuffle partitions while raising the ceiling
                      # for large datasets — replaces the hardcoded 4-partition limit.
                      .config("spark.sql.adaptive.enabled", "true")
                      .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
                      .config("spark.sql.shuffle.partitions", str(settings.shuffle_partitions))
                      .config("spark.driver.maxResultSize", "2g")
                      .getOrCreate())
        db_config = db_config_provider.get_db_config(cli.tenant)

        if db_config.user is None or db_config.password is None:
            if not settings.DB_IAM_USER:
                raise ValueError(
                    "Database config is missing user/password, so Cloud SQL IAM mode is being used, "
                    "but DB_IAM_USER is not configured."
                )

            # cloud sql connector
            self.__jdbc_url = (
                f"jdbc:postgresql://google/{db_config.name}"
                f"?cloudSqlInstance={db_config.host}"
                f"&socketFactory=com.google.cloud.sql.postgres.SocketFactory"
                f"&enableIamAuth=true"
                f"&sslmode=disable"
            )

            self.__db_properties = {
                "user": settings.DB_IAM_USER,
                "driver": "org.postgresql.Driver"
            }
        else:
            # standard connection ssl disabled for local testing.
            # In production, use cloud sql connector above.
            self.__jdbc_url = f"jdbc:postgresql://{db_config.host}:{db_config.port}/{db_config.name}"

            self.__db_properties = {
                "user": db_config.user,
                "password": db_config.password,
                "driver": "org.postgresql.Driver",
                "ssl": "true" if db_config.ssl_mode != "disable" else "false",
                "sslmode": db_config.ssl_mode,
                "socketTimeout": "120",
                "connectTimeout": "30",
                "loginTimeout": "30"
            }

            # psycopg2 kwargs for direct execution (void-returning functions, DDL)
            # Strip brackets from IPv6 addresses (JDBC uses [::1], psycopg2 uses ::1)
            self._psycopg2_dsn = {
                "host": db_config.host.strip("[]"),
                "port": db_config.port,
                "dbname": db_config.name,
                "user": db_config.user,
                "password": db_config.password,
                "sslmode": db_config.ssl_mode,
            }
            return

        self._psycopg2_dsn = None  # Cloud SQL IAM: psycopg2 direct calls not supported

    def read_table(self, table_name: str, predicates: list[str] | None = None) -> DataFrame:
        try:
            if predicates is not None:
                return self.spark.read.jdbc(
                    url=self.__jdbc_url,
                    table=table_name,
                    properties=self.__db_properties,
                    predicates=predicates,
                )
            return self.spark.read.jdbc(
                url=self.__jdbc_url,
                table=table_name,
                properties=self.__db_properties,
            )
        except Exception as e:
            logger.error(f"Failed to read table {table_name} from postgres")
            raise e

    def count_rows(self, table_name: str) -> int:
        """COUNT(*) the given table. table_name must already be a quoted/safe subquery or plain name."""
        q = f"(SELECT COUNT(*) AS c FROM {table_name}) AS _bq_cnt"
        return int(self.read_table(q).collect()[0]["c"])

    def read_table_single_scan(
        self,
        table_name: str,
        num_partitions: int | None = None,
    ) -> DataFrame:
        """Single JDBC scan + Spark-side repartition. Replaces N hash-bucket full-scans."""
        num_partitions = num_partitions if num_partitions is not None else self.settings.write_partitions
        return self.read_table(table_name).repartition(num_partitions)

    def read_table_partitioned(
        self,
        table_name: str,
        pk: str = "id",
        target_rows: int | None = None,
    ) -> DataFrame:
        """Read table split into ~target_rows-record partitions using hash bucketing on pk.

        Uses Postgres hashtextextended() to distribute UUID PKs evenly across N buckets
        — one Spark partition per bucket, all read in parallel.
        Falls back to single-partition read when the table is small enough.

        Partition count is capped at settings.max_read_partitions (default 16): each
        hash predicate is a full table scan on the Postgres side (the hash expression
        is not indexable), so N partitions = N concurrent full scans competing for DB
        CPU — effective parallelism is bounded by the database, not Spark.
        """
        target_rows = target_rows if target_rows is not None else self.settings.read_partition_size
        total = self.count_rows(table_name)
        if total <= target_rows:
            logger.info(f"read_table_partitioned: {table_name} has {total:,} rows — single partition")
            return self.read_table(table_name)

        n = math.ceil(total / target_rows)
        if n > self.settings.max_read_partitions:
            logger.info(
                f"read_table_partitioned: {n} partitions capped at "
                f"{self.settings.max_read_partitions} (MAX_READ_PARTITIONS)"
            )
            n = self.settings.max_read_partitions
        predicates = [
            f"abs(hashtextextended(CAST({pk} AS text), 0)) % {n} = {k}"
            for k in range(n)
        ]
        logger.info(
            f"read_table_partitioned: {table_name} has {total:,} rows — "
            f"{n} partitions (~{target_rows:,} rows each)"
        )
        return self.read_table(table_name, predicates=predicates)

    def write_table(
        self,
        df: DataFrame,
        table_name: str,
        mode: str = "append",
        extra_properties: dict | None = None,
        parallel: bool = True,
        num_partitions: int | None = None,
    ) -> None:
        """Write df to PostgreSQL.

        parallel=True  → repartition to num_partitions (default _WRITE_PARTITIONS) for
                         concurrent JDBC connections. Wide/large writes (many columns,
                         O(1M) rows) should pass a larger num_partitions to keep each
                         partition's materialized data small enough to avoid executor
                         OOM — _WRITE_PARTITIONS=16 is sized for narrow audit tables,
                         not full-width corrected-row dumps.
        parallel=False → coalesce(1) for tiny writes (r_control, metrics) that must be
                         single-connection to respect FK insertion ordering.
        """
        try:
            props = {
                **self.__db_properties,
                "stringtype": "unspecified",
                "batchsize": "5000",
            }
            if extra_properties:
                props = {**props, **extra_properties}

            if parallel:
                writer_df = df.repartition(num_partitions or self.settings.write_partitions)
            else:
                writer_df = df.coalesce(1)

            writer_df.write.jdbc(url=self.__jdbc_url, table=table_name, properties=props, mode=mode)
        except Exception as e:
            logger.error(f"Failed to write table {table_name} to postgres")
            raise e

    def execute_pg_statement(self, sql: str) -> None:
        """Execute a PostgreSQL statement directly via psycopg2 (for void-returning functions)."""
        if not getattr(self, "_psycopg2_dsn", None):
            # Cloud SQL IAM mode does not have a psycopg2 DSN, but Spark's JVM
            # already has the PostgreSQL driver and IAM connection properties.
            jvm = self.spark._sc._gateway.jvm
            props = jvm.java.util.Properties()
            for key, value in self.__db_properties.items():
                props.setProperty(str(key), str(value))

            conn = jvm.java.sql.DriverManager.getConnection(self.__jdbc_url, props)
            try:
                stmt = conn.createStatement()
                try:
                    stmt.execute(sql)
                finally:
                    stmt.close()
            finally:
                conn.close()
            return
        conn = psycopg2.connect(**self._psycopg2_dsn)
        try:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(sql)
        finally:
            conn.close()

    def set_run_checkpoint_dir(self, tenant: str, run_id: str) -> str:
        """Set a per-run checkpoint dir namespaced by tenant/run_id (multi-tenant safe).

        Spark does not clean checkpoint files automatically — pair every call with
        cleanup_checkpoint_dir() once the checkpointed DataFrames are no longer needed.
        """
        path = f"{self.settings.checkpoint_path.rstrip('/')}/{tenant}/{run_id}"
        self.spark.sparkContext.setCheckpointDir(path)
        logger.info(f"Checkpoint dir set: {path}")
        return path

    def cleanup_checkpoint_dir(self, path: str) -> None:
        """Best-effort recursive delete of a per-run checkpoint dir via Hadoop FS."""
        try:
            jvm = self.spark._jvm
            hadoop_conf = self.spark._jsc.hadoopConfiguration()
            hpath = jvm.org.apache.hadoop.fs.Path(path)
            fs = hpath.getFileSystem(hadoop_conf)
            if fs.exists(hpath):
                fs.delete(hpath, True)
                logger.info(f"Checkpoint dir cleaned: {path}")
        except Exception as e:
            logger.warning(f"Could not clean checkpoint dir {path}: {e}")

    def get_spark_session(self):
        return self.spark

    def stop(self):
        self.spark.stop()
