"""Check the indexed eight-object region task against source and real geometry."""
import json
from pathlib import Path
import subprocess

from ..shared.geometry import diagram_checks, relation_test
from ..shared.results import make_test, summarize


REQUIRED = {"U": "Set", "A": "Set", "B": "Set", "C": "Set", **{f"p_{i}": "Point" for i in range(4)}}
MEMBERSHIP = {"p_0": {"A"}, "p_1": {"A", "B"}, "p_2": {"B", "C"}, "p_3": {"C"}}
RELATIONSHIPS = [
    ("Subset", "A", "U"), ("Subset", "B", "U"), ("Subset", "C", "U"),
    ("Intersecting", "A", "B"), ("Intersecting", "B", "C"), ("Disjoint", "A", "C"),
    *(("In", point, "U") for point in MEMBERSHIP),
    *(("In" if group in groups else "NotIn", point, group)
      for point, groups in MEMBERSHIP.items() for group in ("A", "B", "C")),
]


def _predicate_set(items):
    if not isinstance(items, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("name"), str)
        or not isinstance(item.get("args"), list) or len(item["args"]) != 2
        or not all(isinstance(arg, str) for arg in item["args"])
        for item in items
    ):
        return None
    return {(item["name"], tuple(item["args"])) for item in items}


def _source_evidence(source, platform):
    # Source is data for the trusted compiler, never executable JavaScript.
    # These bounds also contain attempted enormous index expansions.
    if not isinstance(source, str) or not source.strip() or len(source) > 100000:
        return {"ok": False, "error": "Provide the compiled Substance source."}
    root = Path(platform).resolve() if platform else Path(__file__).resolve().parents[2] / "crowdsource-code-platform"
    try:
        completed = subprocess.run(
            ["node", "--max-old-space-size=128", str(Path(__file__).with_name("source_evidence.mjs"))],
            input=json.dumps({"source": source, "platform": str(root)}),
            text=True, capture_output=True, timeout=10, check=False,
        )
        if completed.returncode or len(completed.stdout) > 4000000:
            return {"ok": False, "error": "The bounded Substance parser could not finish."}
        return json.loads(completed.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"ok": False, "error": "The bounded Substance parser could not finish."}


def check(result, task_id, *, source=None, platform=None):
    compiled = isinstance(result, dict) and result.get("ok") is True
    evidence = result.get("evidence", {}) if compiled else {}
    predicates = _predicate_set(evidence.get("predicates")) if isinstance(evidence, dict) else None
    valid = (isinstance(evidence, dict) and predicates is not None
             and all(isinstance(evidence.get(key), dict) for key in ("objects", "labels", "shapes")))
    tests = [make_test("compiled", "Successful diagram compilation", compiled and valid,
                       "Run a valid Substance program using the supplied Domain and Style.")]
    if not valid:
        return summarize(task_id, tests)

    # Visual containment alone is insufficient: each requested In/NotIn must
    # also be explicitly stated in the compiled predicate evidence.
    tests.extend(diagram_checks(result, task_id, REQUIRED, RELATIONSHIPS)["tests"])
    tests.append(make_test("object-set", "Exactly the eight requested objects", evidence["objects"] == REQUIRED,
                           "Declare U, A, B, C and p_0 through p_3 with the requested types."))
    tests.append(make_test("visible-labels", "Nonempty labels", all(
        isinstance(evidence["labels"].get(name), str) and evidence["labels"][name].strip()
        for name in REQUIRED
    ), "Give all eight objects nonempty labels."))

    # Check extra facts too: required facts cannot mask a contradictory extra.
    # The shared relation helper applies numerical layout tolerances.
    supported = {"Subset", "In", "NotIn", "Disjoint", "Intersecting"}
    consistent = all(name in supported and first in REQUIRED and second in REQUIRED
                     and relation_test(name, first, second, True, predicates, evidence["shapes"])["passed"]
                     for name, (first, second) in predicates)
    tests.append(make_test("consistent-relations", "All declared relationships agree with the geometry", consistent,
                           "Remove contradictory or incorrect additional relationships."))

    parsed = _source_evidence(source, platform)
    # Match source to compiled facts before accepting syntax evidence. Parser
    # locations distinguish real expanded rules from comments or dead code.
    source_matches = (parsed.get("ok") is True and parsed.get("objects") == evidence["objects"]
                      and _predicate_set(parsed.get("predicates")) == predicates)
    indexed = parsed.get("indexed", []) if source_matches else []
    wanted_points = set(MEMBERSHIP)
    indexed_points = {name for rule in indexed if rule.get("objectType") == "Point" for name in rule.get("names", [])}
    # Symmetric predicates are equivalent in either argument order, including
    # when they are the required relationships generated by a where rule.
    def normalized(fact):
        name, args = fact
        return name, tuple(sorted(args)) if name in {"Disjoint", "Intersecting"} else args

    required_predicates = {normalized((name, (first, second))) for name, first, second in RELATIONSHIPS}

    def generated(rule):
        return {normalized(fact) for fact in (_predicate_set(rule.get("predicates", [])) or set())} & required_predicates

    repeated = any(rule.get("type") == "ApplyPredicate" and len(generated(rule)) >= 2 for rule in indexed)
    where = any(rule.get("hasWhere") and (generated(rule) or set(rule.get("names", [])) & wanted_points)
                for rule in indexed)
    tests.extend([
        make_test("source-evidence", "Source matches the compiled diagram", source_matches,
                  parsed.get("error", "Pass the exact compiled source alongside its rendering evidence.")),
        make_test("indexed-points", "Indexed declaration creates all four points", indexed_points == wanted_points,
                  "Use indexed point declarations that expand to p_0 through p_3."),
        make_test("indexed-relations", "Indexed predicates express repeated relationships", repeated,
                  "Use indexed predicate statements for repeated required relationships."),
        make_test("where", "A where condition contributes required objects or relationships", bool(where),
                  "Use a where condition on an indexed statement that contributes to the diagram."),
    ])
    return summarize(task_id, tests)
