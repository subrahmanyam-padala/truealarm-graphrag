"""Fixed read-only graph inspection queries for the local TrueAlarm graph."""

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.graph.connection import CONNECTION_ERRORS, Neo4jConnection

QUERIES = {
    "nodes": """MATCH (n:TrueAlarm) RETURN n.entity_type AS label,count(*) AS total
                ORDER BY label""",
    "relationships": """MATCH (:TrueAlarm)-[r]->(:TrueAlarm)
                        RETURN type(r) AS relationship,count(*) AS total ORDER BY relationship""",
    "products": """MATCH (p:TrueAlarm:Product)
                   WHERE ($sku IS NULL OR p.canonical_id=$sku)
                     AND ($category IS NULL OR p.category=$category)
                   RETURN p.category AS category,p.canonical_id AS sku,
                     p.review_required AS review,p.descriptions AS descriptions
                   ORDER BY category,sku""",
    "bases": """MATCH (p:TrueAlarm:Product)-[r:COMPATIBLE_WITH]->(b:Product {category:'SensorBase'})
                WHERE ($sku IS NULL OR p.canonical_id=$sku) AND p.category IN ['SmokeSensor','HeatSensor']
                RETURN p.canonical_id AS sensor,b.canonical_id AS base,r.qualifiers_json AS conditions""",
    "relays": """MATCH (b:TrueAlarm:Product)-[:SUPPORTS_RELAY]->(r:Product {category:'SupervisedRelay'})
                 WHERE $sku IS NULL OR b.canonical_id=$sku
                 RETURN b.canonical_id AS base,r.canonical_id AS relay""",
    "incompatibilities": """MATCH (p:TrueAlarm)-[r:NOT_COMPATIBLE_WITH]->(o)
                        WHERE $sku IS NULL OR p.canonical_id=$sku
                        RETURN p.canonical_id AS subject,o.canonical_id AS excluded,r.page_numbers AS pages""",
    "specs": """MATCH (n:TrueAlarm)-[r:HAS_SPECIFICATION]->(s:Specification)
                 OPTIONAL MATCH (n)-[:INCLUDES_PRODUCT]->(p:Product)
                 WITH n,r,s,collect(p.canonical_id) AS products
                 WHERE $sku IS NULL OR n.canonical_id=$sku OR $sku IN products
                 RETURN n.original_values AS scope,products,s.name AS property,
                 s.original_value AS value,r.qualifiers_json AS conditions,r.page_numbers AS pages""",
    "evidence": """MATCH (f:TrueAlarm:Fact)-[r:SUPPORTED_BY]->(e:Evidence)-[:EXTRACTED_FROM]->(d:Document)
                WHERE ($sku IS NULL OR $sku IN [f.subject,f.object])
                  AND ($fact IS NULL OR f.canonical_id=$fact)
                RETURN f.canonical_id AS fact,f.predicate AS predicate,d.filename AS source,
                e.page_number AS page,e.table_number AS table_number,e.row_index AS row_index,
                r.method AS method,e.text AS excerpt ORDER BY page, row_index""",
    "paths": """MATCH (p:TrueAlarm:Product)-[x:COMPATIBLE_WITH]->(b:Product)
                   -[y:SUPPORTS_RELAY]->(r:Product {category:'SupervisedRelay'})
                WHERE ($sku IS NULL OR p.canonical_id=$sku)
                  AND p.category IN ['HeatSensor','SmokeSensor'] AND x.document_id=y.document_id
                RETURN p.canonical_id AS sensor,b.canonical_id AS base,r.canonical_id AS relay,
                       x.qualifiers_json AS conditions,x.fact_id AS first_fact,y.fact_id AS second_fact""",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", choices=QUERIES, nargs="?", default="nodes")
    parser.add_argument("--sku")
    parser.add_argument("--category")
    parser.add_argument("--fact")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("Use a limit between 1 and 1000")
    connection = Neo4jConnection(get_settings())
    try:
        with connection.session() as session:
            result = session.run(
                QUERIES[args.view] + " LIMIT $limit",
                sku=args.sku,
                category=args.category,
                fact=args.fact,
                limit=args.limit,
            )
            print(json.dumps(result.data(), indent=2, ensure_ascii=False))
    except (*CONNECTION_ERRORS, RuntimeError):
        print(
            "Graph inspection failed. Check connection and database.", file=sys.stderr
        )
        return 1
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
