import os

from injector import inject
from pyspark.sql import SparkSession, DataFrame

from app.config.settings import CLIArgs, AppSettings
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.utils.app_logger import logger


class SparkService:
    @inject
    def __init__(self, db_config_provider: DatabaseConfigProvider, cli: CLIArgs, settings: AppSettings):
        builder = (SparkSession.builder
                   .appName("BlooqualityDiagnosis")
                   .config("spark.jars.packages", ",".join([
                         "org.postgresql:postgresql:42.7.7",
                         "com.google.cloud.sql:postgres-socket-factory:1.27.0", # gcp cloudsql connector
                         "commons-logging:commons-logging:1.3.5"]) # Missing dep for the upper dep
                     )
                   .config("spark.network.timeout", "300s")
                   .config("spark.sql.broadcastTimeout", "300")
                   .config("spark.executor.heartbeatInterval", "60s")
                   .config("spark.kubernetes.executor.deleteOnTermination", "true")
                   # Reduce shuffle partitions from default 200 to match actual parallelism.
                   # Default 200 creates 200 tasks per groupBy, but with 2 executor cores
                   # only 2 run concurrently → 100 scheduling rounds with Kubernetes overhead.
                   .config("spark.sql.shuffle.partitions", "4")
                   # Native Prometheus endpoint — exposes JVM/executor metrics at :4040/metrics/executors/prometheus/
                   # Annotations let Prometheus auto-discover the driver pod via K8s SD.
                   .config("spark.ui.prometheus.enabled", "true")
                   .config("spark.kubernetes.driver.annotation.prometheus.io/scrape", "true")
                   .config("spark.kubernetes.driver.annotation.prometheus.io/path", "/metrics/executors/prometheus/")
                   .config("spark.kubernetes.driver.annotation.prometheus.io/port", "4040"))

        if settings.spark_node_pool:
            _pool = settings.spark_node_pool
            _selector = "cloud.google.com/gke-nodepool"
            builder = (builder
                       .config(f"spark.kubernetes.driver.node.selector.{_selector}", _pool)
                       .config(f"spark.kubernetes.executor.node.selector.{_selector}", _pool))
            logger.info(f"Spark node pool pinned to: {_pool}")

        self.spark = builder.getOrCreate()
        db_config = db_config_provider.get_db_config(cli.tenant)
        self._partition_rows = settings.jdbc_partition_rows
        self._max_partitions = settings.jdbc_max_partitions
        sa_actual = settings.service_account or os.getenv("DB_IAM_USER")

        if db_config.user is None or db_config.password is None:
            if not sa_actual:
                raise ValueError(
                    "SERVICE_ACCOUNT o DB_IAM_USER env var is required for Cloud SQL IAM auth but is not set. "
                    "Add SERVICE_ACCOUNT=<sa-name>@<project>.iam to the K8s manifest."
                )
            

            self.__jdbc_url  = (
                f"jdbc:postgresql://google/{db_config.name}"
                f"?cloudSqlInstance={db_config.host}"
                f"&socketFactory=com.google.cloud.sql.postgres.SocketFactory"
                f"&enableIamAuth=true"
                f"&sslmode=disable"
            )

            self.__db_properties = {
                "user": sa_actual,
                "driver": "org.postgresql.Driver",
                "fetchsize": "50000",
                "queryTimeout": "300",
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
                "loginTimeout": "30",
                "fetchsize": "50000",
                "queryTimeout": "300",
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


    def _query_partition_bounds(self, table_name: str) -> dict | None:
        """Run a lightweight psycopg2 pre-query to discover JDBC partition parameters.

        Returns a dict with partition_column/lower_bound/upper_bound/num_partitions,
        or None to fall back to a single-partition read (Cloud SQL IAM, small tables,
        tables without an integer column, or any psycopg2 failure).
        """
        if not getattr(self, "_psycopg2_dsn", None):
            return None  # Cloud SQL IAM: no psycopg2 available

        schema, table = table_name.split(".", 1) if "." in table_name else ("public", table_name)
        import math, psycopg2
        try:
            conn = psycopg2.connect(**self._psycopg2_dsn)
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """SELECT column_name FROM information_schema.columns
                           WHERE table_schema=%s AND table_name=%s
                             AND data_type IN ('integer','bigint','smallint')
                           ORDER BY ordinal_position LIMIT 1""",
                        (schema, table),
                    )
                    row = cur.fetchone()
                    if not row:
                        return None
                    col = row[0]
                    cur.execute(
                        f'SELECT MIN("{col}"), MAX("{col}"), COUNT(*) FROM "{schema}"."{table}"'
                    )
                    min_val, max_val, count = cur.fetchone()
                    if min_val is None or count == 0:
                        return None
                    num_parts = max(1, min(self._max_partitions,
                                          math.ceil(count / self._partition_rows)))
                    if num_parts == 1:
                        return None  # small table; single partition is fine
                    return {
                        "partition_column": col,
                        "lower_bound": int(min_val),
                        "upper_bound": int(max_val) + 1,  # +1 ensures last row lands in final bucket
                        "num_partitions": num_parts,
                    }
            finally:
                conn.close()
        except Exception as e:
            logger.warning(f"Auto-partition bounds query failed for {table_name}: {e}")
            return None

    def read_table(self, table_name: str, predicates: list[str] | None = None,
                   num_partitions: int | None = None, partition_column: str | None = None,
                   lower_bound: int | None = None, upper_bound: int | None = None) -> DataFrame:
        try:
            if predicates is not None:
                return self.spark.read.jdbc(
                    url=self.__jdbc_url, table=table_name,
                    properties=self.__db_properties, predicates=predicates
                )
            if num_partitions and partition_column and lower_bound is not None and upper_bound is not None:
                return self.spark.read.jdbc(
                    url=self.__jdbc_url, table=table_name,
                    column=partition_column, lowerBound=lower_bound,
                    upperBound=upper_bound, numPartitions=num_partitions,
                    properties=self.__db_properties
                )
            bounds = self._query_partition_bounds(table_name)
            if bounds:
                logger.debug(
                    f"Auto-partitioning {table_name} on '{bounds['partition_column']}' "
                    f"into {bounds['num_partitions']} partitions "
                    f"[{bounds['lower_bound']}, {bounds['upper_bound']})"
                )
                return self.spark.read.jdbc(
                    url=self.__jdbc_url, table=table_name,
                    column=bounds["partition_column"],
                    lowerBound=bounds["lower_bound"],
                    upperBound=bounds["upper_bound"],
                    numPartitions=bounds["num_partitions"],
                    properties=self.__db_properties,
                )
            return self.spark.read.jdbc(url=self.__jdbc_url, table=table_name, properties=self.__db_properties)
        except Exception as e:
            logger.error(f"Failed to read table {table_name} from postgres. Error: {str(e)}")
            raise e


    def write_table(self, df: DataFrame, table_name: str, mode: str = "append", extra_properties: dict | None = None):
        # coalesce(1) ensures a single JDBC connection per write, preventing
        # connection pool exhaustion on Cloud SQL with multiple sequential writes
        # https://stackoverflow.com/questions/79534280/how-to-write-a-pyspark-dataframe-to-an-sql-database-with-columns-required-to-be
        try:
            props = {**self.__db_properties, "stringtype": "unspecified"}
            if extra_properties:
                props = {**props, **extra_properties}
            return df.coalesce(1).write.jdbc(url=self.__jdbc_url, table=table_name, properties=props, mode=mode)
        except Exception as e:
            logger.error(f"Failed to write table {table_name} to postgres")
            raise e


    def execute_pg_statement(self, sql: str) -> None:
        """Execute a PostgreSQL statement directly via psycopg2 (for void-returning functions)."""
        if not getattr(self, "_psycopg2_dsn", None):
            # Cloud SQL IAM mode does not have a psycopg2 DSN, but the Spark JVM
            # already has the PostgreSQL driver and connection properties.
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
        import psycopg2
        conn = psycopg2.connect(**self._psycopg2_dsn)
        try:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(sql)
        finally:
            conn.close()

    def get_spark_session(self):
        return self.spark

    def stop(self):
        self.spark.stop()
