"""Loads schemas/vocab.json and builds the shared jsonschema Registry.

Single place that knows where schemas/ lives and how the $ref graph between
vocab.json / envelope.schema.json / *.output.schema.json resolves. validate.py
and route.py both import this instead of repeating the lookup, so vocabulary
values (severity, confidence, route targets, ...) have exactly one source of
truth -- drift is structurally impossible rather than merely tested for.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from referencing import Registry, Resource

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = REPO_ROOT / "schemas"


def load_schema(name: str) -> dict:
    """Read a schema file from schemas/ by filename (e.g. 'plan.output.schema.json')."""
    path = SCHEMAS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"unknown schema: {name} (looked in {SCHEMAS_DIR})")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def build_registry() -> Registry:
    """A referencing.Registry with every schemas/*.json file loaded by its $id."""
    resources = []
    for f in sorted(SCHEMAS_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        resources.append((data["$id"], Resource.from_contents(data)))
    return Registry().with_resources(resources)


@lru_cache(maxsize=1)
def _vocab_defs() -> dict:
    return load_schema("vocab.json")["$defs"]


def enum_values(def_name: str) -> list[str]:
    """The enum list for a $defs entry in vocab.json, e.g. enum_values('severity')."""
    return list(_vocab_defs()[def_name]["enum"])


AGENT_NAMES = enum_values("agent_name")
ROUTE_TARGETS = enum_values("route_target")
ERROR_CODES = enum_values("error_code")
SEVERITIES = enum_values("severity")
CONFIDENCES = enum_values("confidence")
ROUTING_DECISION_OUTCOMES = enum_values("routing_decision_outcome")
