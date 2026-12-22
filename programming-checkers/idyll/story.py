"""Read the article once, then record what the reader sees at each scroll position."""

from itertools import combinations
import math
import re

from .runtime import render_story


CATEGORIES = ["Books", "Games", "Music"]
STAGES = ["Overview", "Focus", "Threshold"]
EMPTY_MESSAGE = "No sales exceed the threshold."


def component_name(node):
    name = node.get("name", "")
    name = name.lower().replace("-", "")
    return name


def heading_text(node):
    if node["type"] == "textnode":
        return node["value"]
    text = ""
    for child in node.get("children", []):
        text += heading_text(child)
    return text


def has_heading(step, expected):
    # Accept both "Overview" and "1. Overview", including formatted text.
    for child in step.get("children", []):
        if component_name(child) not in ("h1", "h2", "h3", "h4", "h5", "h6"):
            continue
        text = heading_text(child).strip()
        title = re.sub(r"^\d+\s*\.\s*", "", text)
        if title.lower() == expected.lower():
            return True
    return False


def same_rows(actual, expected):
    # Compare the three sales fields. Order can differ, but duplicates count.
    if len(actual) != len(expected):
        return False

    actual_sales = []
    for row in actual:
        actual_sales.append((row["month"], row["category"], row["sales"]))

    expected_sales = []
    for row in expected:
        expected_sales.append((row["month"], row["category"], row["sales"]))

    actual_sales.sort()
    expected_sales.sort()
    if actual_sales != expected_sales:
        return False
    return True


class Story:
    """The article's structure and the values seen before using the controls."""

    def __init__(self, ast, platform, data=None):
        self.ast = ast
        self.platform = platform
        initial = render_story(ast, [{}], platform, data)[0]
        self.initial = initial
        self.variables = initial["variables"]
        self.step_numbers = initial["steps"]
        self.nodes = {}
        self.parents = {}
        self.scrollers = []
        self.steps = []
        self.panels = []
        self.charts = []
        self.read_components(ast, [])

        self.selectors = []
        self.sliders = []
        for item in initial["visible"]:
            if item["name"] == "select":
                self.selectors.append(item)
            if item["name"] == "range":
                self.sliders.append(item)

        self.scroller_id = None
        self.panel_id = None
        self.stage_variable = None
        self.category_variable = None
        self.target_variable = None
        if self.scrollers:
            self.scroller_id = self.scrollers[0]["id"]
            self.stage_variable = self.binding(self.scroller_id, "step")
        if self.panels:
            self.panel_id = self.panels[0]["id"]
        if self.selectors:
            self.category_variable = self.binding(self.selectors[0]["id"], "value")
        if self.sliders:
            self.target_variable = self.binding(self.sliders[0]["id"], "value")

    def read_components(self, node, parents):
        # Include even hidden components so we can spot duplicate charts and sections.
        if node["type"] == "component":
            self.nodes[node["id"]] = node
            self.parents[node["id"]] = parents
            name = component_name(node)
            if name == "scroller":
                self.scrollers.append(node)
            elif name == "step":
                self.steps.append(node)
            elif name == "pinned":
                self.panels.append(node)
            elif name == "chart":
                self.charts.append(node)

        for child in node.get("children", []):
            self.read_components(child, parents + [node["id"]])

    def binding(self, node_id, field):
        # Only a named, writable variable can store a reader's choice.
        node = self.nodes[node_id]
        properties = node.get("properties", {})
        field_value = properties.get(field, {})
        if field_value.get("type") != "variable":
            return None
        name = field_value.get("value")
        if name not in self.variables:
            return None
        return name


class View:
    """One visit to one section, with the reader's choices and the displayed results."""

    def __init__(self, story, shown, stage, visit, category, target, selected, qualifying):
        self.stage = stage
        self.visit = visit
        self.categories = category
        self.target = target
        self.selected = selected
        self.qualifying = qualifying
        months = set()
        for row in qualifying:
            months.add(row["month"])
        self.month_count = len(months)

        self.current_stage = stage
        self.scroller_count = 0
        self.panel_count = 0
        self.steps = []
        self.selectors = []
        self.sliders = []
        self.chart = None
        self.stage_labels = []
        self.display_ids = []
        self.numbers = {}

        self.section_displays = set()
        self.first_pinned_item = None
        threshold_id = story.steps[2]["id"]
        for item in shown["visible"]:
            name = item["name"]
            in_panel = story.panel_id in item["ancestors"]
            if in_panel and self.first_pinned_item is None:
                if name in ("chart", "range", "select", "display", "table"):
                    self.first_pinned_item = item.get("rendered", name)
            if name == "scroller":
                self.scroller_count += 1
                self.current_stage = item["props"].get("step")
            elif name == "pinned":
                self.panel_count += 1
            elif name == "step":
                self.steps.append(item)
            elif name == "chart" and self.chart is None:
                self.chart = item
            elif name == "select":
                self.selectors.append(item)
            elif name == "range":
                self.sliders.append(item)
            elif name == "display":
                if in_panel and item["rendered"] in STAGES:
                    self.stage_labels.append(item["rendered"])
                if threshold_id in item["ancestors"]:
                    self.section_displays.add(item["id"])
                self.read_display(item)

        self.selector = {}
        self.slider = {}
        if self.selectors:
            self.selector = self.selectors[0]["props"]
        if self.sliders:
            self.slider = self.sliders[0]["props"]

        self.rows = []
        self.marks = []
        if self.chart:
            self.rows = self.chart["props"].get("data", [])
            self.marks = self.chart["props"].get("highlight", [])

        normalized_text = " ".join(shown["text"].split())
        self.messages = normalized_text.count(EMPTY_MESSAGE)
        step_text = shown["textByContainer"].get(str(threshold_id), "")
        self.section_messages = " ".join(step_text.split()).count(EMPTY_MESSAGE)

    def read_display(self, display):
        display_id = display["id"]
        self.display_ids.append(display_id)
        text = display["rendered"]

        # A count or total must come from the sales data, even in a conditional.
        if "sales" not in display["reads"]:
            return
        text = text.replace("$", "").replace(",", "").strip()
        try:
            number = float(text)
        except ValueError:
            return
        if math.isfinite(number):
            self.numbers[display_id] = number


def simulate_scrolling(story, data):
    # Visit Overview, Focus, Threshold, then scroll back to the beginning.
    route = [0, 1, 2, 1, 0]
    choices = []
    visits = []
    choices_of_categories = []
    for size in range(len(CATEGORIES) + 1):
        for subset in combinations(CATEGORIES, size):
            choices_of_categories.append(list(subset))

    for category in choices_of_categories:
        selected = []
        for row in data:
            if row["category"] in category:
                selected.append(row)

        for target in range(0, 501, 10):
            qualifying = []
            for row in selected:
                if row["sales"] > target:
                    qualifying.append(row)

            for visit, stage in enumerate(route):
                choices.append({
                    story.stage_variable: stage,
                    story.category_variable: category,
                    story.target_variable: target,
                })
                visits.append((stage, visit, category, target, selected, qualifying))

    screens = render_story(story.ast, choices, story.platform, data)
    views = []
    for index, screen in enumerate(screens):
        stage, visit, category, target, selected, qualifying = visits[index]
        view = View(story, screen, stage, visit, category, target, selected, qualifying)
        views.append(view)
    return views


class Summaries:
    """Identify which displayed numbers track the count and the sales total."""

    def __init__(self, views):
        self.states = []
        self.empty = []
        self.nonempty = []
        self.outside_threshold = set()
        self.count_candidates = set()
        self.total_candidates = set()
        self.zero_candidates = set()

        # A display may be hidden until the reader reaches a particular section.
        for view in views:
            for display_id in view.display_ids:
                if display_id not in view.section_displays:
                    self.outside_threshold.add(display_id)
                self.count_candidates.add(display_id)
                self.total_candidates.add(display_id)
                self.zero_candidates.add(display_id)

            if view.stage != 2:
                continue
            # Incorrect highlights already have their own feedback.
            if same_rows(view.marks, view.qualifying):
                self.states.append(view)

        for view in self.states:
            self.remove_incorrect_numbers(view)

        for view in self.states:
            self.record_matching_displays(view)

    def remove_incorrect_numbers(self, view):
        # A coincidental match on one screen cannot make up for a wrong value elsewhere.
        count = view.month_count
        total = 0
        for month in view.qualifying:
            total += month["sales"]

        for display_id in view.display_ids:
            number = view.numbers.get(display_id)
            if count == 0:
                if number is None or abs(number) >= 0.011:
                    self.zero_candidates.discard(display_id)
            else:
                if number is None or abs(number - count) >= 0.011:
                    self.count_candidates.discard(display_id)
                if number is None or abs(number - total) >= 0.011:
                    self.total_candidates.discard(display_id)

    def record_matching_displays(self, view):
        view.count_ids = []
        view.total_ids = []
        view.zero_ids = []
        if not view.qualifying:
            self.empty.append(view)
            for display_id in view.display_ids:
                if display_id in self.zero_candidates:
                    view.count_ids.append(display_id)
                    view.total_ids.append(display_id)
                    if display_id not in self.outside_threshold:
                        view.zero_ids.append(display_id)
        else:
            self.nonempty.append(view)
            for display_id in view.display_ids:
                if display_id in self.count_candidates:
                    view.count_ids.append(display_id)
                if display_id in self.total_candidates:
                    view.total_ids.append(display_id)
