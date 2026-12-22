"""Grade the scroll-driven sales story, one Task Book requirement at a time."""

from ..shared.results import make_test, summarize
from .story import CATEGORIES, STAGES, Story, Summaries, has_heading, same_rows, simulate_scrolling


def check(result, task_id, *, source=None, platform=None):
    from vega_task import SALES_DATA

    try:
        story = Story(result["ast"], platform)
        tests = inspect_story(story, SALES_DATA)
    except ValueError as error:
        tests = [check_program(error=str(error))]
    summary = summarize(task_id, tests)
    return summary


def inspect_story(story, data):
    # Check the layout first. We need both controls and a chart before trying them.
    layout = check_layout(story)
    chart = check_pinned_chart(story)
    controls = check_controls(story)
    bindings = check_keep_target(story)
    for requirement in [layout, chart, controls, bindings]:
        if not requirement["passed"]:
            tests = [check_program(), layout, chart, controls]
            if controls["passed"] and story.stage_variable and not bindings["passed"]:
                tests.append(bindings)
            return tests

    program = check_program(story)
    if not program["passed"]:
        return [program]

    views = simulate_scrolling(story, data)
    overview = []
    focus = []
    threshold = []
    for view in views:
        if view.stage == 0:
            overview.append(view)
        elif view.stage == 1:
            focus.append(view)
        else:
            threshold.append(view)
    summaries = Summaries(views)

    tests = [
        program,
        check_layout(story, views),
        check_pinned_chart(story, views),
        check_controls(story, views),
        check_monthly_sales(views),
        check_category_colors(views),
        check_stage_name(views),
        check_category_options(story, views),
        check_default_category(story),
        check_keep_target(story, views),
        check_default_target(story),
        check_minimum_target(views),
        check_maximum_target(views),
        check_target_step(views),
        check_keep_category(views),
        check_overview_categories(overview),
        check_overview_months(overview, data),
        check_overview_highlights(overview),
        check_focus_category(focus),
        check_focus_months(focus),
        check_focus_highlights(focus),
        check_threshold_category(threshold),
        check_threshold_months(threshold),
        check_above_target(threshold),
        check_equal_target(threshold),
        check_below_target(threshold),
        check_highlight_count(summaries),
        check_highlight_total(summaries),
        check_zero_count(summaries),
        check_zero_total(summaries),
        check_empty_message(threshold),
        check_hide_message(threshold),
        check_threshold_count(summaries),
        check_threshold_total(summaries),
        check_threshold_message(views),
        check_scroll_forward(views),
        check_scroll_back(views),
        check_scroll_category(story, views),
        check_scroll_target(story, views),
        check_change_category(views),
        check_change_target(threshold),
    ]
    return tests


def check_program(story=None, error=None):
    """Your article runs without errors."""
    # A variable that reads a control only when the story opens will freeze at its starting value.
    passed = True
    message = (
        "Make the article update as readers scroll or change a setting "
        "instead of calculating the results only when the article opens."
    )
    if error is not None:
        passed = False
        if "dataset" in error or "Unknown variable: sales" in error:
            message = "Load the supplied sales-data.json file for the chart."
        else:
            message = "Check that your article runs in all three sections for every category and sales target."
    elif story is not None:
        for variable in story.variables.values():
            reads = variable["accessed"]
            if story.stage_variable in reads:
                passed = False
            if story.category_variable in reads:
                passed = False
            if story.target_variable in reads:
                passed = False

    result = make_test(
        "program",
        "Your article runs without errors.",
        passed,
        message,
    )
    return result


def check_layout(story, views=()):
    """The article shows Overview, Focus, and Threshold in order."""
    # Match each heading to its section number, starting at Overview.
    passed = True
    message = "Use the supplied headings and scroll from Overview to Focus to Threshold, starting at Overview."
    if len(story.scrollers) != 1 or not story.stage_variable:
        passed = False
    elif isinstance(story.variables[story.stage_variable].get("value"), bool):
        # The first section is number 0. A true/false switch cannot name a section.
        passed = False
    elif story.variables[story.stage_variable].get("value") != 0:
        passed = False
    elif len(story.steps) != 3:
        passed = False
    else:
        for index, step in enumerate(story.steps):
            parents = story.parents[step["id"]]
            if story.scroller_id not in parents or story.panel_id in parents:
                passed = False
            if story.step_numbers[str(step["id"])] != index:
                passed = False
            if not has_heading(step, STAGES[index]):
                passed = False

    # Recheck the order as readers scroll and change either control.
    if passed:
        message = "Keep Overview, Focus, and Threshold in that order for every selection."
        for view in views:
            if view.scroller_count != 1 or len(view.steps) != 3:
                passed = False
                break
            for index, step in enumerate(view.steps):
                if step["props"]["index"] != index:
                    passed = False
                if story.scroller_id not in step["ancestors"]:
                    passed = False

    result = make_test(
        "layout",
        "The article shows Overview, Focus, and Threshold in order.",
        passed,
        message,
    )
    return result


def check_pinned_chart(story, views=()):
    """The chart stays visible on the right."""
    # The chart must be inside the pinned panel, which must be inside the scroller.
    message = "Keep one chart on the right as readers scroll."
    if views:
        message = "Keep the chart on the right as readers scroll."
    passed = True
    if len(story.panels) != 1 or len(story.charts) != 1:
        passed = False
    elif story.scroller_id not in story.parents[story.panel_id]:
        passed = False
    else:
        chart_id = story.charts[0]["id"]
        if story.panel_id not in story.parents[chart_id]:
            passed = False
        for view in views:
            if view.panel_count != 1 or not view.chart:
                passed = False
                break
            if story.panel_id not in view.chart["ancestors"]:
                passed = False
                break

    result = make_test(
        "pinned-chart",
        "The chart stays visible on the right.",
        passed,
        message,
    )
    return result


def check_controls(story, views=()):
    """Readers can use the category selector and target slider."""
    # Both controls must be present and enabled. Their placement is up to the author.
    passed = True
    for screen in [story, *views]:
        if len(screen.selectors) != 1 or len(screen.sliders) != 1:
            passed = False
            break
        if screen.selectors[0]["props"].get("disabled") or screen.sliders[0]["props"].get("disabled"):
            passed = False
            break

    result = make_test(
        "controls",
        "Readers can use the category selector and target slider.",
        passed,
        "Include an enabled category selector and a target slider.",
    )
    return result


def check_monthly_sales(views):
    """The chart shows sales over time."""
    # A line chart uses month and sales by default. Check its axes and data source.
    passed = True
    for view in views:
        if not view.chart:
            passed = False
            break
        chart = view.chart["props"]
        if chart.get("type") != "line":
            passed = False
        if chart.get("x", "month") != "month":
            passed = False
        if chart.get("y", "sales") != "sales":
            passed = False
        if "sales" not in view.chart["dependencies"].get("data", []):
            passed = False
        if chart.get("reference", []) != []:
            passed = False

    result = make_test(
        "monthly-sales",
        "The chart shows sales over time.",
        passed,
        "Use a line chart to show monthly sales from sales-data.json.",
    )
    return result


def check_category_colors(views):
    """Different categories appear in different colors."""
    # The default uses a separate color per category. A focus setting fades other categories.
    passed = True
    for view in views:
        if not view.chart:
            passed = False
            break
        chart = view.chart["props"]
        if chart.get("color", "category") != "category":
            passed = False
        if chart.get("focus"):
            passed = False

    result = make_test(
        "colors",
        "Different categories appear in different colors.",
        passed,
        "Give each category a different color without fading any of them.",
    )
    return result


def check_stage_name(views):
    """The current section’s name stays at the top of the pinned panel."""
    # The pinned panel should show exactly one section name matching this scroll position.
    passed = True
    for view in views:
        expected_name = STAGES[view.stage]
        if view.stage_labels != [expected_name] or view.first_pinned_item != expected_name:
            passed = False
            break

    result = make_test(
        "stage-name",
        "The current section’s name stays at the top of the pinned panel.",
        passed,
        "Put the current section name at the top of the pinned panel, before the chart and controls.",
    )
    return result


def check_category_options(story, views):
    """Readers can select any combination of Books, Games, and Music."""
    # Each option can be plain text or a label with the same value.
    passed = True
    for view in views:
        options = view.selector.get("options", [])
        if view.selector.get("multiple") is not True or len(options) != 3:
            passed = False
            break

        names = []
        for option in options:
            if isinstance(option, str):
                names.append(option)
            else:
                value = option["value"]
                if option.get("label", value) != value:
                    passed = False
                names.append(value)
        for category in CATEGORIES:
            if category not in names:
                passed = False

        selector_id = view.selectors[0]["id"]
        if story.binding(selector_id, "value") != story.category_variable:
            passed = False
            break

    result = make_test(
        "categories",
        "Readers can select any combination of Books, Games, and Music.",
        passed,
        "Let readers select more than one category at a time.",
    )
    return result


def check_default_category(story):
    """Only Books is selected when the article opens."""
    # Read the selector before moving either control.
    initial_category = story.selectors[0]["props"].get("value")
    passed = False
    if initial_category == ["Books"]:
        passed = True

    result = make_test(
        "default-category",
        "Only Books is selected when the article opens.",
        passed,
        "Start with Books selected.",
    )
    return result


def check_keep_target(story, views=()):
    """Changing the category keeps the selected sales target."""
    # The category, slider and section must each store their own choice.
    category = story.category_variable
    target = story.target_variable
    section = story.stage_variable
    message = (
        "Let readers change the category and sales target independently of each other "
        "and the current section."
    )
    passed = True
    if not category or not target or not section:
        passed = False
    elif category == target or category == section or target == section:
        passed = False
    else:
        message = "Keep the selected sales target when the category changes."
        for view in views:
            if view.slider.get("value") != view.target:
                passed = False
                break

    result = make_test(
        "keep-target",
        "Changing the category keeps the selected sales target.",
        passed,
        message,
    )
    return result


def check_default_target(story):
    """The slider starts at $150."""
    # Read the slider before moving either control.
    initial_target = story.sliders[0]["props"].get("value")
    passed = False
    if initial_target == 150:
        passed = True

    result = make_test(
        "default-target",
        "The slider starts at $150.",
        passed,
        "Start the slider at $150.",
    )
    return result


def check_minimum_target(views):
    """The minimum sales target is $0."""
    # Check the slider's minimum in every section, for every selection.
    passed = True
    for view in views:
        if view.slider.get("min") != 0:
            passed = False
            break

    result = make_test(
        "min-target",
        "The minimum sales target is $0.",
        passed,
        "Set the lowest sales target to $0.",
    )
    return result


def check_maximum_target(views):
    """The maximum sales target is $500."""
    # Check the slider's maximum in every section, for every selection.
    passed = True
    for view in views:
        if view.slider.get("max") != 500:
            passed = False
            break

    result = make_test(
        "max-target",
        "The maximum sales target is $500.",
        passed,
        "Set the highest sales target to $500.",
    )
    return result


def check_target_step(views):
    """The slider moves in $10 increments."""
    # Check the slider's increment in every section, for every selection.
    passed = True
    for view in views:
        if view.slider.get("step") != 10:
            passed = False
            break

    result = make_test(
        "target-step",
        "The slider moves in $10 increments.",
        passed,
        "Make the slider move in steps of $10.",
    )
    return result


def check_keep_category(views):
    """Changing the sales target keeps the selected categories."""
    # Compare the selector with the chosen categories at every slider position.
    passed = True
    for view in views:
        if view.selector.get("value") != view.categories:
            passed = False
            break

    result = make_test(
        "keep-category",
        "Changing the sales target keeps the selected categories.",
        passed,
        "Keep the selected categories when the sales target changes.",
    )
    return result


def check_overview_categories(overview):
    """Overview shows all three categories."""
    # Find at least one plotted month for Books, Games and Music.
    passed = True
    for view in overview:
        categories = set()
        for month in view.rows:
            categories.add(month["category"])
        for category in CATEGORIES:
            if category not in categories:
                passed = False

    result = make_test(
        "overview-categories",
        "Overview shows all three categories.",
        passed,
        "Show Books, Games, and Music together in Overview.",
    )
    return result


def check_overview_months(overview, data):
    """Overview shows all six months for each category."""
    # Compare all 18 points with the sales file, including the amounts.
    passed = True
    for view in overview:
        if not same_rows(view.rows, data):
            passed = False
            break

    result = make_test(
        "overview-months",
        "Overview shows all six months for each category.",
        passed,
        "Show all six months of sales for each category in Overview.",
    )
    return result


def check_overview_highlights(overview):
    """No months are highlighted in Overview."""
    # Look for highlights both at the start and on the return visit.
    passed = True
    for view in overview:
        if view.marks:
            passed = False
            break

    result = make_test(
        "overview-highlights",
        "No months are highlighted in Overview.",
        passed,
        "Remove all highlights from Overview.",
    )
    return result


def check_focus_category(focus):
    """Focus shows only the selected categories."""
    # An empty chart is valid only when no category was selected.
    passed = True
    for view in focus:
        if view.categories and not view.rows:
            passed = False
            break
        for month in view.rows:
            if month["category"] not in view.categories:
                passed = False
                break

    result = make_test(
        "focus-category",
        "Focus shows only the selected categories.",
        passed,
        "Show only the selected categories in Focus.",
    )
    return result


def check_focus_months(focus):
    """Focus shows all six months of sales."""
    # Compare the six points on each selected line with the corresponding sales records.
    passed = True
    for view in focus:
        selected_rows = []
        for month in view.rows:
            if month["category"] in view.categories:
                selected_rows.append(month)
        if not same_rows(selected_rows, view.selected):
            passed = False
            break

    result = make_test(
        "focus-months",
        "Focus shows all six months of sales.",
        passed,
        "Keep all six months of sales visible in Focus.",
    )
    return result


def check_focus_highlights(focus):
    """No months are highlighted in Focus."""
    # Check the highlighted months before and after visiting Threshold.
    passed = True
    for view in focus:
        if view.marks:
            passed = False
            break

    result = make_test(
        "focus-highlights",
        "No months are highlighted in Focus.",
        passed,
        "Remove all highlights from Focus.",
    )
    return result


def check_threshold_category(threshold):
    """Threshold shows only the selected categories."""
    # An empty chart is valid only when no category was selected.
    passed = True
    for view in threshold:
        if view.categories and not view.rows:
            passed = False
            break
        for month in view.rows:
            if month["category"] not in view.categories:
                passed = False
                break

    result = make_test(
        "threshold-category",
        "Threshold shows only the selected categories.",
        passed,
        "Show only the selected categories in Threshold.",
    )
    return result


def check_threshold_months(threshold):
    """Threshold shows all six months of sales."""
    # Compare the six points on each selected line with the corresponding sales records.
    passed = True
    for view in threshold:
        selected_rows = []
        for month in view.rows:
            if month["category"] in view.categories:
                selected_rows.append(month)
        if not same_rows(selected_rows, view.selected):
            passed = False
            break

    result = make_test(
        "threshold-months",
        "Threshold shows all six months of sales.",
        passed,
        "Keep all six months of sales visible in Threshold, even those below the target.",
    )
    return result


def check_above_target(threshold):
    """Threshold highlights every month above the target."""
    # Compare the highlighted months above the target with those in the sales file.
    passed = True
    for view in threshold:
        highlighted = []
        for month in view.marks:
            if month["sales"] > view.target:
                highlighted.append(month)
        if not same_rows(highlighted, view.qualifying):
            passed = False
            break

    result = make_test(
        "above-target",
        "Threshold highlights every month above the target.",
        passed,
        "Highlight every month above the target for the chosen categories in Threshold.",
    )
    return result


def check_equal_target(threshold):
    """Months with sales equal to the target are not highlighted."""
    # An exact match must stay unmarked, even if every higher month is correct.
    passed = True
    for view in threshold:
        for month in view.marks:
            if month["sales"] == view.target:
                passed = False
                break

    result = make_test(
        "chart-stages",
        "Months with sales equal to the target are not highlighted.",
        passed,
        "Remove highlights from months that exactly match the sales target.",
    )
    return result


def check_below_target(threshold):
    """Months with sales below the target are not highlighted."""
    # Look for any highlighted amount lower than the selected sales target.
    passed = True
    for view in threshold:
        for month in view.marks:
            if month["sales"] < view.target:
                passed = False
                break

    result = make_test(
        "below-target",
        "Months with sales below the target are not highlighted.",
        passed,
        "Remove highlights from months below the sales target.",
    )
    return result


def check_highlight_count(summaries):
    """The count includes each month with highlighted sales only once."""
    # Count the months above the target, then find that count among the displayed numbers.
    passed = True
    for view in summaries.nonempty:
        expected_count = view.month_count
        found = False
        for display_id in view.count_ids:
            displayed_count = view.numbers[display_id]
            if abs(displayed_count - expected_count) < 0.011:
                found = True
                break
        if not found:
            passed = False
            break

    result = make_test(
        "highlight-count",
        "The count includes each month with highlighted sales only once.",
        passed,
        "Count each month once, even when several selected categories exceeded the target that month.",
    )
    return result


def check_highlight_total(summaries):
    """The total includes only highlighted sales from the selected categories."""
    # Add up the sales of the highlighted months and compare with the displayed total.
    passed = True
    for view in summaries.nonempty:
        expected_total = 0
        for month in view.qualifying:
            expected_total += month["sales"]

        found = False
        for display_id in view.total_ids:
            displayed_total = view.numbers[display_id]
            if abs(displayed_total - expected_total) < 0.011:
                found = True
                break
        if not found:
            passed = False
            break

    result = make_test(
        "highlight-summary",
        "The total includes only highlighted sales from the selected categories.",
        passed,
        "Add up sales for the months that exceeded the target.",
    )
    return result


def check_zero_count(summaries):
    """The count is zero when no months exceed the target."""
    # Two zeros cover both fields. If only one is shown, it must be a possible count.
    passed = True
    for view in summaries.empty:
        if len(view.zero_ids) >= 2:
            continue
        if not view.zero_ids:
            passed = False
            break
        only_display = view.zero_ids[0]
        if only_display not in summaries.count_candidates:
            passed = False
            break

    result = make_test(
        "zero-count",
        "The count is zero when no months exceed the target.",
        passed,
        "Show a count of 0 when no months exceed the target.",
    )
    return result


def check_zero_total(summaries):
    """The total is $0 when no months exceed the target."""
    # Never reuse the month count to stand in for the sales total.
    passed = True
    for view in summaries.empty:
        if len(view.zero_ids) >= 2:
            continue
        if not view.zero_ids:
            passed = False
            break
        only_display = view.zero_ids[0]
        if only_display not in summaries.total_candidates:
            passed = False
            break
        if only_display in summaries.count_candidates:
            passed = False
            break

    result = make_test(
        "zero-total",
        "The total is $0 when no months exceed the target.",
        passed,
        "Show a total of $0 when no months exceed the target.",
    )
    return result


def check_empty_message(threshold):
    """The message appears once when no months exceed the target."""
    # Count occurrences of the message when the chart correctly has no highlights.
    passed = True
    for view in threshold:
        if view.qualifying or view.marks:
            continue
        if view.messages != 1:
            passed = False
            break

    result = make_test(
        "empty-message",
        "The message appears once when no months exceed the target.",
        passed,
        "When no months exceed the target, show “No sales exceed the threshold.” exactly once.",
    )
    return result


def check_hide_message(threshold):
    """The message disappears when a month exceeds the target."""
    # When the correct months are highlighted, the empty-state message should disappear.
    passed = True
    for view in threshold:
        if not view.qualifying:
            continue
        if not same_rows(view.marks, view.qualifying):
            continue
        if view.messages != 0:
            passed = False
            break

    result = make_test(
        "hide-message",
        "The message disappears when a month exceeds the target.",
        passed,
        "Hide “No sales exceed the threshold.” when any month exceeds the target.",
    )
    return result


def check_threshold_count(summaries):
    """The highlighted month count is in the Threshold section text."""
    # A correct count belongs in the article text, not alongside the chart.
    passed = True
    for view in summaries.states:
        if not view.count_ids:
            continue
        only_in_threshold = False
        for display_id in view.count_ids:
            if display_id not in summaries.outside_threshold:
                only_in_threshold = True
                break
        if not only_in_threshold:
            passed = False
            break

    result = make_test(
        "threshold-count",
        "The highlighted month count is in the Threshold section text.",
        passed,
        "Put the month count in the Threshold section of the article.",
    )
    return result


def check_threshold_total(summaries):
    """The combined sales total is in the Threshold section text."""
    # Require a matching total inside the article’s Threshold section.
    passed = True
    for view in summaries.states:
        if not view.total_ids:
            continue
        only_in_threshold = False
        for display_id in view.total_ids:
            if display_id not in summaries.outside_threshold:
                only_in_threshold = True
                break
        if not only_in_threshold:
            passed = False
            break

    result = make_test(
        "threshold-total",
        "The combined sales total is in the Threshold section text.",
        passed,
        "Put the total in the Threshold section of the article.",
    )
    return result


def check_threshold_message(views):
    """The no-sales message is in the Threshold section text."""
    # A message in the pinned panel or another step is outside the Threshold text.
    passed = True
    for view in views:
        if view.messages != view.section_messages:
            passed = False
            break

    result = make_test(
        "threshold-message",
        "The no-sales message is in the Threshold section text.",
        passed,
        "Show “No sales exceed the threshold.” only in Threshold.",
    )
    return result


def check_scroll_forward(views):
    """Scrolling forward updates the chart for the current section."""
    # Check Overview to Focus, then Focus to Threshold.
    passed = True
    for index in range(1, len(views)):
        current = views[index]
        if current.visit not in (1, 2):
            continue
        if not current.chart:
            continue
        previous = views[index - 1]
        # With all categories selected, Overview and Focus have identical lines.
        if previous.stage == 0 or current.stage == 0:
            if len(current.categories) == len(CATEGORIES):
                continue
        # Focus and Threshold can look alike when no months exceed the target.
        if previous.stage != 0 and current.stage != 0 and not current.qualifying:
            continue
        if current.current_stage != current.stage:
            passed = False
            break
        same_line = same_rows(previous.rows, current.rows)
        same_highlights = same_rows(previous.marks, current.marks)
        if same_line and same_highlights:
            passed = False
            break

    result = make_test(
        "scroll-forward",
        "Scrolling forward updates the chart for the current section.",
        passed,
        "Update the chart as readers scroll to the next section.",
    )
    return result


def check_scroll_back(views):
    """Scrolling backward updates the chart for the current section."""
    # Check Threshold to Focus, then Focus to Overview.
    passed = True
    for index in range(1, len(views)):
        current = views[index]
        if current.visit not in (3, 4):
            continue
        if not current.chart:
            continue
        previous = views[index - 1]
        # With all categories selected, Overview and Focus have identical lines.
        if previous.stage == 0 or current.stage == 0:
            if len(current.categories) == len(CATEGORIES):
                continue
        # Focus and Threshold can look alike when no months exceed the target.
        if previous.stage != 0 and current.stage != 0 and not current.qualifying:
            continue
        if current.current_stage != current.stage:
            passed = False
            break
        same_line = same_rows(previous.rows, current.rows)
        same_highlights = same_rows(previous.marks, current.marks)
        if same_line and same_highlights:
            passed = False
            break

    result = make_test(
        "scroll-back",
        "Scrolling backward updates the chart for the current section.",
        passed,
        "Restore the matching chart as readers scroll back to a previous section.",
    )
    return result


def check_scroll_category(story, views):
    """Scrolling keeps the selected categories."""
    # The selector should keep both its value and its original variable through the whole scroll.
    passed = True
    for view in views:
        if view.selector.get("value") != view.categories:
            passed = False
            break
        control_id = view.selectors[0]["id"]
        if story.binding(control_id, "value") != story.category_variable:
            passed = False
            break

    result = make_test(
        "scroll-category",
        "Scrolling keeps the selected categories.",
        passed,
        "Keep the selected categories as readers scroll.",
    )
    return result


def check_scroll_target(story, views):
    """Scrolling keeps the sales target."""
    # The slider should keep both its value and its original variable through the whole scroll.
    passed = True
    for view in views:
        if view.slider.get("value") != view.target:
            passed = False
            break
        control_id = view.sliders[0]["id"]
        if story.binding(control_id, "value") != story.target_variable:
            passed = False
            break

    result = make_test(
        "scroll-target",
        "Scrolling keeps the sales target.",
        passed,
        "Keep the selected target as readers scroll.",
    )
    return result


def check_change_category(views):
    """Changing the category updates the chart in the current section."""
    # Compare categories at the same stage and target. Only Overview keeps all three lines.
    previous_rows = {}
    passed = True
    for view in views:
        if view.visit > 2 or not view.chart:
            continue
        key = (view.stage, view.target)
        last_rows = previous_rows.get(key)
        previous_rows[key] = view.rows
        if last_rows is None:
            continue
        if view.current_stage != view.stage:
            passed = False
            break
        same_line = same_rows(last_rows, view.rows)
        if view.stage == 0 and not same_line:
            passed = False
            break
        if view.stage != 0 and same_line:
            passed = False
            break

    result = make_test(
        "change-category",
        "Changing the category updates the chart in the current section.",
        passed,
        "Update the chart for the selected categories without changing sections.",
    )
    return result


def check_change_target(threshold):
    """Changing the sales target updates highlights in the current section."""
    # Moving the target from $0 to $500 should change the highlights in each category.
    at_minimum = {}
    passed = True
    for view in threshold:
        if not view.chart:
            continue
        if not view.categories:
            continue
        if view.target == 0:
            at_minimum[tuple(view.categories)] = view.marks
        if view.target == 500 and tuple(view.categories) in at_minimum:
            if view.current_stage != 2:
                passed = False
                break
            if same_rows(at_minimum[tuple(view.categories)], view.marks):
                passed = False
                break

    result = make_test(
        "change-target",
        "Changing the sales target updates highlights in the current section.",
        passed,
        "Update the highlights when the target changes without changing sections.",
    )
    return result
