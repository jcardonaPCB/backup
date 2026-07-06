"""
Test to validate Spark connection to Cloud SQL using IAM authentication
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from app.service.spark import SparkService
from app.config.settings import AppSettings, CLIArgs
from app.config.database_config import DatabaseConfig


@pytest.fixture(autouse=True)
def clean_env():
    """Ensure DB_IAM_USER is cleaned up before and after each test"""
    # Clean before test
    if 'DB_IAM_USER' in os.environ:
        del os.environ['DB_IAM_USER']

    yield

    # Clean after test
    if 'DB_IAM_USER' in os.environ:
        del os.environ['DB_IAM_USER']


class TestSparkCloudConnection:
    """Test: Spark connection to Cloud SQL with IAM authentication"""

    @patch('app.service.spark.SparkSession')
    def test_spark_connection_with_iam_auth(self, mock_spark_session):
        """Test: Spark service correctly configures Cloud SQL IAM authentication from DB_IAM_USER env variable"""

        # Set environment variable
        test_iam_user = "bloospark@blooprod.iam.gserviceaccount.com"
        os.environ['DB_IAM_USER'] = test_iam_user

        # Setup mock Spark session
        mock_spark = MagicMock()
        mock_builder = MagicMock()
        mock_builder.appName.return_value = mock_builder
        mock_builder.config.return_value = mock_builder
        mock_builder.getOrCreate.return_value = mock_spark
        mock_spark_session.builder = mock_builder

        # Setup mock database config provider (Cloud SQL without user/password)
        mock_db_config_provider = Mock()
        mock_db_config = DatabaseConfig(
            host="project:region:instance",  # Cloud SQL instance connection name
            port=5432,
            name="test_db",
            user=None,  # No user - triggers IAM auth
            password=None  # No password - triggers IAM auth
        )
        mock_db_config_provider.get_db_config.return_value = mock_db_config

        # Setup CLI args
        cli_args = CLIArgs(
            path="test_path",
            tenant="test_tenant"
        )

        # Create settings with DB_IAM_USER
        settings = AppSettings(
            etcd_host="localhost",
            DB_IAM_USER=test_iam_user
        )

        # Execute: Create SparkService
        spark_service = SparkService(
            db_config_provider=mock_db_config_provider,
            cli=cli_args,
            settings=settings
        )

        # Assert: Spark session was created with correct packages
        mock_builder.appName.assert_called_once_with("BlooqualityDiagnosis")

        # Verify JDBC URL is configured for Cloud SQL with IAM auth
        jdbc_url = spark_service._SparkService__jdbc_url
        assert "jdbc:postgresql://google/" in jdbc_url
        assert f"cloudSqlInstance={mock_db_config.host}" in jdbc_url
        assert "socketFactory=com.google.cloud.sql.postgres.SocketFactory" in jdbc_url
        assert "enableIamAuth=true" in jdbc_url

        # Verify DB properties use the IAM user
        db_props = spark_service._SparkService__db_properties
        assert db_props["user"] == test_iam_user
        assert db_props["driver"] == "org.postgresql.Driver"
        assert "password" not in db_props  # IAM auth doesn't use password

        print(f"✓ JDBC URL correctly configured for Cloud SQL")
        print(f"✓ IAM user set to: {test_iam_user}")
        print(f"✓ Cloud SQL instance: {mock_db_config.host}")

    @patch.dict(os.environ, {'DB_IAM_USER': 'bloospark@blooprod.iam.gserviceaccount.com', 'ETCD_HOST': 'localhost'})
    @patch('app.service.spark.SparkSession')
    def test_spark_connection_reads_from_environment(self, mock_spark_session):
        """Test: AppSettings correctly reads DB_IAM_USER from environment variables (production scenario)"""

        # Setup mock Spark session
        mock_spark = MagicMock()
        mock_builder = MagicMock()
        mock_builder.appName.return_value = mock_builder
        mock_builder.config.return_value = mock_builder
        mock_builder.getOrCreate.return_value = mock_spark
        mock_spark_session.builder = mock_builder

        # Setup mock database config provider (Cloud SQL without user/password)
        mock_db_config_provider = Mock()
        mock_db_config = DatabaseConfig(
            host="project:region:instance",
            port=5432,
            name="test_db",
            user=None,
            password=None
        )
        mock_db_config_provider.get_db_config.return_value = mock_db_config

        # Setup CLI args
        cli_args = CLIArgs(
            path="test_path",
            tenant="test_tenant"
        )

        # Create settings WITHOUT passing DB_IAM_USER directly (like in production)
        # This tests that AppSettings reads from environment variables
        settings = AppSettings()

        # Verify settings read the environment variable
        assert settings.DB_IAM_USER == 'bloospark@blooprod.iam.gserviceaccount.com'
        assert settings.etcd_host == 'localhost'
        print(f"✓ AppSettings correctly read DB_IAM_USER from environment: {settings.DB_IAM_USER}")

        # Execute: Create SparkService
        spark_service = SparkService(
            db_config_provider=mock_db_config_provider,
            cli=cli_args,
            settings=settings
        )

        # Verify DB properties use the IAM user from environment
        db_props = spark_service._SparkService__db_properties
        assert db_props["user"] == 'bloospark@blooprod.iam.gserviceaccount.com'
        print("✓ SparkService correctly uses DB_IAM_USER from environment")

    @patch.dict(os.environ, {'DB_IAM_USER': '', 'ETCD_HOST': 'localhost'}, clear=False)
    @patch('app.service.spark.SparkSession')
    def test_spark_connection_fails_without_iam_user(self, mock_spark_session):
        """Test: Spark service raises error when DB_IAM_USER is not set for Cloud SQL"""

        # Setup mock Spark session
        mock_spark = MagicMock()
        mock_builder = MagicMock()
        mock_builder.appName.return_value = mock_builder
        mock_builder.config.return_value = mock_builder
        mock_builder.getOrCreate.return_value = mock_spark
        mock_spark_session.builder = mock_builder

        # Setup mock database config provider (Cloud SQL without user/password)
        mock_db_config_provider = Mock()
        mock_db_config = DatabaseConfig(
            host="project:region:instance",
            port=5432,
            name="test_db",
            user=None,
            password=None
        )
        mock_db_config_provider.get_db_config.return_value = mock_db_config

        # Setup CLI args
        cli_args = CLIArgs(
            path="test_path",
            tenant="test_tenant"
        )

        # Create settings WITHOUT DB_IAM_USER (will be empty string from patched environment)
        settings = AppSettings()

        # Execute & Assert: Should raise ValueError
        with pytest.raises(ValueError) as exc_info:
            SparkService(
                db_config_provider=mock_db_config_provider,
                cli=cli_args,
                settings=settings
            )

        assert "DB_IAM_USER is not configured" in str(exc_info.value)
        print("✓ Correctly raises error when DB_IAM_USER is not set")


if __name__ == "__main__":
    """Run without pytest"""
    print("="*80)
    print("SPARK CLOUD SQL CONNECTION TEST")
    print("="*80)

    test = TestSparkCloudConnection()

    with patch('app.service.spark.SparkSession') as mock_spark:
        print("\nTest 1: Valid IAM authentication (direct)")
        print("-"*80)
        test.test_spark_connection_with_iam_auth(mock_spark)

        print("\n\nTest 2: Read from environment variables (production scenario)")
        print("-"*80)
        with patch.dict(os.environ, {'DB_IAM_USER': 'bloospark@blooprod.iam.gserviceaccount.com', 'ETCD_HOST': 'localhost'}):
            test.test_spark_connection_reads_from_environment(mock_spark)

        print("\n\nTest 3: Missing DB_IAM_USER variable")
        print("-"*80)
        test.test_spark_connection_fails_without_iam_user(mock_spark)

    print("\n" + "="*80)
    print("ALL TESTS COMPLETED")
    print("="*80)
