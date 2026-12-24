"""One thread-safe driver per API worker, with short-lived probe sessions."""

import logging

from neo4j import Driver, GraphDatabase, Query, Session
from neo4j.exceptions import DriverError, Neo4jError

from app.config import Settings

logger = logging.getLogger(__name__)
CONNECTION_ERRORS = (DriverError, Neo4jError, OSError, ValueError)


class Neo4jConnection:
    def __init__(self, settings: Settings) -> None:
        self._database = settings.neo4j_database
        self._driver: Driver | None = None
        password = settings.neo4j_password.get_secret_value()
        if not password or password == "replace_with_local_password":
            logger.warning("Neo4j password is not configured")
            return

        try:
            self._driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_username, password),
                connection_timeout=2.0,
                connection_acquisition_timeout=3.0,
                max_transaction_retry_time=0.0,
            )
        except CONNECTION_ERRORS:
            logger.error("Neo4j driver initialization failed")

    def verify_connectivity(self) -> bool:
        if self._driver is None:
            return False
        try:
            # Exercise authentication and access to the actual configured database.
            with self._driver.session(database=self._database) as session:
                record = session.run(Query("RETURN 1 AS ok", timeout=6)).single()
                return record is not None and record["ok"] == 1
        except CONNECTION_ERRORS:
            logger.warning("Neo4j connectivity check failed")
            return False

    def close(self) -> None:
        driver, self._driver = self._driver, None
        if driver is not None:
            try:
                driver.close()
            except CONNECTION_ERRORS:
                logger.warning("Neo4j driver shutdown failed")

    def session(self) -> Session:
        """Open a short-lived session on the configured database."""
        if self._driver is None:
            raise RuntimeError("Neo4j driver is unavailable")
        return self._driver.session(database=self._database)
