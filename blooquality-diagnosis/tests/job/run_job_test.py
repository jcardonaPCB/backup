from unittest.mock import patch

from tests.unit.conftest import postgres_container, etcd_container, setup_test_env
from tests.testinjection import MockAppModule


def test_diagnosis(postgres_container, setup_test_env):
    # setup_test_env sets ETCD_HOST / ETCD_PORT so EtcdService connects to
    # the testcontainer instead of the non-existent default localhost:2379.
    # os._exit is patched so main() doesn't kill the pytest process at the end.
    with (
        patch("main.AppModule", MockAppModule),
        patch("os._exit") as mock_exit,
    ):
        import main
        main.main()
    mock_exit.assert_called_once_with(0)