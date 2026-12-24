"""Conservative rules for TrueAlarm selection charts and technical prose."""

import re

from app.graph.models import (
    EntityType as E,
    EvidenceReference,
    ExtractedEntity,
    ExtractionConflict,
    GraphPlan,
    QualifiedFact,
    RelationshipType as R,
    stable_id,
)
from app.ingestion.models import EvidenceChunk

from .normalizer import (
    CONTROL,
    PROTOCOL,
    SKU,
    clean,
    control,
    protocol,
    sku,
    skus,
    specification,
)


def category(description: str) -> str:
    text = description.casefold()
    for term, label in [
        ("sensor base", "SensorBase"),
        ("supervised relay base", "SensorBase"),
        ("truealarm bases", "SensorBase"),
        ("smoke sensor", "SmokeSensor"),
        ("heat sensor", "HeatSensor"),
        ("unsupervised relay", "UnsupervisedRelay"),
        ("supervised relay", "SupervisedRelay"),
        ("indicator", "RemoteIndicator"),
        ("adapter plate", "Accessory"),
    ]:
        if term in text:
            return label
    return "Unclassified"


class Rules:
    def __init__(self, plan: GraphPlan) -> None:
        self.plan = plan
        self.chunk: EvidenceChunk
        self.disputed = {
            model
            for warning in plan.warnings
            if warning.code == "unconfirmed_example"
            for model in skus(warning.message)
        }

    def entity(
        self, label: E, key: str, raw: str, kind: str = "", description: str = ""
    ) -> str:
        entities = self.plan.entities
        if key not in entities:
            entities[key] = ExtractedEntity(
                entity_type=label,
                canonical_id=key,
                category=kind or label.value,
                original_values=[raw],
                evidence_ids=[self.chunk.evidence_id],
                review_required=key in self.disputed,
            )
        else:
            self.plan.duplicates += 1
        entity = entities[key]
        if entity.entity_type != label:
            raise ValueError("Cross-type identifier collision")
        if entity.category == "Unclassified" and kind:
            entity.category = kind
        for items, value in (
            (entity.original_values, raw),
            (entity.descriptions, description),
            (entity.evidence_ids, self.chunk.evidence_id),
        ):
            if value and clean(value).casefold() not in {
                clean(v).casefold() for v in items
            }:
                items.append(value)
        return key

    def fact(self, subject: str, predicate: R, target: str, **conditions: str) -> None:
        if subject in self.disputed or target in self.disputed:
            return
        ref = EvidenceReference.from_chunk(self.chunk)
        qualifiers = {k: v for k, v in conditions.items() if v}
        key = stable_id("fact", ref.document_id, subject, predicate, target, qualifiers)
        if key not in self.plan.facts:
            self.plan.facts[key] = QualifiedFact(
                canonical_id=key,
                subject=subject,
                predicate=predicate,
                object=target,
                qualifiers=qualifiers,
                references=[ref],
            )
        elif ref not in self.plan.facts[key].references:
            self.plan.facts[key].references.append(ref)

    def config(self, scope: str, *products: str) -> str:
        members = sorted(set(products))
        key = stable_id("cfg", self.chunk.document_id, clean(scope).casefold(), members)
        self.entity(E.CONFIG, key, scope, "Configuration", scope)
        for product in members:
            self.fact(key, R.INCLUDES, product, scope=scope)
            self.fact(product, R.CONFIG, key, scope=scope)
        return key

    def spec(self, owner: str, name: str, value: str, **conditions: str) -> None:
        spec = specification(name, value)
        key = stable_id("spec", spec.name.casefold(), spec.normalized_value)
        self.entity(E.SPEC, key, value, spec.name)
        self.plan.entities[key].specification = spec
        self.fact(owner, R.SPEC, key, **conditions)

    def certify(self, subject: str, label: str, **conditions: str) -> None:
        key = self.entity(E.CERT, clean(label).upper(), label)
        self.fact(subject, R.CERT, key, **conditions)

    def connect_protocol(self, subject: str, raw: str, **conditions: str) -> None:
        key = self.entity(E.PROTOCOL, protocol(raw), raw)
        self.fact(subject, R.PROTOCOL, key, **conditions)

    def controller(self, raw: str) -> str:
        return self.entity(E.CONTROL, control(raw), raw)

    def extract(self) -> None:
        for chunk in self.plan.chunks:
            self.chunk = chunk
            for match in SKU.finditer(clean(chunk.text)):
                self.entity(E.PRODUCT, sku(match[0]), match[0], "Unclassified")
            if chunk.table_number:
                self.table(
                    chunk.metadata["values"],
                    chunk.metadata["title"],
                    chunk.metadata["notes"],
                )
            else:
                self.narrative(chunk.text)
        for disputed in sorted(self.disputed):
            product = self.plan.entities.get(disputed)
            if not product:
                continue
            candidates = [
                key
                for key, entity in self.plan.entities.items()
                if entity.entity_type == E.PRODUCT
                and entity.category == product.category
                and len(key) == len(disputed)
                and key not in self.disputed
                and sum(a != b for a, b in zip(key, disputed)) == 1
            ]
            ids = [disputed, *sorted(candidates)]
            self.plan.conflicts.append(
                ExtractionConflict(
                    reason="Unconfirmed example and similar catalog identifiers. Review separately.",
                    identifiers=ids,
                    evidence_ids=sorted(
                        {e for k in ids for e in self.plan.entities[k].evidence_ids}
                    ),
                )
            )

    def table(self, values: dict[str, str], title: str, notes: list[str]) -> None:
        if "SKU" in values:
            self.selection(values, notes)
        elif "Fixed Temp. Setting" in values:
            setting = values["Fixed Temp. Setting"]
            scope = self.config(f"{title} at {setting}")
            for header, value in values.items():
                if header != "Fixed Temp. Setting":
                    self.spec(
                        scope, header, value, setting=setting, note=" ".join(notes)
                    )
        elif "Rating" in values and "Specification" in values:
            name, value = values["Specification"], values["Rating"]
            members = skus(title)
            note = " ".join(notes)
            if "unsupervised relay" in title.lower() and len(members) >= 2:
                for base in members[1:]:
                    owner = self.config("Unsupervised relay", base, members[0])
                    self.spec(owner, name, value, context=title, note=note)
            elif "supervised remote relay" in title.lower() and len(members) == 2:
                owner = self.config("Supervised relay", *members)
                self.spec(owner, name, value, context=title, note=note)
            else:
                scope = name if skus(name) or "temperature" in name.lower() else title
                owner = self.config(scope, *skus(name))
                self.spec(owner, name, value, context=scope, note=note)
                for match in PROTOCOL.finditer(value):
                    self.connect_protocol(owner, match[0], condition=value)

    def selection(self, values: dict[str, str], notes: list[str]) -> None:
        desc = values.get("Description", values.get("Product", ""))
        kind = category(desc)
        options = values.get("Compatibility", "")
        for source in skus(values["SKU"].split("Note:")[0]):
            self.entity(E.PRODUCT, source, source, kind, desc)
            if source in self.disputed:
                continue
            for field in ("Color", "Mounting requirements"):
                if field in values:
                    self.spec(source, field, values[field])
            for neg in re.finditer(
                r"not compatible with (?:the )?(\d{4} CDT)", values["SKU"], re.I
            ):
                self.fact(source, R.INCOMPATIBLE, self.controller(neg[1]))
            for note in notes:
                self.restriction(source, note)
                if "NEMA 1 rated" in note:
                    self.certify(source, "NEMA 1", scope=note)
            if options == "No options":
                self.spec(source, "Options", options)
            if re.search(r"\b(?:not|incompatible|except)\b", options, re.I):
                continue
            for target in skus(options):
                if kind == "SensorBase":
                    clause = next(
                        part for part in options.split(" or ") if target in skus(part)
                    )
                    predicate = R.RELAY if "relay" in clause.lower() else R.ACCESSORY
                    self.fact(
                        source,
                        predicate,
                        target,
                        options=options if " or " in options else "",
                    )
                else:
                    self.fact(
                        source,
                        R.COMPATIBLE,
                        target,
                        restriction=" ".join(
                            n for n in notes if "only compatible" in n.lower()
                        ),
                    )
                    if kind in ("RemoteIndicator", "Accessory"):
                        self.fact(target, R.ACCESSORY, source)

    def restriction(self, source: str, note: str) -> None:
        if source not in skus(note) or "only compatible with" not in note.lower():
            return
        protocol_match = PROTOCOL.search(note)
        if not protocol_match:
            return
        network = protocol(protocol_match[0])
        owner = self.config(note, source)
        self.connect_protocol(owner, protocol_match[0], restriction=note)
        self.connect_protocol(source, protocol_match[0], restriction=note)
        for panel in CONTROL.findall(note):
            self.fact(
                owner,
                R.COMPATIBLE,
                self.controller(panel),
                protocol=network,
                restriction=note,
            )

    def narrative(self, text: str) -> None:
        if "series fire alarm control units" in text:
            owner = self.config("TrueAlarm analog sensing")
            feature = ""
            for line in text.splitlines():
                if line.lower().endswith("features"):
                    feature = line
                if "two-wire communications" in line:
                    for token in PROTOCOL.findall(line):
                        self.connect_protocol(owner, token, condition=line)
                if line.startswith("•") and "FACUs" in line:
                    for panel in re.findall(r"\b\d{4}(?:ES|U)?\b(?! TrueAlarm)", line):
                        self.fact(
                            owner, R.COMPATIBLE, self.controller(panel), condition=line
                        )
                    for panel in CONTROL.findall(line):
                        if "CDT" in panel:
                            self.fact(
                                owner,
                                R.COMPATIBLE,
                                self.controller(panel),
                                condition=line,
                            )
                if line.startswith("• Listed to "):
                    scope = self.config(feature)
                    for standard in line.removeprefix("• Listed to ").split(" and "):
                        self.certify(scope, standard, condition=line)
        if "CSFM Listed" in text:
            owner = self.config("TrueAlarm analog sensing")
            for name in re.findall(r"\b(?:ULC?|CSFM|FM)\b", text):
                self.certify(owner, name, condition=text)
        for match in re.finditer(
            r"(\d{4}-\d{4}) sensor provides an additional ([^.\n]+) set point", text
        ):
            self.spec(
                match[1],
                "Additional set point",
                match[2],
                condition="fixed temperature",
            )
        for match in re.finditer(
            r"sensors transmit [^.]*?every (\w+ seconds?)", text, re.I
        ):
            self.spec(
                self.config("Sensor data transmission"),
                "Transmission interval",
                match[1],
            )
        if "not compatible with" in text.lower():
            for line in text.splitlines():
                pair = skus(line)
                if (
                    len(pair) != 2
                    or "wire sensor base" not in line
                    or "relay," not in line
                ):
                    continue
                base, relay = pair
                for control_name in CONTROL.findall(text.splitlines()[0]):
                    self.fact(base, R.INCOMPATIBLE, self.controller(control_name))
                self.fact(base, R.RELAY, relay)
                owner = self.config("Supervised relay", base, relay)
                self.spec(
                    owner,
                    "Separate power",
                    line.split("relay,", 1)[1].strip(),
                    context=line,
                )
        products = skus(text)
        if len(products) == 1 and text.startswith(products[0]):
            for match in re.finditer(
                r"((?:non-)?power limited rating) of ([^.\n]+(?:\.\d+[^.\n]*)?)",
                text,
                re.I,
            ):
                self.spec(products[0], match[1], match[2], context=text.splitlines()[0])
            for match in re.finditer(
                r"Standard sensitivity is ([^.\n]*(?:\.\d+[^.\n]*)+)", text
            ):
                self.spec(products[0], "Standard sensitivity", match[1])
