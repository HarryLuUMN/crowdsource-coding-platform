"""Check named nested sets using declarations and the rendered geometry."""
from ..shared.geometry import diagram_checks, relation_test
from ..shared.results import make_test, summarize


def check(result, task_id, *, source=None, platform=None):
    # Source alone cannot prove that labels and relationships actually rendered.
    compiled = isinstance(result, dict) and result.get("ok") is True
    evidence = result.get("evidence", {}) if compiled else {}
    valid = (
        isinstance(evidence, dict)
        and all(isinstance(evidence.get(key), dict) for key in ("objects", "labels", "shapes"))
        and isinstance(evidence.get("predicates"), list)
        and all(isinstance(item, dict) and isinstance(item.get("name"), str)
                and isinstance(item.get("args"), list) and len(item["args"]) == 2
                and all(isinstance(arg, str) for arg in item["args"])
                for item in evidence.get("predicates", []))
    )
    required = {"A": "Set", "B": "Set", "C": "Set"}
    relationships = [("Subset", "A", "B"), ("Subset", "B", "C")]
    tests = [make_test("compiled", "Successful diagram compilation", compiled and valid,
                       "Run a valid Substance program using the supplied Domain and Style.")]
    if not valid:
        return summarize(task_id, tests)

    # Require explicit predicates and matching circles. The shared geometry
    # helper tolerates 0.5 units of numerical layout noise.
    tests.extend(diagram_checks(result, task_id, required, relationships)["tests"])
    tests.append(make_test("object-set", "Exactly the three requested sets", evidence["objects"] == required,
                           "Declare only the requested sets A, B, and C."))
    tests.append(make_test("visible-labels", "Nonempty labels", all(
        isinstance(evidence["labels"].get(name), str) and evidence["labels"][name].strip()
        for name in required
    ), "Give A, B, and C nonempty labels."))
    # Additional declarations must not contradict the requested nesting.
    predicates = {(item["name"], tuple(item["args"])) for item in evidence["predicates"]}
    consistent = all(name in {"Subset", "In", "NotIn", "Disjoint", "Intersecting"}
                     and first in required and second in required
                     and relation_test(name, first, second, True, predicates, evidence["shapes"])["passed"]
                     for name, (first, second) in predicates)
    tests.append(make_test("consistent-relations", "All declared relationships agree with the geometry", consistent,
                           "Remove additional relationships that contradict the nesting."))
    return summarize(task_id, tests)
