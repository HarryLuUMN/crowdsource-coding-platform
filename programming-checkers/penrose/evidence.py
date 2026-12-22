"""Shared access to Penrose's declarations, expanded statements and drawing."""
import math


# Allow half a drawing unit of rounding at circle boundaries.
TOLERANCE = 0.5


def predicate_set(items):
    if not isinstance(items, list):
        return None

    facts = set()
    for item in items:
        if not isinstance(item, dict):
            return None
        if not isinstance(item.get("name"), str):
            return None

        args = item.get("args")
        if not isinstance(args, list) or len(args) != 2:
            return None
        for argument in args:
            if not isinstance(argument, str):
                return None

        fact = (item["name"], (args[0], args[1]))
        facts.add(fact)
    return facts


def valid_evidence(evidence):
    if not isinstance(evidence, dict):
        return False

    for key in ("objects", "labels", "shapes"):
        if not isinstance(evidence.get(key), dict):
            return False

    predicates = predicate_set(evidence.get("predicates"))
    if predicates is None:
        return False
    return True


class Diagram:
    def __init__(self, evidence):
        self.objects = evidence["objects"]
        self.labels = evidence["labels"]
        self.shapes = evidence["shapes"]
        self.predicates = predicate_set(evidence["predicates"])

    def measure(self, first, second):
        """Read the distance between centers, then the two radii in argument order."""
        try:
            first_shape = self.shapes[first]
            second_shape = self.shapes[second]
            distance = math.dist(first_shape["center"], second_shape["center"])
            first_radius = first_shape["radius"]
            second_radius = second_shape["radius"]
            if not math.isfinite(distance):
                return None
            for radius in (first_radius, second_radius):
                if not math.isfinite(radius) or radius <= 0:
                    return None
        except (KeyError, TypeError, ValueError):
            return None
        return distance, first_radius, second_radius

    def draws(self, relation, first, second):
        """Check extra statements the participant added beyond the required ones."""
        measurements = self.measure(first, second)
        if measurements is None:
            return False

        distance, first_radius, second_radius = measurements
        if relation in ("Subset", "In"):
            farthest_edge = distance + first_radius
            if farthest_edge <= second_radius + TOLERANCE:
                return True

        if relation in ("Disjoint", "NotIn"):
            minimum_distance = first_radius + second_radius - TOLERANCE
            if distance >= minimum_distance:
                return True

        if relation == "Intersecting":
            nesting_limit = abs(first_radius - second_radius) + TOLERANCE
            separation_limit = first_radius + second_radius - TOLERANCE
            if distance > nesting_limit and distance < separation_limit:
                return True

        return False
