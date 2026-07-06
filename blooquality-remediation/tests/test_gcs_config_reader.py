"""
Test simplificado para validar parsing de rutas GCS
"""

import os

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import pytest
from datetime import datetime
from unittest.mock import MagicMock, Mock, mock_open, patch
from app.service.gcs_config_provider import GCSConfigProvider


class TestGCSPathParsing:
    """Test: Parseo correcto de diferentes formatos de rutas GCS"""
    
    @patch('app.service.gcs_config_provider.storage.Client')
    def test_gcs_path_parsing(self, mock_storage_client):
        """Test: Tres rutas dummy de GCS se parsean correctamente"""
        
        # Setup mock
        mock_client = Mock()
        mock_bucket = Mock()
        mock_blob = Mock()
        
        # Mock simple JSON response
        mock_blob.download_as_text.return_value = '{"rules": [], "imported": [], "sources": []}'
        mock_bucket.blob.return_value = mock_blob
        mock_client.bucket.return_value = mock_bucket
        mock_storage_client.return_value = mock_client
        
        provider = GCSConfigProvider()
        
        # Test cases: (ruta_gcs, bucket_esperado, blob_esperado)
        test_cases = [
            (
                "gs://blooprod-infra/quality/spark-args/20732641-cb3d-4858-9ec1-bb1cb8cec08b_bloo.json",
                "blooprod-infra",
                "quality/spark-args/20732641-cb3d-4858-9ec1-bb1cb8cec08b_bloo.json"
            ),
            (
                "gs://blooprod-infra/quality/spark-args/d90f4f70-cd3b-4bfd-98f4-1968e68d9082_sandford.json",
                "blooprod-infra",
                "quality/spark-args/d90f4f70-cd3b-4bfd-98f4-1968e68d9082_sandford.json"
            ),

            (
                "gs://blooprod-infra/quality/spark-args/21a4db77-faaf-48e4-910a-e6a5ffd0eb52_sandford.json",
                "blooprod-infra",
                "quality/spark-args/21a4db77-faaf-48e4-910a-e6a5ffd0eb52_sandford.json"
            )
        ]
        
        for gcs_path, expected_bucket, expected_blob in test_cases:
            print(f"\nTesting: {gcs_path}")
            
            # Execute
            config = provider.get_config(gcs_path)
            
            # Assert
            mock_client.bucket.assert_called_with(expected_bucket)
            mock_bucket.blob.assert_called_with(expected_blob)
            
            print(f"  ✓ Bucket: {expected_bucket}")
            print(f"  ✓ Blob:   {expected_blob}")
        
        print("\n✓ All GCS paths parsed correctly")


# ─────────────────────────────────────────────────────────────────────────────
# _export_detailed_log_to_json — GCS upload
# ─────────────────────────────────────────────────────────────────────────────

class TestExportDetailedLogGcsUpload:
    """Tests for the GCS upload block inside _export_detailed_log_to_json."""

    _RUN_ID     = "abc12345-0000-0000-0000-000000000000"
    _GCS_PATH   = "gs://test-bucket/quality/process-output"
    _OUTPUT_FILE = "/tmp/test_output.json"

    def _make_args(self):
        args = MagicMock()
        args.tenant         = "test-tenant"
        args.path           = "/fake/config.json"
        args.source_schema  = "tenant_data"
        args.target_schema  = "bq_results"
        args.sample_fraction = 1.0
        return args

    def _call(self, gcs_output_path=_GCS_PATH, output_file=_OUTPUT_FILE):
        from main import _export_detailed_log_to_json
        now = datetime.now()
        with patch("builtins.open", mock_open()):
            return _export_detailed_log_to_json(
                run_id=self._RUN_ID,
                results=[],
                args=self._make_args(),
                start_time=now,
                end_time=now,
                output_file=output_file,
                gcs_output_path=gcs_output_path,
            )

    def test_uploads_to_correct_bucket(self):
        with patch("google.cloud.storage.Client") as mock_client_cls:
            self._call()
        mock_client_cls.return_value.bucket.assert_called_once_with("test-bucket")

    def test_blob_path_is_prefix_run_id_output(self):
        with patch("google.cloud.storage.Client") as mock_client_cls:
            self._call()
        expected = f"quality/process-output/{self._RUN_ID}_output.json"
        mock_client_cls.return_value.bucket.return_value.blob.assert_called_once_with(expected)

    def test_upload_called_with_correct_file_and_content_type(self):
        with patch("google.cloud.storage.Client") as mock_client_cls:
            self._call(output_file="/tmp/run.json")
        blob = mock_client_cls.return_value.bucket.return_value.blob.return_value
        blob.upload_from_filename.assert_called_once_with("/tmp/run.json", content_type="application/json")

    def test_returns_true_on_success(self):
        with patch("google.cloud.storage.Client"):
            assert self._call() is True

    def test_returns_false_on_upload_error(self):
        with patch("google.cloud.storage.Client") as mock_client_cls:
            blob = mock_client_cls.return_value.bucket.return_value.blob.return_value
            blob.upload_from_filename.side_effect = Exception("network error")
            assert self._call() is False

    def test_returns_false_on_invalid_gcs_scheme(self):
        with patch("google.cloud.storage.Client"):
            assert self._call(gcs_output_path="s3://wrong-bucket/prefix") is False

    def test_no_env_var_fallback_when_path_omitted(self, monkeypatch):
        # OUTPUT_BUCKET resolution now happens in main() via AppSettings, not inside
        # this function — gcs_output_path=None must skip the upload even if the env
        # var happens to be set, since nothing here reads it anymore.
        monkeypatch.setenv("OUTPUT_BUCKET", "gs://env-bucket/env/prefix")
        with patch("google.cloud.storage.Client") as mock_client_cls:
            result = self._call(gcs_output_path=None)
        mock_client_cls.assert_not_called()
        assert result is False

    def test_skips_upload_when_output_bucket_not_set(self, monkeypatch):
        monkeypatch.delenv("OUTPUT_BUCKET", raising=False)
        with patch("google.cloud.storage.Client") as mock_client_cls:
            result = self._call(gcs_output_path=None)
        mock_client_cls.assert_not_called()
        assert result is False

    def test_trailing_slash_in_prefix_is_handled(self):
        with patch("google.cloud.storage.Client") as mock_client_cls:
            self._call(gcs_output_path="gs://test-bucket/quality/process-output/")
        expected = f"quality/process-output/{self._RUN_ID}_output.json"
        mock_client_cls.return_value.bucket.return_value.blob.assert_called_once_with(expected)


if __name__ == "__main__":
    """Ejecutar sin pytest"""
    print("="*80)
    print("GCS PATH PARSING TEST")
    print("="*80)
    
    test = TestGCSPathParsing()
    
    with patch('app.service.gcs_config_provider.storage.Client') as mock_client:
        test.test_gcs_path_parsing(mock_client)
    
    print("\n" + "="*80)
    print("TEST COMPLETED")
    print("="*80)