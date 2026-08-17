"""What kind of company this is. Deterministic, never asks a model.

The thing a person checks before applying, right after "is this my kind of role": is this
my kind of company. Someone who has spent four years in B2B and B2C SaaS is a weaker fit
for a fintech than the skill list alone suggests, and a stronger fit for another SaaS than
any word count will show.

Read SYMMETRICALLY. `read()` is run over the job ad and over the user's own work chunks,
by the same code, for the same reason claims are extracted the same way on both sides: a
job scored against a standard the user's own history could not meet is not a score.

This is a preference, never a door. Nothing here rejects a job. It moves 15 points.

ponytail: twelve hand written domains and a regex each. The ceiling is that a company
outside the table reads as no domain at all, and the factor goes unavailable rather than
wrong. Upgrade path is a longer table, not a classifier: the moment a model decides this,
the ranking stops being explainable.
"""
from __future__ import annotations

import re

# Order is not precedence. A company can be several of these at once, and usually is:
# a B2B SaaS payments company is both b2b-saas and fintech, and saying so is the point.
DOMAINS: dict[str, str] = {
    # Not `crm` or `erp` on their own. A company that SELLS a CRM is B2B SaaS. A company
    # whose salespeople USE one is any company at all, and the words look identical in an
    # ad. Reading "Salesforce CRM discipline" on a Director of Sales posting as "this is a
    # B2B SaaS company" gave a wrong-family job most of a matching company score.
    "b2b-saas": r"\bb2b\b|\bsaas\b|enterprise software|business software|"
                r"crm (?:platform|product|software)|erp (?:platform|product|software)|"
                r"sales (?:tool|platform)|developer tool|api (?:platform|company)|"
                r"workflow (?:tool|software)|productivity (?:tool|software)",
    "b2c-consumer": r"\bb2c\b|consumer (?:app|internet|product|tech)|\bd2c\b|"
                    r"direct[- ]to[- ]consumer|social (?:app|network)|dating app|"
                    r"content (?:app|platform)|streaming",
    "fintech": r"\bfintech\b|payments?\b|\bupi\b|neobank|\bbanking\b|lending|\bloans?\b|"
               r"insurance|\binsurtech\b|wealth (?:tech|management)|trading platform|"
               r"\bbroker(?:age)?\b|credit card|\bkyc\b|\bledger\b|\bnbfc\b",
    "healthtech": r"\bhealth ?tech\b|healthcare|\bmedtech\b|clinical|patient|hospital|"
                  r"telemedicine|pharma|diagnostics|wellness app",
    "edtech": r"\bed ?tech\b|\be-?learning\b|online (?:course|education|learning)|"
              r"\btutoring\b|student learning|upskilling|test prep",
    "ecommerce": r"\be-?commerce\b|online (?:store|retail|shopping)|\bretail tech\b|"
                 r"\bd2c brand\b|\bcheckout\b|shopping app|\bcatalog(?:ue)?\b",
    "marketplace": r"\bmarketplace\b|two[- ]sided|buyers and sellers|\baggregator\b|"
                   r"booking platform|listings platform|gig platform",
    "gaming": r"\bgaming\b|\bgame ?dev\b|mobile games?|\besports\b|game studio|"
              r"real money gaming|\bfantasy sports\b",
    "logistics": r"\blogistics\b|supply chain|\bfreight\b|last[- ]mile|\bwarehous(?:e|ing)\b|"
                 r"\bdelivery (?:platform|fleet)\b|\bfulfilment\b|\bfulfillment\b|"
                 r"\bmobility\b|ride[- ]hailing",
    "deeptech": r"\bdeep ?tech\b|semiconductor|\brobotics\b|\bspace ?tech\b|quantum|"
                r"\bbiotech\b|\bcleantech\b|climate tech|\bev\b tech|battery tech",
    "services-agency": r"\bconsult(?:ing|ancy)\b|\bagency\b|\bstaffing\b|system integrator|"
                       r"\bit services\b|\boutsourc(?:ing|ed)\b|managed services|"
                       r"\bclient projects?\b",
    "hardware": r"\bhardware\b|\bdevices?\b|\biot\b|embedded systems|manufacturing|"
                r"\belectronics\b|\bsensors?\b",
}

_COMPILED = {name: re.compile(pattern, re.I) for name, pattern in DOMAINS.items()}

LABELS: dict[str, str] = {
    "b2b-saas": "B2B SaaS",
    "b2c-consumer": "B2C consumer",
    "fintech": "fintech",
    "healthtech": "health tech",
    "edtech": "ed tech",
    "ecommerce": "ecommerce",
    "marketplace": "marketplace",
    "gaming": "gaming",
    "logistics": "logistics",
    "deeptech": "deep tech",
    "services-agency": "services and agency",
    "hardware": "hardware",
}


def read(text: str) -> list[str]:
    """Every domain named in this text. Empty means the text did not say, which is a
    different thing from saying none."""
    t = text or ""
    if not t.strip():
        return []
    return [name for name, rx in _COMPILED.items() if rx.search(t)]


def label(name: str) -> str:
    return LABELS.get(name, name)


def labels(names: list[str]) -> str:
    return ", ".join(label(n) for n in names)


def parse_list(text: str) -> list[str]:
    """What the user typed on the Profile screen, back into domain keys. Their words are
    matched against the same table, so "B2B SaaS" and "b2b-saas" both land."""
    out: list[str] = []
    for part in re.split(r"[·,]", text or ""):
        part = part.strip()
        if not part:
            continue
        key = part.lower().replace(" ", "-")
        if key in DOMAINS:
            out.append(key)
            continue
        for name in read(part):
            if name not in out:
                out.append(name)
    # Order kept as typed, duplicates dropped.
    seen: set[str] = set()
    return [d for d in out if not (d in seen or seen.add(d))]
