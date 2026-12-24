from unittest.mock import MagicMock
import pytest

from app.graph.repository import GraphRepository, Projection, _write
from tests.graph_fixtures import example


def test_projection_ids_and_endpoints() -> None:
    p = Projection(example())
    assert p.nodes == Projection(example()).nodes
    assert p.edges == Projection(example()).edges
    assert {e["type"] for e in p.edges.values()} >= {
        "HAS_SUBJECT",
        "HAS_OBJECT",
        "SUPPORTED_BY",
        "EXTRACTED_FROM",
        "HAS_SPECIFICATION",
    }
    assert all(
        e["source"] in p.nodes and e["target"] in p.nodes for e in p.edges.values()
    )


def test_transaction_failure_propagates() -> None:
    connection = MagicMock()
    session = connection.session.return_value.__enter__.return_value
    session.execute_write.side_effect = RuntimeError("rollback")
    with pytest.raises(RuntimeError, match="rollback"):
        GraphRepository(connection).save(Projection(example()))
    session.execute_write.assert_called_once()
    connection.session.return_value.__exit__.assert_called_once()


def test_unmatched_write_rejected_inside_transaction() -> None:
    tx = MagicMock()
    tx.run.return_value.single.return_value = {"count": 0}
    with pytest.raises(RuntimeError, match="Unexpected number"):
        _write(tx, Projection(example()))
    query = tx.run.call_args.args[0]
    assert "UNWIND $rows" in query and "MERGE" in query and "doc_fixture" not in query
