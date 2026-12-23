import os
from unittest.mock import patch

import pytest
from neo4j.exceptions import AuthError, ServiceUnavailable
from pydantic import SecretStr

from app.config import Settings
from app.graph.connection import Neo4jConnection

DRIVER = "app.graph.connection.GraphDatabase.driver"


def configured() -> Settings:
    return Settings(neo4j_password=SecretStr("mock-only"), neo4j_database="testdb")


def test_probe_uses_configured_database_and_closes_once() -> None:
    with patch(DRIVER) as factory:
        driver = factory.return_value
        session = driver.session.return_value.__enter__.return_value
        session.run.return_value.single.return_value = {"ok": 1}
        connection = Neo4jConnection(configured())
        assert connection.verify_connectivity()
        driver.session.assert_called_once_with(database="testdb")
        driver.session.return_value.__exit__.assert_called_once()
        connection.close()
        connection.close()
        driver.close.assert_called_once()
        assert not connection.verify_connectivity()


@pytest.mark.parametrize("error", [ServiceUnavailable, AuthError, OSError])
def test_probe_failure_is_sanitized_and_recoverable(error, caplog, capsys) -> None:
    with patch(DRIVER) as factory:
        driver = factory.return_value
        session = driver.session.return_value.__enter__.return_value
        session.run.side_effect = error("mock-only")
        connection = Neo4jConnection(configured())
        assert not connection.verify_connectivity()
        assert "mock-only" not in caplog.text + capsys.readouterr().err
        session.run.side_effect = None
        session.run.return_value.single.return_value = {"ok": 1}
        assert connection.verify_connectivity()
        connection.close()
        driver.close.assert_called_once()


def test_initialization_failure_allows_cleanup() -> None:
    with patch(DRIVER, side_effect=ValueError("bad driver configuration")):
        connection = Neo4jConnection(configured())
        assert not connection.verify_connectivity()
        connection.close()


def test_missing_password_avoids_network() -> None:
    with patch(DRIVER) as factory:
        connection = Neo4jConnection(Settings())
        assert not connection.verify_connectivity()
        connection.close()
        factory.assert_not_called()


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_NEO4J_TESTS") != "1", reason="opt-in live test")
def test_live_neo4j() -> None:
    connection = Neo4jConnection(Settings())
    try:
        assert connection.verify_connectivity()
    finally:
        connection.close()
