"""Reviewed revision-31 anchors. Short stable identifiers keep source exports private.

Each row gives the question, reviewed evidence, expected technical assertions,
and assessment tags. One group separated by / represents one required edge or
qualification. Space-separated references in a group are alternatives.
"""

QUESTIONS = [
    (
        "Which sensor has an additional 190°F set point?",
        "cfd410788b",
        "9eaf8d985a",
        "qualified dev",
    ),
    (
        "What protocol and control units support 4098-9734?",
        "25f768b959",
        "27238e500a 6000ce4716 54efc5fdd1 6b9cfde50a",
        "qualified dev",
    ),
    (
        "Which supervised relay is supported by 4098-9791?",
        "9ae9707b67 cfdcf1f1cf 9310658c02",
        "6d86cc1218",
        "qualified dev",
    ),
    (
        "Which supervised relay does 4098-9780 support?",
        "9ae9707b67 1cea05a1de 221c3a6dca",
        "0670a079b2",
        "qualified dev",
    ),
    (
        "Is 4098-9791 compatible with the 2120 CDT?",
        "9ae9707b67 cfdcf1f1cf 2f10618dc2",
        "0e0f996473",
        "qualified",
    ),
    ("What is the general humidity range?", "54cf82c78c", "8229a8abc4", "dev"),
    ("How frequently do sensors transmit data?", "51459aade5", "ddae9d4054", "dev"),
    (
        "Which supervised relays are connected through compatible bases for 4098-9734?",
        "25f768b959/9ae9707b67 cfdcf1f1cf/9ae9707b67 1cea05a1de",
        "18a0857f85 6d86cc1218 dac9863c8c 0670a079b2",
        "multihop qualified dev",
    ),
    (
        "What is the difference between the documented power requirements of the two supervised relay configurations?",
        "9ae9707b67/a26b4c1f1d/90ebdbf58c",
        "98863de475 21bfa39755 1ac881d289 92d6c2b8fd",
        "qualified dev",
    ),
    ("What is the price of 4098-9714?", "", "", "unsupported"),
    ("What is 4098-9774?", "8acb91554f", "b66256e58b", "lookup"),
    ("What is 4098-9714-IND?", "263f646439", "03cc4283fd", "lookup"),
    (
        "What is the mounting example 2098-9739?",
        "671fb96927 9310658c02",
        "",
        "ambiguous dev",
    ),
    (
        "What is the permitted operating temperature with the 4098-9733 sensor?",
        "0fe2684d79",
        "c883a3fc95",
        "qualified",
    ),
    (
        "What is the operating temperature for smoke sensor 4098-9714?",
        "6f6da890ad",
        "dcfeb4f1dc",
        "qualified",
    ),
    (
        "What is the UL listed operating temperature range?",
        "4e22392ea3",
        "71821b3547",
        "qualified dev",
    ),
    (
        "What supervisory current is specified for 4098-9791 with 2098-9737?",
        "6a863c0cba",
        "580ae78636",
        "qualified",
    ),
    (
        "What alarm current applies to the supervised 4098-9791 and 2098-9737 pair?",
        "9b4656bbde",
        "14fecc9912",
        "qualified",
    ),
    (
        "How is the 4098-9780 base with 4098-9860 powered?",
        "90ebdbf58c 9ae9707b67",
        "92d6c2b8fd 21bfa39755",
        "qualified",
    ),
    (
        "Which NEMA rating applies to the 2098-9808 indicator?",
        "02f4caba17",
        "72771dd542",
        "qualified",
    ),
    (
        "What is the standard sensitivity of 4098-9714?",
        "57079910d5",
        "a738205269",
        "qualified",
    ),
    (
        "What are the UL and ULC spacing limits at 155°F?",
        "cdbe5ef7ce",
        "c62c591965",
        "qualified",
    ),
    (
        "Which terminals are used for communications connections?",
        "eabdc861bf",
        "793fca760a",
        "spec",
    ),
    (
        "What is the remote LED alarm indicator current?",
        "d12a98c906",
        "42484b39a6",
        "spec",
    ),
    (
        "Which supervised relay is reachable via base 4098-9780 from sensor 4098-9734?",
        "25f768b959/9ae9707b67 1cea05a1de",
        "dac9863c8c 0670a079b2",
        "multihop qualified",
    ),
    ("What is the color of 4098-9789IND?", "9e673d4f5c", "ff10eac3fc", "lookup"),
    ("What is the shipping weight of 4098-9733?", "", "", "unsupported"),
    ("What is 9999-1111?", "", "", "unsupported"),
    (
        "What is the alarm current for unsupervised relay 4098-9822?",
        "e5c60d6ebf",
        "9475e02f71 f35935dafd c18eed536b",
        "qualified dev",
    ),
    (
        "Which standards are heat sensors listed to?",
        "06992fa85d",
        "fb187f9e33 809daf7678",
        "qualified",
    ),
]


def expand(engine):
    def resolve(prefix, keys):
        matches = [k for k in keys if k.split("_", 1)[1].startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(
                "Evaluation requires the reviewed document and graph revision"
            )
        return matches[0]

    cases = []
    for number, (question, evidence, facts, tags) in enumerate(QUESTIONS, 1):
        groups = [
            [resolve(prefix, engine.chunks) for prefix in group.split()]
            for group in evidence.split("/")
            if group
        ]
        refs = sorted(set(k for group in groups for k in group))
        target = [resolve(prefix, engine.graph.facts) for prefix in facts.split()]
        if any(
            not set(engine.graph.facts[k].evidence_ids).intersection(refs)
            for k in target
        ):
            raise ValueError(
                f"Gold fact does not cite reviewed evidence in question {number}"
            )
        cases.append(
            dict(
                number=number,
                query=question,
                evidence_ids=refs,
                groups=groups,
                pages={k: engine.chunks[k].page_number for k in refs},
                fact_ids=target,
                tags=tags.split(),
            )
        )
    return cases
