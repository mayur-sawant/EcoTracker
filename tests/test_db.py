from unittest.mock import patch

from ecotracker.db import make_engine


def test_sqlite_cloud_does_not_use_local_sqlite_connection_options():
    database_url = "sqlitecloud://example.sqlite.cloud:8860/ecotracker.sqlite?apikey=test"
    expected_engine = object()

    with patch("ecotracker.db.create_engine", return_value=expected_engine) as create_engine:
        engine = make_engine(database_url)

    assert engine is expected_engine
    create_engine.assert_called_once_with(
        database_url,
        connect_args={},
        pool_pre_ping=True,
    )
