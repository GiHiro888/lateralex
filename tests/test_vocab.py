import json

from lateralex.vocab import SCHEMAS_DIR, build_registry, enum_values, load_schema


def test_registry_loads_every_schema_file():
    registry = build_registry()
    for f in SCHEMAS_DIR.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        assert registry[data["$id"]] is not None


def test_known_enum_values():
    assert enum_values("severity") == ["Critical", "High", "Medium", "Low"]
    assert enum_values("confidence") == ["high", "mid", "low"]
    assert enum_values("agent_name") == ["plan", "research", "execution"]
    assert enum_values("route_target") == ["plan", "research", "execution", "done", "human"]


def test_no_schema_duplicates_a_vocab_enum_list():
    """Every controlled-vocabulary *list* must live in vocab.json's $defs and be
    $ref'd elsewhere -- never repeated as a literal "enum": [...] in another
    schema file. That makes vocabulary drift structurally impossible instead
    of merely tested for after the fact. Single-value `const` checks (e.g. a
    routing outcome's if/then) are a narrower, accepted exception -- only
    whole enum *lists* are guarded here.
    """
    offenders = []
    for f in SCHEMAS_DIR.glob("*.json"):
        if f.name == "vocab.json":
            continue
        if '"enum"' in f.read_text(encoding="utf-8"):
            offenders.append(f.name)
    assert offenders == [], f"schemas duplicating a vocab enum list: {offenders}"


def test_vocab_schema_itself_is_well_formed():
    vocab = load_schema("vocab.json")
    assert vocab["$id"] == "vocab.json"
    for name, defn in vocab["$defs"].items():
        assert defn["type"] == "string", name
        assert len(defn["enum"]) >= 2, name
