"""Check the school diagram, one visible relationship at a time."""

import json
from pathlib import Path
import subprocess

from ..shared.results import make_test, summarize
from .evidence import Diagram, predicate_set, valid_evidence
from .source_evidence import read_objects, read_predicates, read_indexed_rules


CLUBS = {
    "A": "Art", "B": "Music", "C": "Science", "D": "Drama",
    "E": "Robotics", "F": "Chess",
}
STUDENTS = {
    "student_0": {"A", "B"},
    "student_1": {"B", "C"},
    "student_2": {"C", "D"},
    "student_3": {"D", "A"},
    "student_4": set(),
    "student_5": {"C", "E"},
    "student_6": {"C"},
    "student_7": {"A", "B", "F"},
    "student_8": {"B", "C", "F"},
    "student_9": {"C", "D", "F"},
    "student_10": {"D", "A", "F"},
    "student_11": {"F"},
}
OVERLAPS = ["AB", "BC", "CD", "DA", "FA", "FB", "FC", "FD"]
# Robotics lies inside Science, so it cannot overlap Art either.
SEPARATE = ["AC", "BD", "EA", "EB", "ED", "EF"]


def inspect_source(source, platform):
    """Ask Penrose to expand the participant's original statements."""
    if not isinstance(source, str) or not source.strip() or len(source) > 100000:
        return None
    script = Path(__file__).with_name("source_evidence.cjs")
    root = Path(platform or Path(__file__).resolve().parents[2])
    try:
        child = subprocess.run(
            ["node", "--max-old-space-size=128", str(script)],
            input=json.dumps({"source": source, "platform": str(root)}),
            text=True, capture_output=True, timeout=10, check=False,
        )
        if child.returncode or len(child.stdout) > 4_000_000:
            return None
        data = json.loads(child.stdout)
        if not data.get("ok"):
            return None
        statements = data["statements"]
        return {
            "objects": read_objects(data["objects"]),
            "predicates": predicate_set(read_predicates(statements)),
            "rules": read_indexed_rules(data["original"], statements),
        }
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None


def check_compiled(result):
    """Your diagram runs without errors."""
    # Read the compiler status before inspecting any drawing.
    passed = False
    if isinstance(result, dict) and result.get("ok") is True:
        passed = valid_evidence(result.get("evidence"))
    return make_test("compiled", check_compiled.__doc__, passed, "Check the Penrose error.")


def check_objects(diagram):
    """Only the school, the six clubs and the twelve students appear."""
    # Missing circles and dots are checked separately below.
    for name in diagram.objects:
        if name != "U" and name not in CLUBS and name not in STUDENTS:
            return make_test("object-set", check_objects.__doc__, False, f"Remove {name}.")
    return make_test("object-set", check_objects.__doc__, True, "")


def check_circle(diagram, name):
    """Inside it, draw six smaller circles representing the Art Club (A), Music Club (B), Science Club (C), Drama Club (D), Robotics Club (E) and Chess Club (F)."""
    # Test each club separately to identify the missing circle.
    passed = False
    if diagram.objects.get(name) == "Set" and name in diagram.shapes:
        passed = True
    label = f"A circle represents the {CLUBS[name]} Club ({name})."
    return make_test(f"circle-{name}", label, passed, f"Draw a circle for {name}.")


def check_school(diagram):
    """Draw a large circle representing all students in the school (U)."""
    # Compare sizes through the separate containment checks.
    passed = False
    if diagram.objects.get("U") == "Set" and "U" in diagram.shapes:
        passed = True
    return make_test("circle-U", check_school.__doc__, passed, "Draw the school circle U.")


def check_dot(diagram, student):
    """Add the following twelve labeled dots that each represent a student."""
    # Test the declaration and the rendered dot for one name.
    passed = False
    if diagram.objects.get(student) == "Point" and student in diagram.shapes:
        passed = True
    return make_test(f"dot-{student}", f"A dot represents {student}.", passed, f"Draw {student}.")


def check_label(diagram, name):
    """Make sure all circles and dots are clearly labeled."""
    # A label containing only blank spaces does not identify the object.
    text = diagram.labels.get(name)
    passed = False
    if isinstance(text, str) and text.strip():
        passed = True
    return make_test(f"label-{name}", f"{name} has a visible label.", passed, f"Label {name}.")


def check_inside_school(diagram, name):
    """All twelve dots should be inside the school circle."""
    # Require even the farthest edge of this dot or club to fit inside U.
    relation = "In" if name in STUDENTS else "Subset"
    passed = diagram.draws(relation, name, "U")
    return make_test(f"{relation}-{name}-U", f"{name} is inside the school circle.", passed,
                     f"Place {name} completely inside U.")


def check_overlap(diagram, first, second):
    """The circles in each pair should partially overlap."""
    # The distance must be less than the radii's sum but greater than their difference.
    passed = diagram.draws("Intersecting", first, second)
    label = f"{CLUBS[first]} and {CLUBS[second]} partially overlap."
    return make_test(f"Intersecting-{first}-{second}", label, passed, label)


def check_separation(diagram, first, second):
    """Circles for clubs that share no students should remain separate."""
    # Neither circle may extend across the other circle's edge.
    passed = diagram.draws("Disjoint", first, second)
    label = f"{CLUBS[first]} and {CLUBS[second]} stay separate."
    return make_test(f"Disjoint-{first}-{second}", label, passed, label)


def check_robotics(diagram):
    """Every Robotics Club student is in the Science Club, but not every Science Club student is in the Robotics Club."""
    # Robotics is a proper subset, so coincident circles cannot pass.
    passed = False
    if diagram.draws("Subset", "E", "C") and not diagram.draws("Subset", "C", "E"):
        passed = True
    return make_test("Subset-E-C", check_robotics.__doc__, passed, "Place E completely inside C.")


def check_membership(diagram, student, club):
    """Place each dot inside the circles of all the clubs that student belongs to and outside all the others."""
    # Check one pair at a time. The indexed source is checked independently.
    if club in STUDENTS[student]:
        relation = "In"
        position = "inside"
    else:
        relation = "NotIn"
        position = "outside"
    passed = diagram.draws(relation, student, club)
    label = f"{student} is {position} the {CLUBS[club]} Club circle."
    return make_test(f"{relation}-{student}-{club}", label, passed, label)


def check_consistency(diagram):
    """Your program contains no conflicting relationships."""
    # Do not accept a contradictory statement just because the solver drew the right region.
    for relation, (first, second) in diagram.predicates:
        if not diagram.draws(relation, first, second):
            return make_test("consistent-relations", check_consistency.__doc__, False,
                             f"Check {relation}({first}, {second}).")
    return make_test("consistent-relations", check_consistency.__doc__, True, "")


def check_indexed_memberships(diagram, parsed):
    """Use indexed statements with where conditions to describe repeated membership patterns."""
    # Match the expanded source to the rendered submission. A comment, a declaration
    # or a condition that produces no repeated memberships cannot satisfy this check.
    passed = False
    if parsed and parsed["objects"] == diagram.objects and parsed["predicates"] == diagram.predicates:
        for rule in parsed["rules"]:
            if not rule["hasWhere"]:
                continue
            students = set()
            for fact in rule["predicates"]:
                student, club = fact["args"]
                if student not in STUDENTS or club not in CLUBS:
                    continue
                expected = "In" if club in STUDENTS[student] else "NotIn"
                if fact["name"] == expected:
                    students.add(student)
            if len(students) >= 2:
                passed = True
                break
    return make_test("where", check_indexed_memberships.__doc__, passed,
                     "Use a where condition to describe a shared club membership pattern.")


def check(result, task_id, *, source=None, platform=None):
    tests = [check_compiled(result)]
    if not tests[0]["passed"]:
        return summarize(task_id, tests)
    diagram = Diagram(result["evidence"])
    tests.append(check_objects(diagram))
    tests.append(check_school(diagram))
    for club in CLUBS:
        tests.append(check_circle(diagram, club))
    for student in STUDENTS:
        tests.append(check_dot(diagram, student))
    for name in ["U", *CLUBS, *STUDENTS]:
        tests.append(check_label(diagram, name))
        if name != "U":
            tests.append(check_inside_school(diagram, name))
    for first, second in OVERLAPS:
        tests.append(check_overlap(diagram, first, second))
    for first, second in SEPARATE:
        tests.append(check_separation(diagram, first, second))
    tests.append(check_robotics(diagram))
    for student in STUDENTS:
        for club in CLUBS:
            tests.append(check_membership(diagram, student, club))
    tests.append(check_consistency(diagram))
    parsed = inspect_source(source, platform)
    tests.append(check_indexed_memberships(diagram, parsed))
    return summarize(task_id, tests)
