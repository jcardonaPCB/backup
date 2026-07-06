"""
Tests for the O(f) remediation flow changes:
  - SparkService.read_table_single_scan
  - DataRemediator._load_existing_diagnosis (GCS cache)
  - TableVersionManager._build_corrected_df
  - TableVersionManager.upsert_remediated_table
  - main._flag_diagnosis_remediated
"""

import json
import os

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime

# app.remediation must be seeded into sys.modules before app.versioning is imported.
# Both have a mutual dependency (_validate_ident in remediation, TableVersionManager in
# versioning). Python resolves this correctly only when remediation loads first — since
# _validate_ident is defined before the line that imports versioning.
import app.remediation  # noqa: F401


# ─────────────────────────────────────────────────────────────────────────────
# SparkService.read_table_single_scan
# ─────────────────────────────────────────────────────────────────────────────

class TestReadTableSingleScan:

    def _make_service(self):
        from app.service import spark as spark_mod
        svc = MagicMock()
        svc.settings.write_partitions = 16
        dummy_df = MagicMock()
        svc.read_table.return_value = dummy_df
        dummy_df.repartition.return_value = dummy_df
        svc.read_table_single_scan = lambda table, num_partitions=None: \
            spark_mod.SparkService.read_table_single_scan(svc, table, num_partitions=num_partitions)
        return svc, dummy_df

    def test_calls_read_table_once(self):
        svc, _ = self._make_service()
        svc.read_table_single_scan("tenant_data.customers")
        svc.read_table.assert_called_once_with("tenant_data.customers")

    def test_calls_repartition_with_default_partitions(self):
        svc, dummy_df = self._make_service()
        svc.read_table_single_scan("tenant_data.customers")
        dummy_df.repartition.assert_called_once_with(16)

    def test_calls_repartition_with_custom_partitions(self):
        svc, dummy_df = self._make_service()
        svc.read_table_single_scan("tenant_data.customers", num_partitions=8)
        dummy_df.repartition.assert_called_once_with(8)

    def test_does_not_call_count_rows(self):
        svc, _ = self._make_service()
        svc.read_table_single_scan("tenant_data.customers")
        svc.count_rows.assert_not_called()

    def test_returns_repartitioned_dataframe(self):
        svc, dummy_df = self._make_service()
        result = svc.read_table_single_scan("tenant_data.customers")
        assert result is dummy_df


# ─────────────────────────────────────────────────────────────────────────────
# DataRemediator._load_existing_diagnosis
# ─────────────────────────────────────────────────────────────────────────────

class TestLoadExistingDiagnosis:

    def _obj(self, fake_df=None):
        from app.remediation import DataRemediator
        obj = MagicMock(spec=DataRemediator)
        obj.logger = MagicMock()
        obj.spark = MagicMock()
        if fake_df is not None:
            obj.spark.read.parquet.return_value = fake_df
        return obj

    def _mock_gcs(self, exists=True, manifest_dict=None):
        blob = MagicMock()
        blob.exists.return_value = exists
        if manifest_dict is not None:
            blob.download_as_text.return_value = json.dumps(manifest_dict)
        bucket = MagicMock()
        bucket.blob.return_value = blob
        client = MagicMock()
        client.bucket.return_value = bucket
        return client, bucket, blob

    def test_returns_none_when_no_manifest(self):
        from app.remediation import DataRemediator
        client, _, _ = self._mock_gcs(exists=False)
        with patch("google.cloud.storage.Client", return_value=client):
            result = DataRemediator._load_existing_diagnosis(
                self._obj(), "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        assert result is None

    def test_returns_none_when_status_is_remediated(self):
        from app.remediation import DataRemediator
        m = {"status": "remediated", "data_path": "gs://x/y", "run_id": "abc", "row_count": 10}
        client, _, _ = self._mock_gcs(manifest_dict=m)
        with patch("google.cloud.storage.Client", return_value=client):
            result = DataRemediator._load_existing_diagnosis(
                self._obj(), "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        assert result is None

    def test_returns_dataframe_when_status_is_pending(self):
        from app.remediation import DataRemediator
        fake_df = MagicMock()
        m = {
            "status": "pending",
            "data_path": "gs://internal-infrab/quality/diagnosis-findings/customers/data",
            "run_id": "abc-123",
            "row_count": 42,
            "timestamp": "2026-06-23T10:00:00",
        }
        client, _, _ = self._mock_gcs(manifest_dict=m)
        obj = self._obj(fake_df=fake_df)
        with patch("google.cloud.storage.Client", return_value=client):
            result = DataRemediator._load_existing_diagnosis(
                obj, "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        assert result is fake_df
        obj.spark.read.parquet.assert_called_once_with(m["data_path"])

    def test_returns_none_on_gcs_exception(self):
        from app.remediation import DataRemediator
        obj = self._obj()
        with patch("google.cloud.storage.Client", side_effect=Exception("network error")):
            result = DataRemediator._load_existing_diagnosis(
                obj, "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        assert result is None
        obj.logger.warning.assert_called_once()

    def test_correct_bucket_and_blob_path_parsed(self):
        from app.remediation import DataRemediator
        client, bucket, blob = self._mock_gcs(exists=False)
        with patch("google.cloud.storage.Client", return_value=client):
            DataRemediator._load_existing_diagnosis(
                self._obj(), "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        client.bucket.assert_called_once_with("internal-infrab")
        bucket.blob.assert_called_once_with(
            "quality/diagnosis-findings/customers/_manifest.json"
        )

    def test_logs_run_info_when_reusing_pending(self):
        from app.remediation import DataRemediator
        fake_df = MagicMock()
        m = {
            "status": "pending", "run_id": "xyz", "row_count": 99,
            "timestamp": "2026-06-23T10:00:00",
            "data_path": "gs://x/y",
        }
        client, _, _ = self._mock_gcs(manifest_dict=m)
        obj = self._obj(fake_df=fake_df)
        with patch("google.cloud.storage.Client", return_value=client):
            DataRemediator._load_existing_diagnosis(
                obj, "gs://internal-infrab/quality/diagnosis-findings", "customers"
            )
        obj.logger.info.assert_called_once()
        log_msg = obj.logger.info.call_args[0][0]
        assert "xyz" in log_msg  # run_id
        assert "99" in log_msg   # row_count


# ─────────────────────────────────────────────────────────────────────────────
# TableVersionManager._build_corrected_df — structural tests (no SparkContext)
# ─────────────────────────────────────────────────────────────────────────────

class TestBuildCorrectedDf:
    """
    _build_corrected_df flow (single-join strategy):
      df_remediation.filter.withColumn.filter.select → df_rem_pivot
      df_rem_pivot.select("column_name").distinct().collect() → remediated_columns
      if empty → early return df_bad.withColumn(run_id).withColumn(ts)
      if non-empty → df_rem_pivot.groupBy("original_pk").agg(map) → df_corr_map
                     df_bad.join(df_corr_map, …, "left").select(…) → withColumn x2
    """

    def _make_vm(self):
        from app.versioning import TableVersionManager
        svc = MagicMock()
        spark = MagicMock()
        vm = TableVersionManager.__new__(TableVersionManager)
        vm.spark_service = svc
        vm.spark = spark
        vm.source_schema = "tenant_data"
        vm.logger = MagicMock()
        return vm, spark

    def _mock_F(self):
        F = MagicMock()
        F.col.return_value = MagicMock()
        F.row_number.return_value = MagicMock()
        F.lit.return_value = MagicMock()
        F.current_timestamp.return_value = MagicMock()
        return F

    def _make_chain(self, remediated_cols):
        """
        Build df_remediation mock such that the dedup chain produces df_rem_pivot,
        and df_rem_pivot.select("column_name").distinct().collect() returns remediated_cols.
        """
        df_rem_pivot = MagicMock()
        df_rem_pivot.select.return_value.distinct.return_value.collect.return_value = remediated_cols

        chain = MagicMock()
        chain.filter.return_value = chain
        chain.withColumn.return_value = chain
        chain.select.return_value = df_rem_pivot  # final .select("original_pk",…)

        df_remediation = MagicMock()
        df_remediation.filter.return_value = chain
        return df_remediation, df_rem_pivot, chain

    def test_zero_columns_early_return_adds_metadata(self):
        """When no corrections exist, df_bad gets run_id and timestamp columns."""
        from app.versioning import TableVersionManager
        vm, _ = self._make_vm()
        mock_F = self._mock_F()

        df_bad = MagicMock()
        df_bad.columns = ["id", "name"]
        df_bad.withColumn.return_value = df_bad  # chain

        df_remediation, _, _ = self._make_chain([])  # empty → early return

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager._build_corrected_df(
                vm, df_bad=df_bad, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        calls = [c[0][0] for c in df_bad.withColumn.call_args_list]
        assert "_remediation_run_id" in calls
        assert "_remediation_timestamp" in calls
        # No join performed on the zero-column path
        df_bad.join.assert_not_called()

    def test_builds_correction_map_grouped_by_pk(self):
        from app.versioning import TableVersionManager
        vm, spark = self._make_vm()
        mock_F = self._mock_F()

        df_bad = MagicMock()
        df_bad.columns = ["id", "email"]

        df_remediation, df_rem_pivot, _ = self._make_chain(
            [{"column_name": "email"}]
        )

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager._build_corrected_df(
                vm, df_bad=df_bad, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        df_rem_pivot.groupBy.assert_called_once_with("original_pk")
        mock_F.map_from_entries.assert_called_once()

    def test_joins_df_bad_with_correction_map_left(self):
        from app.versioning import TableVersionManager
        vm, spark = self._make_vm()
        mock_F = self._mock_F()

        df_bad = MagicMock()
        df_bad.columns = ["id", "email"]

        df_remediation, df_rem_pivot, _ = self._make_chain(
            [{"column_name": "email"}]
        )

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager._build_corrected_df(
                vm, df_bad=df_bad, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        df_bad.join.assert_called_once()
        # Third positional arg (or how kwarg) must be a left join
        join_call = df_bad.join.call_args
        how = join_call[0][2] if len(join_call[0]) > 2 else join_call[1].get("how")
        assert how == "left"

    def test_adds_remediation_metadata_columns(self):
        from app.versioning import TableVersionManager
        vm, spark = self._make_vm()
        mock_F = self._mock_F()

        df_bad = MagicMock()
        df_bad.columns = ["id", "email"]

        df_remediation, _, _ = self._make_chain([{"column_name": "email"}])
        result_df = MagicMock()
        result_df.withColumn.return_value = result_df
        df_bad.join.return_value.select.return_value = result_df

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager._build_corrected_df(
                vm, df_bad=df_bad, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-999", pk_name="id",
            )

        col_names = [c[0][0] for c in result_df.withColumn.call_args_list]
        assert "_remediation_run_id" in col_names
        assert "_remediation_timestamp" in col_names


# ─────────────────────────────────────────────────────────────────────────────
# TableVersionManager.create_remediated_table (ENABLE_VERSIONED_FIXED_TABLES path)
# ─────────────────────────────────────────────────────────────────────────────

class TestCreateRemediatedTable:
    """
    Reactivated dead code (was never called) — rewritten to use the same
    single-join strategy as _build_corrected_df instead of one LEFT JOIN per
    remediated column, which OOMs on wide sources.
    """

    def _make_vm(self):
        from app.versioning import TableVersionManager
        svc = MagicMock()
        spark = MagicMock()
        vm = TableVersionManager.__new__(TableVersionManager)
        vm.spark_service = svc
        vm.spark = spark
        vm.source_schema = "tenant_data"
        vm.logger = MagicMock()
        vm.get_next_version_table_name = MagicMock(
            return_value="bq_versioned_tables.customers_fixed_v3"
        )
        vm._post_creation_grants = MagicMock()
        return vm, svc

    def _mock_F(self):
        F = MagicMock()
        F.col.return_value = MagicMock()
        F.row_number.return_value = MagicMock()
        F.lit.return_value = MagicMock()
        F.current_timestamp.return_value = MagicMock()
        return F

    def _make_chain(self, remediated_cols):
        df_rem_pivot = MagicMock()
        df_rem_pivot.select.return_value.distinct.return_value.collect.return_value = remediated_cols

        chain = MagicMock()
        chain.filter.return_value = chain
        chain.withColumn.return_value = chain
        chain.select.return_value = df_rem_pivot

        df_remediation = MagicMock()
        df_remediation.filter.return_value = chain
        return df_remediation, df_rem_pivot

    def test_joins_source_with_correction_map_once_left(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_vm()
        mock_F = self._mock_F()

        df_source = MagicMock()
        df_source.columns = ["id", "email"]
        result_df = MagicMock()
        result_df.withColumn.return_value = result_df
        result_df.count.return_value = 100
        df_source.join.return_value.select.return_value = result_df

        df_remediation, df_rem_pivot = self._make_chain([{"column_name": "email"}])

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager.create_remediated_table(
                vm, df_source=df_source, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        df_source.join.assert_called_once()
        how = df_source.join.call_args[0][2]
        assert how == "left"
        df_rem_pivot.groupBy.assert_called_once_with("original_pk")
        mock_F.map_from_entries.assert_called_once()

    def test_writes_with_errorifexists_and_sized_partitions(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_vm()
        mock_F = self._mock_F()

        df_source = MagicMock()
        df_source.columns = ["id", "email"]
        result_df = MagicMock()
        result_df.withColumn.return_value = result_df
        result_df.count.return_value = 25_000  # → ceil(25000/10000)=3 → max(16,3)=16
        df_source.join.return_value.select.return_value = result_df

        df_remediation, _ = self._make_chain([{"column_name": "email"}])

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager.create_remediated_table(
                vm, df_source=df_source, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        svc.write_table.assert_called_once_with(
            result_df, "bq_versioned_tables.customers_fixed_v3",
            mode="errorifexists", num_partitions=16,
        )

    def test_applies_post_creation_grants(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_vm()
        mock_F = self._mock_F()

        df_source = MagicMock()
        df_source.columns = ["id", "email"]
        result_df = MagicMock()
        result_df.withColumn.return_value = result_df
        result_df.count.return_value = 10
        df_source.join.return_value.select.return_value = result_df

        df_remediation, _ = self._make_chain([{"column_name": "email"}])

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            TableVersionManager.create_remediated_table(
                vm, df_source=df_source, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        vm._post_creation_grants.assert_called_once_with(
            "bq_versioned_tables.customers_fixed_v3"
        )

    def test_returns_new_table_name_and_count(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_vm()
        mock_F = self._mock_F()

        df_source = MagicMock()
        df_source.columns = ["id", "email"]
        result_df = MagicMock()
        result_df.withColumn.return_value = result_df
        result_df.count.return_value = 7
        df_source.join.return_value.select.return_value = result_df

        df_remediation, _ = self._make_chain([{"column_name": "email"}])

        with patch("app.versioning.F", mock_F), \
             patch("pyspark.sql.window.Window", MagicMock()):
            name, count = TableVersionManager.create_remediated_table(
                vm, df_source=df_source, df_remediation=df_remediation,
                source_table="tenant_data.customers", run_id="run-1", pk_name="id",
            )

        assert name == "bq_versioned_tables.customers_fixed_v3"
        assert count == 7


# ─────────────────────────────────────────────────────────────────────────────
# TableVersionManager.upsert_remediated_table
# ─────────────────────────────────────────────────────────────────────────────

class TestUpsertRemediatedTable:

    def _make_version_manager(self, row_count=5):
        from app.versioning import TableVersionManager
        svc = MagicMock()
        svc.count_rows.return_value = row_count
        vm = TableVersionManager.__new__(TableVersionManager)
        vm.spark_service = svc
        vm.spark = MagicMock()
        vm.source_schema = "tenant_data"
        vm.logger = MagicMock()
        return vm, svc

    def test_writes_to_staging_first(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_version_manager()
        df_corr = MagicMock()
        df_corr.columns = ["id", "name", "email"]
        TableVersionManager.upsert_remediated_table(
            vm, df_corr=df_corr, source_table="tenant_data.customers", pk_name="id"
        )
        svc.write_table.assert_called_once_with(
            df_corr, "bq_versioned_tables.customers_fixed_staging",
            mode="overwrite", num_partitions=16
        )

    def test_executes_upsert_sql(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_version_manager()
        df_corr = MagicMock()
        df_corr.columns = ["id", "name"]
        TableVersionManager.upsert_remediated_table(
            vm, df_corr=df_corr, source_table="tenant_data.customers", pk_name="id"
        )
        calls = [str(c) for c in svc.execute_pg_statement.call_args_list]
        upsert_call = next((c for c in calls if "ON CONFLICT" in c), None)
        assert upsert_call is not None
        assert "bq_versioned_tables.customers_fixed" in upsert_call
        assert "customers_fixed_staging" in upsert_call

    def test_drops_staging_table(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_version_manager()
        df_corr = MagicMock()
        df_corr.columns = ["id", "email"]
        TableVersionManager.upsert_remediated_table(
            vm, df_corr=df_corr, source_table="tenant_data.customers", pk_name="id"
        )
        drop_calls = [str(c) for c in svc.execute_pg_statement.call_args_list]
        drop_call = next((c for c in drop_calls if "DROP TABLE" in c), None)
        assert drop_call is not None
        assert "customers_fixed_staging" in drop_call

    def test_returns_canonical_name_and_count(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_version_manager(row_count=47)
        df_corr = MagicMock()
        df_corr.columns = ["id", "email"]
        name, count = TableVersionManager.upsert_remediated_table(
            vm, df_corr=df_corr, source_table="tenant_data.customers", pk_name="id"
        )
        assert name == "bq_versioned_tables.customers_fixed"
        assert count == 47

    def test_pk_column_excluded_from_update_set(self):
        from app.versioning import TableVersionManager
        vm, svc = self._make_version_manager()
        df_corr = MagicMock()
        df_corr.columns = ["id", "name", "email"]
        TableVersionManager.upsert_remediated_table(
            vm, df_corr=df_corr, source_table="tenant_data.customers", pk_name="id"
        )
        calls = [str(c) for c in svc.execute_pg_statement.call_args_list]
        upsert = next(c for c in calls if "ON CONFLICT" in c)
        set_part = upsert.split("DO UPDATE SET")[1]
        assert '"id"=EXCLUDED."id"' not in set_part
        assert '"name"=EXCLUDED."name"' in set_part
        assert '"email"=EXCLUDED."email"' in set_part


# ─────────────────────────────────────────────────────────────────────────────
# main._flag_diagnosis_remediated
# ─────────────────────────────────────────────────────────────────────────────

class TestFlagDiagnosisRemediated:

    def _results(self, status="success", table="tenant_data.customers"):
        return [{"status": status, "source_table": table}]

    def _mock_gcs(self, exists=True, manifest_dict=None):
        blob = MagicMock()
        blob.exists.return_value = exists
        if manifest_dict is not None:
            blob.download_as_text.return_value = json.dumps(manifest_dict)
        bucket = MagicMock()
        bucket.blob.return_value = blob
        client = MagicMock()
        client.bucket.return_value = bucket
        return client, bucket, blob

    _GCS_BASE = "gs://internal-infrab/quality/diagnosis-findings"

    def test_updates_pending_manifest_to_remediated(self):
        from main import _flag_diagnosis_remediated
        m = {"status": "pending", "run_id": "abc", "table": "tenant_data.customers", "row_count": 10}
        client, _, blob = self._mock_gcs(manifest_dict=m)
        with patch("google.cloud.storage.Client", return_value=client):
            _flag_diagnosis_remediated(self._results(), gcs_base=self._GCS_BASE)
        blob.upload_from_string.assert_called_once()
        uploaded = json.loads(blob.upload_from_string.call_args[0][0])
        assert uploaded["status"] == "remediated"
        assert "remediated_at" in uploaded

    def test_skips_already_remediated_manifest(self):
        from main import _flag_diagnosis_remediated
        m = {"status": "remediated", "run_id": "abc"}
        client, _, blob = self._mock_gcs(manifest_dict=m)
        with patch("google.cloud.storage.Client", return_value=client):
            _flag_diagnosis_remediated(self._results(), gcs_base=self._GCS_BASE)
        blob.upload_from_string.assert_not_called()

    def test_skips_missing_manifest(self):
        from main import _flag_diagnosis_remediated
        client, _, blob = self._mock_gcs(exists=False)
        with patch("google.cloud.storage.Client", return_value=client):
            _flag_diagnosis_remediated(self._results(), gcs_base=self._GCS_BASE)
        blob.upload_from_string.assert_not_called()

    def test_skips_failed_sources(self):
        from main import _flag_diagnosis_remediated
        # _flag_diagnosis_remediated initialises the bucket before the loop, so
        # client.bucket IS called. The observable invariant is that no manifest
        # is written (blob.upload_from_string never called) for a failed source.
        client, _, blob = self._mock_gcs(
            manifest_dict={"status": "pending", "run_id": "x", "row_count": 1}
        )
        with patch("google.cloud.storage.Client", return_value=client):
            _flag_diagnosis_remediated(self._results(status="error"), gcs_base=self._GCS_BASE)
        blob.upload_from_string.assert_not_called()

    def test_non_fatal_on_gcs_exception(self):
        from main import _flag_diagnosis_remediated
        with patch("google.cloud.storage.Client", side_effect=Exception("auth fail")):
            _flag_diagnosis_remediated(self._results(), gcs_base=self._GCS_BASE)  # must not raise

    def test_correct_blob_path_for_table(self):
        from main import _flag_diagnosis_remediated
        m = {"status": "pending", "run_id": "abc", "table": "tenant_data.customers", "row_count": 5}
        client, bucket, blob = self._mock_gcs(manifest_dict=m)
        with patch("google.cloud.storage.Client", return_value=client):
            _flag_diagnosis_remediated(self._results(table="tenant_data.customers"), gcs_base=self._GCS_BASE)
        client.bucket.assert_called_with("internal-infrab")
        bucket.blob.assert_called_with(
            "quality/diagnosis-findings/customers/_manifest.json"
        )
