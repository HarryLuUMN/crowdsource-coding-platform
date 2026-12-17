"""Check the indexed eight-object region task against source and real geometry."""
import json
from pathlib import Path
import subprocess

from ..shared.geometry import relation_test
from ..shared.results import make_test, summarize


REQUIRED = {"U": "Set", "A": "Set", "B": "Set", "C": "Set", **{f"p_{i}": "Point" for i in range(4)}}
MEMBERSHIP = {"p_0": {"A"}, "p_1": {"A", "B"}, "p_2": {"B", "C"}, "p_3": {"C"}}
CLUB_RELATIONS = [
    ("Subset", "A", "U"), ("Subset", "B", "U"), ("Subset", "C", "U"),
    ("Intersecting", "A", "B"), ("Intersecting", "B", "C"), ("Disjoint", "A", "C"),
]
STUDENT_RELATIONS = [
    ("In" if group in groups else "NotIn", point, group)
    for point, groups in MEMBERSHIP.items() for group in ("A", "B", "C")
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
    tests = [make_test("compiled", "Your diagram runs without errors.", compiled and valid,
                       "Fix the error and run your diagram again.")]
    if not valid:
        return summarize(task_id, tests)

    groups = {"U": "school", "A": "Art Club", "B": "Music Club", "C": "Science Club"}
    shapes = evidence["shapes"]
    objects = evidence["objects"]
    present = {name for name, kind in REQUIRED.items() if objects.get(name) == kind and name in shapes}
    students = MEMBERSHIP.keys() & present
    for name, group in groups.items():
        tests.append(make_test(f"circle-{name}", f"A circle represents the {group} ({name}).",
                               name in present,
                               f"Create a set named {name} for the {group}."))
    tests.append(make_test("students", "Four dots represent the four students.",
                           students == MEMBERSHIP.keys(),
                           "Draw a dot for each student from p_0 through p_3."))
    for key, names, label in (("circle-labels", groups, "Each circle has a visible label."),
                              ("student-labels", MEMBERSHIP, "Each student has a visible label.")):
        available = [name for name in names if name in present]
        if not available:
            continue
        missing = [name for name in available if not isinstance(evidence["labels"].get(name), str)
                   or not evidence["labels"][name].strip()]
        tests.append(make_test(key, label, not missing, f"Add a visible label for {', '.join(missing)}."))

    # The club rules require both a stated relationship and a matching drawing.
    for name, a, b in CLUB_RELATIONS:
        if a not in present or b not in present:
            continue
        relation = relation_test(name, a, b, True, predicates, shapes)
        if name == "Subset":
            label = f"The {groups[a]} circle is completely inside the school circle."
            hint = f"Place the {groups[a]} circle completely inside the school circle."
        elif name == "Intersecting":
            label = f"The {groups[a]} and {groups[b]} circles partially overlap."
            hint = f"Make the {groups[a]} and {groups[b]} circles overlap without either enclosing the other."
        else:
            label = "The Art Club and Science Club circles do not overlap."
            hint = "Keep the Art Club and Science Club circles separate."
        tests.append(make_test(relation["id"], label, relation["passed"], hint))

    # Test the drawing independently of the statements about club membership.
    # A correctly placed dot can still be missing an explicit membership rule.
    def drawn(name, a, b):
        return relation_test(name, a, b, True, {(name, (a, b))}, shapes)["passed"]

    clubs = present & {"A", "B", "C"}
    if len(clubs) >= 2:
        nested = any(drawn("Subset", a, b) for a in clubs for b in clubs if a != b)
        tests.append(make_test("no-nesting", "No club circle is completely inside another club circle.",
                               not nested, "Move the club circles so none completely surrounds another."))
    if "U" in present and students:
        outside = [p for p in sorted(students) if not relation_test("In", p, "U", True, predicates, shapes)["passed"]]
        tests.append(make_test("students-in-school", "All four students are inside the school circle.",
                               not outside, f"Place {', '.join(outside)} inside the school circle."))

    missing = {"In": [], "NotIn": []}
    for name, point, club in STUDENT_RELATIONS:
        if point not in students or club not in clubs:
            continue
        position = "inside" if name == "In" else "outside"
        tests.append(make_test(f"{name}-{point}-{club}", f"Student {point} is {position} the {groups[club]} circle.",
                               drawn(name, point, club), f"Place {point} {position} the {groups[club]} circle."))
        if (name, (point, club)) not in predicates:
            missing[name].append(f"{point} {position} the {groups[club]} circle")
    if clubs and students:
        tests.extend([
            make_test("membership-in", "Your program states which clubs each student belongs to.", not missing["In"],
                      f"Include statements placing {', '.join(missing['In'])}."),
            make_test("membership-out", "Your program states which clubs each student does not belong to.", not missing["NotIn"],
                      f"Include statements placing {', '.join(missing['NotIn'])}."),
        ])

    if objects.keys() - REQUIRED.keys():
        tests.append(make_test("object-set", "Only the requested circles and dots appear.", False,
                               "Keep only the school, the three clubs, and the four students."))
    if not students:
        return summarize(task_id, tests)

    parsed = _source_evidence(source, platform)
    # Match source to compiled facts before accepting syntax evidence. Parser
    # locations distinguish real expanded rules from comments or dead code.
    source_matches = (parsed.get("ok") is True and parsed.get("objects") == evidence["objects"]
                      and _predicate_set(parsed.get("predicates")) == predicates)
    indexed = parsed.get("indexed", []) if source_matches else []
    wanted_points = set(MEMBERSHIP)
    indexed_points = {name for rule in indexed if rule.get("objectType") == "Point" for name in rule.get("names", [])}

    # Partial overlap and separation can be written in either order.
    def normalized(fact):
        name, args = fact
        return name, tuple(sorted(args)) if name in {"Disjoint", "Intersecting"} else args

    memberships = {(name, (p, c)) for name, p, c in STUDENT_RELATIONS}
    memberships.update(("In", (p, "U")) for p in MEMBERSHIP)
    required_predicates = memberships | {normalized((name, (a, b))) for name, a, b in CLUB_RELATIONS}

    # Required relationships have their own placement checks above. Inspect
    # extra statements for contradictions without reporting failures twice.
    extras = {normalized(fact) for fact in predicates} - required_predicates
    consistent = all(name not in {"In", "NotIn"} and drawn(name, a, b)
                     for name, (a, b) in extras)
    tests.append(make_test("consistent-relations", "Your program contains no conflicting statements about club memberships.",
                           consistent, "Remove statements that conflict with the club or student memberships."))

    def generated(rule):
        return (_predicate_set(rule.get("predicates", [])) or set()) & memberships

    repeated = any(rule.get("type") == "ApplyPredicate" and len(generated(rule)) >= 2 for rule in indexed)
    where = any(rule.get("hasWhere") and (generated(rule) or set(rule.get("names", [])) & wanted_points)
                for rule in indexed)
    if not source_matches:
        tests.append(make_test("source-evidence", "Your program matches the diagram.", False,
                               "Run the current program again before submitting."))
    else:
        tests.extend([
            make_test("indexed-points", "You use indexed statements to create the four students.",
                      indexed_points == wanted_points, "Use indexed statements to create p_0 through p_3."),
            make_test("indexed-relations", "You use indexed statements to describe repeated membership patterns.",
                      repeated, "Use an indexed statement to describe more than one membership."),
            make_test("where", "You use a where condition to select the intended students.", bool(where),
                      "Use a where condition in an indexed statement that selects students for the diagram."),
        ])
    return summarize(task_id, tests)
