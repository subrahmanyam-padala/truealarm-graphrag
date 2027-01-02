# TrueAlarm graph schema

## Identity and storage

Each node carries `TrueAlarm`, one domain label, a matching `entity_type` and
a stable `canonical_id`. A uniqueness constraint on `TrueAlarm.canonical_id`
protects all nine types. Collisions across types fail the build. Secondary
indexes cover `category`, `document_id`, `property_name` and `predicate`.
The project uses a dedicated local database. All writes target the TrueAlarm
namespace and leave unrelated records alone.

| Label | Identity | Important properties |
| --- | --- | --- |
| Document | Content digest with `doc_` prefix | filename, SHA-256, title, revision, page count, warnings and conflicts |
| Evidence | Ingestion evidence ID | document ID, source file, page, section, optional table and row, text, metadata and boxes |
| Product | Normalized SKU, including any suffix | category, original values, descriptions, review flag |
| ControlUnit | Model or CDT designation | original values |
| Protocol | Canonical protocol name | original spellings |
| Specification | Digest of property name and normalized value | property name, original value, normalized text, numbers and units |
| Configuration | Digest of document, scope and sorted participating SKUs | original scope, membership edges |
| Certification | Uppercase standard or listing name | original values |
| Fact | Digest of document, directed triple and sorted qualifiers | predicate, subject and object IDs, validation status, evidence IDs, pages, methods, qualifiers and full references |

`original_values` and `descriptions` preserve source wording. Whitespace and
case variations are deduplicated. NFC Unicode normalization and hyphen folding
keep the printed SKU suffix intact. `IND` and `-IND` are never dropped.
Protocol spelling variants such as ID Net and MAPNET 2 are recognized.
Numeric values and matching units are stored as parallel lists in textual
order. The source expression remains authoritative for ranges, tolerances,
fractions and compound units. There is no automatic unit conversion.

The V2 migration adds embedding, embedding_model, embedding_revision, embedding_dimensions, embedding_input_version, embedding_input_hash and embedding_hash to existing Evidence nodes. The [native vector index](NEO4J_VECTOR_INDEX.md) covers the embedding property. IDs, source text, qualifications and relationships remain intact.

## Directed relationships

Every edge has a deterministic `relationship_id` and `document_id`.
The first nine types below are technical assertions. Each has a corresponding
Fact, a `fact_id`, one or more evidence IDs, pages, extraction methods,
`qualifiers_json` and a verified status. Multiple independent contexts may
legitimately connect the same endpoints. Each distinct context has its own
fact. Structural links express attribution or membership in a statement.

| Type | From | To | Interpretation |
| --- | --- | --- | --- |
| COMPATIBLE_WITH | Product or Configuration | Product or ControlUnit | Explicit selection or qualified panel support |
| NOT_COMPATIBLE_WITH | Product or Configuration | ControlUnit or Product | Explicit negative statement |
| SUPPORTS_RELAY | Product, sensor base | Product, supervised or unsupervised relay | Documented relay option |
| USES_PROTOCOL | Product, Configuration or ControlUnit | Protocol | Named protocol, including any restriction |
| HAS_SPECIFICATION | Product or Configuration | Specification | Value for that precise subject and scope |
| HAS_ACCESSORY | Product | Product | Documented option |
| HAS_CERTIFICATION | Product or Configuration | Certification | Listing, rating or standard at its printed scope |
| HAS_CONFIGURATION | Product | Configuration | Participation in the qualified scope |
| INCLUDES_PRODUCT | Configuration | Product | One participating product per link |
| HAS_SUBJECT | Fact | Product, Configuration or ControlUnit | Exactly one subject |
| HAS_OBJECT | Fact | Product, ControlUnit, Protocol, Specification, Configuration or Certification | Exactly one object |
| SUPPORTED_BY | Fact | Evidence | At least one. The method is recorded per source. |
| EXTRACTED_FROM | Fact or Evidence | Document | Exactly one originating document |
| MENTIONED_IN | Domain entity | Evidence | Source occurrence or supporting context, including disputed mentions |

A Fact's `references_json` preserves source filename, evidence ID, page,
optional table and row, original evidence text and method for each supporting
record. Boxes remain on Evidence. JSON strings carry nested data that Neo4j
cannot store as native property maps. Missing edges mean unknown. A path does
not establish transitive compatibility. Inspect both edge conditions before
using a multi-hop result.

## Qualification and review

- A sensor-specific temperature range belongs to a Configuration containing
  the named product. Storage, UL-listed operating limits and the general
  operating context have distinct subjects. The reporting interval is scoped
  to the sensor transmission context.
- A supervised base and relay share a configuration. The alternative
  unsupervised requirements have separate configurations for each listed
  base. Power statements are scoped to these combinations.
- The high-temperature model's restricted protocol retains the full note on
  the product-to-protocol and sensor-to-base relationships. A separate
  configuration holds the permitted panel links. No additional exclusions
  are deduced from that list.
- The unconfirmed mounting example remains a separate review-only product.
  Its occurrence can be inspected through MENTIONED_IN. Similar identifiers
  remain separate and the Document records the unresolved discrepancy.
- Rules extract the structured records. An optional Gemini pass classifies
  and describes products and proposes narrative assertions. Only matching
  evidence, subject, predicate and object in the rule-derived fact set can
  add model corroboration. Unconfirmed proposals and rejections are retained
  in the private report. Model prose cannot create a verified edge.

## Build workflow

Run the commands in the [README](../README.md). The builder verifies artifact
hashes, row coverage, evidence identity and source coordinates. It reconstructs
the trusted rule set, validates all endpoint types, and creates a projection
before opening a database session. Static schema statements run separately.
One managed transaction uses parameterized batches of up to 250 records and
MERGE. All interpolated labels and types come from enums. Before commit, it
reads the selected nodes and compares relationship IDs, endpoints and types
with the projection. Unexpected relationships for the same document cause a
rollback. No graph deletion or schema migration is automatic.

The scope is the supplied datasheet and its ingestion format. Different
layouts or changing an extraction policy for an already built document may
require a reviewed migration. Use one writer per document. Model-only claims
need human review. Image-only labels, the sparse last page and the printed
identifier discrepancy retain the ingestion warnings.

## Neo4j Browser examples

Open [Neo4j Browser](http://127.0.0.1:7475/browser/) and set the SKU parameter
with `:param sku => '4098-9734'`. Substitute a base SKU for relay and exclusion
queries. The CLI offers equivalent views without arbitrary Cypher input.

### Products grouped by category and lookup by SKU

```cypher
MATCH (p:TrueAlarm:Product)
RETURN p.category, collect(p.canonical_id) AS models ORDER BY p.category
```

```cypher
MATCH (p:TrueAlarm:Product {canonical_id:$sku}) RETURN p
```

### Explicit base selections

```cypher
MATCH (s:TrueAlarm:Product {canonical_id:$sku})-[r:COMPATIBLE_WITH]->(b:Product {category:'SensorBase'})
RETURN b.canonical_id, r.qualifiers_json, r.fact_id
```

### Supervised relays and explicit exclusions

```cypher
MATCH (b:TrueAlarm:Product {canonical_id:$sku})-[:SUPPORTS_RELAY]->(r:Product {category:'SupervisedRelay'})
RETURN b,r
```

```cypher
MATCH p=(:TrueAlarm:Product {canonical_id:$sku})-[:NOT_COMPATIBLE_WITH]->(:ControlUnit)
RETURN p
```

### Qualified values and participating products

```cypher
MATCH (:TrueAlarm:Product {canonical_id:$sku})-[:HAS_CONFIGURATION]->(c:Configuration)
MATCH (c)-[r:HAS_SPECIFICATION]->(s:Specification)
MATCH (c)-[:INCLUDES_PRODUCT]->(member:Product)
RETURN c.original_values,collect(member.canonical_id),s.name,s.original_value,r.qualifiers_json
```

### From a technical edge to the original evidence

```cypher
MATCH (:TrueAlarm:Product {canonical_id:$sku})-[r:COMPATIBLE_WITH]->(:Product)
MATCH (f:TrueAlarm:Fact {canonical_id:r.fact_id})-[:SUPPORTED_BY]->(e:Evidence)
      -[:EXTRACTED_FROM]->(d:Document)
RETURN d.filename,d.revision,e.page_number,e.table_number,e.row_index,e.text,r.qualifiers_json
```

### Sensor to base to supervised relay

```cypher
MATCH path=(s:TrueAlarm:Product {canonical_id:$sku})-[x:COMPATIBLE_WITH]->(b:Product)
      -[y:SUPPORTS_RELAY]->(r:Product {category:'SupervisedRelay'})
WHERE x.document_id=y.document_id
RETURN path,x.qualifiers_json,y.qualifiers_json
```
