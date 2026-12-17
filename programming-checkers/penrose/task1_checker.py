"""Check named nested sets using declarations and the rendered geometry."""
from ..shared.geometry import relation_test
from ..shared.results import make_test, summarize


def check(result, task_id, *, source=None, platform=None):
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
    tests = [make_test("compiled", "Your diagram runs without errors.", compiled and valid,
                       "Fix the error and run your diagram again.")]
    if not valid:
        return summarize(task_id, tests)

    groups = {"A": "classroom", "B": "grade", "C": "school"}
    circles = {name for name in groups if evidence["objects"].get(name) == "Set" and name in evidence["shapes"]}
    for name, group in groups.items():
        tests.append(make_test(f"circle-{name}", f"A circle represents the {group} ({name}).",
                               name in circles,
                               f"Create a set named {name} for the {group}."))
    for name, group in groups.items():
        if name not in circles:
            continue
        label = evidence["labels"].get(name)
        tests.append(make_test(f"label-{name}", f"The {group} circle is labeled {name}.",
                               isinstance(label, str) and label.strip() == name,
                               f"Label the {group} circle {name}."))

    # Require both the stated relationship and the actual nesting, even if
    # a missing third circle leaves only one pair available to check.
    predicates = {(item["name"], tuple(item["args"])) for item in evidence["predicates"]}
    required = {("Subset", ("A", "B")), ("Subset", ("B", "C"))}
    for inner, outer in (("A", "B"), ("B", "C")):
        if inner not in circles or outer not in circles:
            continue
        relation = relation_test("Subset", inner, outer, True, predicates, evidence["shapes"])
        tests.append(make_test(relation["id"],
                               f"The {groups[inner]} circle ({inner}) is completely inside the {groups[outer]} circle ({outer}).",
                               relation["passed"], f"Place circle {inner} completely inside circle {outer}."))

    if evidence["objects"].keys() - groups.keys():
        tests.append(make_test("object-set", "Only the three requested groups appear.", False,
                               "Keep just the classroom, grade, and school circles."))
    if any(not relation_test(name, a, b, True, predicates, evidence["shapes"])["passed"]
           for name, (a, b) in predicates - required):
        tests.append(make_test("consistent-relations", "The circles fit together as described.", False,
                               "Remove any statements that conflict with the classroom, grade, and school arrangement."))
    return summarize(task_id, tests)
