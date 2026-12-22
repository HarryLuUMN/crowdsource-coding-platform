"""Vega-Lite Hard — Build a Linked Sales Explorer.

Each state records one rendered chart pair at a given price and month range.
The functions follow Task Book order. The dispatcher retains CrowdCode's result order.
"""
from collections import Counter
import json
import subprocess

from vega_task import SALES_DATA
from ..shared.charts import number
from ..shared.results import make_test, summarize
from .runtime import observe


def check_compiles(result):
    """Your visualization runs without errors."""
    # Read the host's compilation and initial render outcome.
    if result.get("ok") is True:
        return True
    return False


def check_scatterplot(scene):
    """A scatterplot is displayed."""
    # Accept all three point-like mark types supported by Vega-Lite.
    found = False
    for mark in scene["marks"]:
        if mark in ("point", "circle", "square"):
            found = True
    if not found:
        return False
    for state in scene["states"]:
        if state["range"] is not None:
            continue
        for point in state["points"]:
            if not point["positioned"] or not point["painted"] or point["size"] <= 0:
                return False
    return True


def check_bars(scene):
    """A bar chart is displayed."""
    # A bar panel may be empty after filtering. Every bar it does draw must be visible.
    if "bar" not in scene["marks"]:
        return False

    for state in scene["states"]:
        for bar in state["bars"]:
            if bar["width"] <= 0:
                return False
            if bar["height"] <= 0:
                return False
            if not bar["painted"]:
                return False
    return True


def check_scatter_title(scene):
    """The scatterplot has a title."""
    # Count only nonblank titles rendered inside the scatterplot panel.
    if "title" in scene["scatterTitles"]:
        return True
    return False


def check_bar_title(scene):
    """The bar chart has a title."""
    # An overall dashboard heading cannot supply the bar panel's title.
    if "title" in scene["barTitles"]:
        return True
    return False


def check_scatter_axes(scene):
    """Both axes of the scatterplot have titles."""
    # Look for title text attached to both of this panel's scales.
    titles = scene["scatterTitles"]
    if "x" not in titles:
        return False
    if "y" not in titles:
        return False
    return True


def check_bar_axes(scene):
    """Both axes of the bar chart have titles."""
    # Require both rendered axis titles even if the bars are horizontal.
    titles = scene["barTitles"]
    if "x" not in titles:
        return False
    if "y" not in titles:
        return False
    return True


def check_slider_default(slider):
    """The minimum price slider starts at $120."""
    # Read the parameter's initial value before simulating slider movement.
    starting_price = slider.get("value")
    if starting_price == 120:
        return True
    return False


def check_slider_min(slider):
    """The slider’s lowest price is $0."""
    # Check the range input's lower bound, including zero.
    minimum = slider["bind"].get("min")
    if not number(minimum):
        return False
    if minimum != 0:
        return False
    return True


def check_slider_max(slider):
    """The slider’s highest price is $250."""
    # The maximum must reach 250 even though all recorded prices are lower.
    maximum = slider["bind"].get("max")
    if maximum == 250:
        return True
    return False


def check_slider_step(slider):
    """The slider moves in $10 increments."""
    # Read the increment of the bound range control.
    increment = slider["bind"].get("step")
    if increment == 10:
        return True
    return False


def check_month(states):
    """The scatterplot shows the correct month for each item."""
    # The runtime converts dates and month labels to calendar numbers before comparison.
    for state in states:
        for point in state["points"]:
            plotted_month = point.get("x")
            if not number(plotted_month):
                return False
            expected_month = _month(point)
            if plotted_month != expected_month:
                return False
    return True


def check_price(states):
    """The scatterplot shows the correct price for each item."""
    # Check each y value against the same record's sales field at every price.
    for state in states:
        for point in state["points"]:
            plotted_price = point.get("y")
            original_price = point.get("sales")
            if plotted_price != original_price:
                return False
    return True


def check_category_colors(states):
    """Different categories have different colors."""
    # Each category gets one consistent color, distinct from every other visible category.
    for state in states:
        colors_by_category = {}
        for point in state["points"]:
            category = point.get("category")
            color = point.get("color")
            if category in colors_by_category:
                if colors_by_category[category] != color:
                    return False
            else:
                if color in colors_by_category.values():
                    return False
                colors_by_category[category] = color
    return True


def check_point_filter(states):
    """The scatterplot shows items at or above the minimum price."""
    # Compare the full multiset of unbrushed records, including exact price matches.
    for state in states:
        if state["range"] is not None:
            continue
        eligible_items = _selected_rows(state)
        expected_points = _records(eligible_items)
        shown_points = _records(state["points"])
        if shown_points != expected_points:
            return False
    return True


def check_bar_filter(states):
    """The bars include only items at or above the minimum price."""
    # Isolate the slider by comparing category sums before any months are selected.
    states_by_price = _slider_only(states)
    for state in states_by_price.values():
        expected_totals = _expected_bars(state)
        shown_totals = _bars(state)
        if shown_totals != expected_totals:
            return False
    return True


def check_brush_target(scene):
    """Dragging across the scatterplot selects a range of months."""
    # Inspect the compiled interval fields scoped to the scatterplot, not the parameter name.
    fields = scene.get("fields")
    if not fields:
        return False
    if len(fields) != 1:
        return False

    month_field = scene.get("xField")
    if not month_field:
        return False
    selected_field = fields[0]
    if selected_field.get("field") != month_field:
        return False
    if selected_field.get("channel") != "x":
        return False

    # Vega uses R for a continuous interval and E for selected discrete values.
    if selected_field.get("type") not in ("R", "E"):
        return False
    return True


def check_totals(states):
    """Each bar shows the category total for the selected months."""
    # Recompute the sum for each category after filtering by price and month.
    for state in states:
        if not state["range"]:
            continue
        expected_totals = _expected_bars(state)
        shown_totals = _bars(state)
        if shown_totals != expected_totals:
            return False
    return True


def check_tooltip(states):
    """Hovering over each bar shows the correct total."""
    # Accept formatted numbers if one tooltip value matches the bar's encoded amount.
    for state in states:
        for bar in state["bars"]:
            bar_total = bar.get("total")
            if not number(bar_total):
                return False

            found_total = False
            for value in bar["tooltip"]:
                difference = abs(value - bar_total)
                if difference < 1e-6:
                    found_total = True
                    break
            if not found_total:
                return False
    return True


def check_initial_totals(states):
    """The bars initially show totals for all months."""
    # Compare the opening chart with its unbrushed counterpart at the same slider value.
    states_by_price = _slider_only(states)
    for state in states:
        if state["phase"] != "initial":
            continue
        starting_price = state["threshold"]
        if starting_price not in states_by_price:
            # The slider-default check handles prices outside the simulated steps.
            return True
        starting_bars = _bars(state)
        all_months = _bars(states_by_price[starting_price])
        if starting_bars != all_months:
            return False
        return True
    return False


def check_clear(scene):
    """Double-clicking the scatterplot clears the month selection."""
    # Vega-Lite defaults to double-click when clear is omitted. Explicit false disables it.
    clear_action = scene.get("clear", "dblclick")
    if clear_action == "dblclick":
        return True
    return False


def check_cleared_totals(states):
    """Clearing the selection restores totals for all months."""
    # An unchanged slider error is already reported by bar-filter. Detect stale selection totals.
    states_by_price = _slider_only(states)
    for state in states:
        if state["phase"] != "cleared":
            continue
        restored_bars = _bars(state)
        expected_totals = _expected_bars(state)
        if restored_bars == expected_totals:
            return True

        before_selection = states_by_price[state["threshold"]]
        original_bars = _bars(before_selection)
        if restored_bars == original_bars:
            return True
        return False
    return False


def check_update_points(states):
    """Changing the minimum price updates the scatterplot."""
    # At least two slider values must produce different groups of points.
    states_by_price = _slider_only(states)
    first_points = None
    for state in states_by_price.values():
        shown_points = _records(state["points"])
        if first_points is None:
            first_points = shown_points
        elif shown_points != first_points:
            return True
    return False


def check_update_bars(states):
    """Changing the minimum price updates the bars."""
    # Compare the categories and amounts across the unbrushed price sweep.
    states_by_price = _slider_only(states)
    first_bars = None
    for state in states_by_price.values():
        shown_bars = _bars(state)
        if first_bars is None:
            first_bars = shown_bars
        elif shown_bars != first_bars:
            return True
    return False


def check_persistence(states):
    """Changing the minimum price keeps the selected months."""
    # Inspect the live selection store even when the price removes every record.
    for state in states:
        store = state["store"]
        selected_months = state["range"]
        if selected_months is None:
            if store:
                return False
            continue
        if len(store) != 1:
            return False
        saved_months = store[0]["values"][0]
        if saved_months != state["brush_values"]:
            return False
    return True


def _month(row):
    # Some aggregates discard the source date. Such a point cannot establish its month.
    date = str(row.get("month"))
    digits = date[5:7]
    if not digits.isdecimal():
        return None
    month = int(digits)
    return month


def _slider_only(states):
    states_by_price = {}
    for state in states:
        if state["phase"] != "slider":
            continue
        if state["range"] is not None:
            continue
        price = state["threshold"]
        states_by_price[price] = state
    return states_by_price


def _selected_rows(state):
    minimum_price = state["threshold"]
    selected_months = state["range"]
    matching_items = []
    if minimum_price is None:
        return matching_items

    for row in SALES_DATA:
        if row["sales"] < minimum_price:
            continue
        if selected_months:
            first_month, last_month = selected_months
            month = _month(row)
            if month < first_month or month > last_month:
                continue
        matching_items.append(row)
    return matching_items


def _records(points):
    # Keep counts so two copies of one item cannot stand in for two different items.
    counts = Counter()
    for point in points:
        record = (point.get("month"), point.get("sales"), point.get("category"))
        counts[record] += 1
    return counts


def _bars(state):
    counts = Counter()
    for bar in state["bars"]:
        category = bar.get("category")
        total = bar.get("total")
        counts[(category, total)] += 1
    return counts


def _expected_bars(state):
    totals = {}
    matching_items = _selected_rows(state)
    for item in matching_items:
        category = item["category"]
        if category not in totals:
            totals[category] = 0
        totals[category] += item["sales"]

    # The finished chart should show one bar per category with qualifying sales.
    expected = Counter()
    for category, total in totals.items():
        expected[(category, total)] = 1
    return expected


def _evaluate(result, scene):
    tests = []
    if "dataError" in scene:
        tests.append(make_test("supplied-data", "Supplied sales dataset", False, scene["dataError"]))
        return tests
    if "runtimeError" in scene:
        tests.append(make_test("runtime", "Interactive chart execution", False, scene["runtimeError"]))
        return tests

    # Identify both panels before looking at their axes or controls.
    compiles_passed = check_compiles(result)
    tests.append(make_test("compiles", "Your visualization runs without errors.", compiles_passed,
                           "Fix the Vega-Lite compilation error."))

    scatterplot_passed = check_scatterplot(scene)
    tests.append(make_test("scatterplot", "A scatterplot is displayed.", scatterplot_passed,
                           "Show a scatterplot of prices by month."))

    if "bar" in scene["marks"]:
        bar_hint = "Make every bar visible."
    else:
        bar_hint = "Show a bar chart of total sales by category."
    bars_passed = check_bars(scene)
    tests.append(make_test("bars", "A bar chart is displayed.", bars_passed, bar_hint))

    if not scatterplot_passed:
        return tests
    if "bar" not in scene["marks"]:
        return tests
    if scene.get("sharedPanel"):
        tests.append(make_test("views", "Two charts", False, "Display the two charts separately."))
        return tests
    if len(scene["marks"]) != 2:
        tests.append(make_test("views", "Two charts", False, "Show just one scatterplot and one bar chart."))
        return tests

    scatter_title_passed = check_scatter_title(scene)
    tests.append(make_test("scatter-title", "The scatterplot has a title.", scatter_title_passed,
                           "Give the scatterplot a title."))

    bar_title_passed = check_bar_title(scene)
    tests.append(make_test("bar-title", "The bar chart has a title.", bar_title_passed,
                           "Give the bar chart a title."))

    scatter_axes_passed = check_scatter_axes(scene)
    tests.append(make_test("scatter-axes", "Both axes of the scatterplot have titles.", scatter_axes_passed,
                           "Give both axes of the scatterplot titles."))

    bar_axes_passed = check_bar_axes(scene)
    tests.append(make_test("bar-axes", "Both axes of the bar chart have titles.", bar_axes_passed,
                           "Give both axes of the bar chart titles."))

    # Each interaction depends on a single slider and a month selection.
    if len(scene["sliders"]) != 1:
        tests.append(make_test("slider", "Minimum price slider", False, "Include one slider for the minimum price."))
        return tests

    slider = scene["sliders"][0]
    slider_default_passed = check_slider_default(slider)
    tests.append(make_test("slider-default", "The minimum price slider starts at $120.", slider_default_passed,
                           "Start the slider at $120."))

    slider_min_passed = check_slider_min(slider)
    tests.append(make_test("slider-min", "The slider’s lowest price is $0.", slider_min_passed,
                           "Set the lowest price to $0."))

    slider_max_passed = check_slider_max(slider)
    tests.append(make_test("slider-max", "The slider’s highest price is $250.", slider_max_passed,
                           "Set the highest price to $250."))

    slider_step_passed = check_slider_step(slider)
    tests.append(make_test("slider-step", "The slider moves in $10 increments.", slider_step_passed,
                           "Move the slider in $10 increments."))

    brush_target_passed = check_brush_target(scene)
    tests.append(make_test("brush-target", "Dragging across the scatterplot selects a range of months.", brush_target_passed,
                           "Let readers drag across the scatterplot to select months only."))

    if not brush_target_passed:
        return tests

    # Compare snapshots from the starting view, slider adjustments and month selections.
    states = scene["states"]
    clear_passed = check_clear(scene)
    tests.append(make_test("clear", "Double-clicking the scatterplot clears the month selection.", clear_passed,
                           "Clear the month selection when the reader double-clicks the scatterplot."))

    month_passed = check_month(states)
    tests.append(make_test("month", "The scatterplot shows the correct month for each item.", month_passed,
                           "Show each item in its correct month."))

    price_passed = check_price(states)
    tests.append(make_test("price", "The scatterplot shows the correct price for each item.", price_passed,
                           "Show each item’s price from the sales data."))

    category_colors_passed = check_category_colors(states)
    tests.append(make_test("category-colors", "Different categories have different colors.", category_colors_passed,
                           "Use a different color for each category."))

    point_filter_passed = check_point_filter(states)
    tests.append(make_test("point-filter", "The scatterplot shows items at or above the minimum price.", point_filter_passed,
                           "Show all items priced at or above the minimum and hide those below it."))

    bar_filter_passed = check_bar_filter(states)
    tests.append(make_test("bar-filter", "The bars include only items at or above the minimum price.", bar_filter_passed,
                           "Add up only items priced at or above the minimum."))

    totals_passed = check_totals(states)
    tests.append(make_test("totals", "Each bar shows the category total for the selected months.", totals_passed,
                           "Add up sales for each category within the selected months."))

    tooltip_passed = check_tooltip(states)
    tests.append(make_test("tooltip", "Hovering over each bar shows the correct total.", tooltip_passed,
                           "Show the current total when the reader points to a bar."))

    initial_totals_passed = check_initial_totals(states)
    tests.append(make_test("initial-totals", "The bars initially show totals for all months.", initial_totals_passed,
                           "Include all months before the reader selects a range."))

    cleared_totals_passed = check_cleared_totals(states)
    tests.append(make_test("cleared-totals", "Clearing the selection restores totals for all months.", cleared_totals_passed,
                           "After clearing, include all months that meet the minimum price."))

    update_points_passed = check_update_points(states)
    tests.append(make_test("update-points", "Changing the minimum price updates the scatterplot.", update_points_passed,
                           "Update the scatterplot when the reader changes the minimum price."))

    update_bars_passed = check_update_bars(states)
    tests.append(make_test("update-bars", "Changing the minimum price updates the bars.", update_bars_passed,
                           "Update the bars when the reader changes the minimum price."))

    persistence_passed = check_persistence(states)
    tests.append(make_test("persistence", "Changing the minimum price keeps the selected months.", persistence_passed,
                           "Keep the selected months when the minimum price changes."))

    return tests


def check(result, task_id, *, source=None, platform=None):
    if not check_compiles(result):
        failure = make_test("compiles", "Chart compiles and executes", False, "Fix the Vega-Lite compilation error.")
        summary = summarize(task_id, [failure])
        return summary

    try:
        if source is None:
            source = result.get("source", "")
        specification = json.loads(source)
        scene = observe(specification, platform, "hard")
        tests = _evaluate(result, scene)
        summary = summarize(task_id, tests)
        summary["runtime_cases"] = len(scene.get("states", []))
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, subprocess.TimeoutExpired) as error:
        failure = make_test("runtime", "Interactive chart evaluation", False, str(error))
        summary = summarize(task_id, [failure])
    return summary
