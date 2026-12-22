"""Idyll Easy — a shopping calculator with a quantity slider and a price slider."""

from ..shared.results import make_test, summarize
from .runtime import render_calculator


# A number within about one cent of the expected value counts as a match.
TOLERANCE = 0.011


def check(result, task_id, *, source=None, platform=None):
    article = {}
    program = check_program(result["ast"], article, platform)
    tests = [program]
    if not program["passed"]:
        summary = summarize(task_id, tests)
        return summary

    quantity = article["quantity"]
    price = article["price"]

    tests.append(check_quantity_placement(quantity))
    if quantity:
        tests.append(check_quantity_start(quantity))
        tests.append(check_quantity_min(quantity))
        tests.append(check_quantity_max(quantity))
        tests.append(check_quantity_step(quantity))

    tests.append(check_price_placement(price))
    if price:
        tests.append(check_price_start(price))
        tests.append(check_price_min(price))
        tests.append(check_price_max(price))
        tests.append(check_price_step(price))

    if quantity and price and quantity["variable"] and price["variable"]:
        tests.append(check_independent_price(article))
        tests.append(check_independent_quantity(article))

    # We can test the calculations only when the sliders can move independently.
    samples = article["samples"]
    if samples:
        quantity_result = check_displayed_quantity(samples)
        price_result = check_displayed_price(samples)
        tests.append(quantity_result)
        tests.append(price_result)
        both_shown = quantity_result["passed"] and price_result["passed"]
        tests.append(check_total(samples, both_shown))
        tests.append(check_zero_total(samples, both_shown))
        tests.append(check_quantity_updates_total(samples))
        tests.append(check_price_updates_total(samples))
        tests.append(check_result_placement(samples, article["sections"]))

    summary = summarize(task_id, tests)
    return summary


def check_program(ast, article, platform):
    """Your article runs without errors."""
    # Open the article and try all 11 quantities at each of the 20 prices.
    passed = True
    hint = "Check the calculator code so it runs for every quantity and price."
    try:
        read_article(ast, article, platform)
        quantity = article["quantity"]
        price = article["price"]
        if quantity and price and article["control_count"] == 2:
            quantity_name = quantity["variable"]
            price_name = price["variable"]
            if quantity_name and price_name and quantity_name != price_name:
                # A variable initialized from a slider reads it only when the article opens.
                initial = {quantity_name: 0, price_name: 5}
                first_page = render_calculator(ast, [initial], platform)[0]
                for dependencies in first_page["variables"].values():
                    if quantity_name in dependencies or price_name in dependencies:
                        passed = False
                        hint = ("Make calculations update as the sliders move instead of calculating "
                                "them only when the article opens.")
                        break
                if passed:
                    try_all_selections(ast, article, platform)
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        passed = False

    result = make_test("program", "Your article runs without errors.", passed, hint)
    return result


def check_quantity_placement(slider):
    """The quantity slider appears under “Choose Your Quantity.”"""
    # Check the heading, then make sure the slider is usable for every selection.
    passed = True
    hint = "Add a working quantity slider under “Choose Your Quantity.”"
    if not slider or slider["section"] != "choose your quantity":
        passed = False
    elif not slider["variable"] or slider.get("disabled"):
        passed = False
    else:
        for sample in slider["samples"]:
            if not sample["visible"] or sample.get("disabled"):
                passed = False
                hint = "Keep the quantity slider available for every selection."
                break

    result = make_test("controls", "The quantity slider appears under “Choose Your Quantity.”", passed, hint)
    return result


def check_quantity_start(slider):
    """The quantity slider starts at 0."""
    # Read the quantity before the reader touches the slider.
    passed = True
    if slider.get("value") != 0:
        passed = False

    hint = "Start the quantity slider at 0."
    result = make_test("quantity-value", "The quantity slider starts at 0.", passed, hint)
    return result


def check_quantity_min(slider):
    """The minimum quantity is 0."""
    # Check the lowest quantity on opening and after moving either slider.
    passed = True
    hint = "Set the minimum quantity to 0."
    if slider.get("min") != 0:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("min") != 0:
                passed = False
                hint = "Keep the quantity slider’s minimum at 0 for every selection."
                break

    result = make_test("quantity-min", "The minimum quantity is 0.", passed, hint)
    return result


def check_quantity_max(slider):
    """The maximum quantity is 10."""
    # Check the highest quantity before and after moving the sliders.
    passed = True
    hint = "Set the maximum quantity to 10."
    if slider.get("max") != 10:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("max") != 10:
                passed = False
                hint = "Keep the quantity slider’s maximum at 10 for every selection."
                break

    result = make_test("quantity-max", "The maximum quantity is 10.", passed, hint)
    return result


def check_quantity_step(slider):
    """The quantity slider moves in steps of 1."""
    # The slider moves one item at a time when no step is given.
    passed = True
    hint = "Make the quantity slider move in steps of 1."
    if slider.get("step", 1) != 1:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("step", 1) != 1:
                passed = False
                hint = "Keep the quantity slider’s step size at 1 for every selection."
                break

    result = make_test("quantity-step", "The quantity slider moves in steps of 1.", passed, hint)
    return result


def check_price_placement(slider):
    """The price slider appears under “Set the Unit Price.”"""
    # Check the heading and make sure readers can always use the slider.
    passed = True
    hint = "Add a working price slider under “Set the Unit Price.”"
    if not slider or slider["section"] != "set the unit price":
        passed = False
    elif not slider["variable"] or slider.get("disabled"):
        passed = False
    else:
        for sample in slider["samples"]:
            if not sample["visible"] or sample.get("disabled"):
                passed = False
                hint = "Keep the price slider available for every selection."
                break

    result = make_test("price-placement", "The price slider appears under “Set the Unit Price.”", passed, hint)
    return result


def check_price_start(slider):
    """The price slider starts at $5."""
    # Read the price before the reader touches the slider.
    passed = True
    if slider.get("value") != 5:
        passed = False

    hint = "Start the price slider at $5."
    result = make_test("price-value", "The price slider starts at $5.", passed, hint)
    return result


def check_price_min(slider):
    """The minimum price is $1."""
    # Check the lowest price on opening and after moving either slider.
    passed = True
    hint = "Set the minimum price to $1."
    if slider.get("min") != 1:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("min") != 1:
                passed = False
                hint = "Keep the price slider’s minimum at $1 for every selection."
                break

    result = make_test("price-min", "The minimum price is $1.", passed, hint)
    return result


def check_price_max(slider):
    """The maximum price is $20."""
    # Check the highest price before and after moving the sliders.
    passed = True
    hint = "Set the maximum price to $20."
    if slider.get("max") != 20:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("max") != 20:
                passed = False
                hint = "Keep the price slider’s maximum at $20 for every selection."
                break

    result = make_test("price-max", "The maximum price is $20.", passed, hint)
    return result


def check_price_step(slider):
    """The price slider moves in steps of $1."""
    # The price changes by one dollar when no step is given.
    passed = True
    hint = "Make the price slider move in steps of $1."
    if slider.get("step", 1) != 1:
        passed = False
    else:
        for sample in slider["samples"]:
            if sample.get("step", 1) != 1:
                passed = False
                hint = "Keep the price slider’s step size at $1 for every selection."
                break

    result = make_test("price-step", "The price slider moves in steps of $1.", passed, hint)
    return result


def check_independent_price(article):
    """Changing the quantity does not change the selected price."""
    # Moving the quantity slider writes to its variable. The price needs its own variable.
    passed = True
    if article["control_count"] != 2:
        passed = False
    elif article["quantity"]["variable"] == article["price"]["variable"]:
        passed = False

    hint = "Give the price its own slider so changing the quantity keeps the price unchanged."
    result = make_test("independent-price", "Changing the quantity keeps the selected price.", passed, hint)
    return result


def check_independent_quantity(article):
    """Changing the price does not change the selected quantity."""
    # If both sliders share one variable, moving the price slider overwrites the quantity.
    passed = True
    if article["control_count"] != 2:
        passed = False
    elif article["price"]["variable"] == article["quantity"]["variable"]:
        passed = False

    hint = "Give the quantity its own slider so changing the price keeps the quantity unchanged."
    result = make_test("independent-quantity", "Changing the price keeps the selected quantity.", passed, hint)
    return result


def check_displayed_quantity(samples):
    """The displayed quantity matches the quantity slider."""
    # At each selection, find a quantity display showing the selected number of items.
    passed = True
    for (quantity, price), page in samples.items():
        found = False
        for number in page["quantity"].values():
            if abs(number - quantity) < TOLERANCE:
                found = True
                break
        if not found:
            passed = False
            break

    hint = "Show the quantity selected on the quantity slider."
    label = "The displayed quantity matches the quantity slider."
    result = make_test("display-quantity", label, passed, hint)
    return result


def check_displayed_price(samples):
    """The displayed unit price matches the price slider."""
    # Look for the selected price even when the reader changes the quantity.
    passed = True
    for (quantity, price), page in samples.items():
        found = False
        for number in page["price"].values():
            if abs(number - price) < TOLERANCE:
                found = True
                break
        if not found:
            passed = False
            break

    hint = "Show the price selected on the price slider."
    label = "The displayed unit price matches the price slider."
    result = make_test("display-price", label, passed, hint)
    return result


def check_total(samples, both_shown):
    """The total cost equals the selected quantity multiplied by the unit price."""
    # Compare each nonempty basket with the cost of buying that many items.
    passed = True
    for (quantity, price), page in samples.items():
        if quantity == 0:
            continue

        expected_cost = quantity * price
        found = False
        for display_id, amount in page["total"].items():
            if abs(amount - expected_cost) >= TOLERANCE:
                continue
            # One item costs the unit price. Readers still need a separate total.
            if both_shown and not has_separate_inputs(page, display_id):
                continue
            found = True
            break
        if not found:
            passed = False
            break

    hint = "Multiply the selected quantity by the selected unit price to show the total cost."
    label = "The total cost equals the quantity multiplied by the unit price."
    result = make_test("reactive-results", label, passed, hint)
    return result


def check_zero_total(samples, both_shown):
    """The total cost is $0 when the quantity is 0."""
    # A calculator may show a special display when the basket is empty.
    passed = True
    for price in range(1, 21):
        page = samples[0, price]
        found = False
        if both_shown:
            for display_id, amount in page["zero"].items():
                if abs(amount) < TOLERANCE and has_separate_inputs(page, display_id):
                    found = True
                    break
        else:
            # Even if a slider value is missing, we can still grade the cost.
            for display_id, amount in page["possible_totals"].items():
                if abs(amount) < TOLERANCE and display_id in page["matches_total"]:
                    found = True
                    break
        if not found:
            passed = False
            break

    hint = "Show $0 for the total when the quantity is 0."
    result = make_test("zero-total", "The total cost is $0 when the quantity is 0.", passed, hint)
    return result


def check_quantity_updates_total(samples):
    """Changing the quantity immediately updates the total cost."""
    # Add one item without changing the price. The total must change.
    passed = True
    for (quantity, price), current in samples.items():
        if quantity == 0:
            continue
        previous = samples[quantity - 1, price]
        if not total_changed(previous, current):
            passed = False
            break

    hint = "Update the total cost whenever the quantity changes."
    label = "Changing the quantity immediately updates the total cost."
    result = make_test("quantity-updates-total", label, passed, hint)
    return result


def check_price_updates_total(samples):
    """Changing the unit price immediately updates the total cost."""
    # Raise the price by one dollar. The cost should change unless the basket is empty.
    passed = True
    for (quantity, price), current in samples.items():
        if quantity == 0 or price == 1:
            continue
        previous = samples[quantity, price - 1]
        if not total_changed(previous, current):
            passed = False
            break

    hint = "Update the total cost whenever the price changes for a nonzero quantity."
    label = "Changing the unit price immediately updates the total cost."
    result = make_test("price-updates-total", label, passed, hint)
    return result


def check_result_placement(samples, sections):
    """The quantity, unit price, and total cost remain visible under “Review Your Total.”"""
    # Only place a specific field when we can identify it across all selections.
    # A wrong formula already gets its own feedback.
    fields = []
    for field in ["quantity", "price", "total"]:
        always_present = True
        for page in samples.values():
            if not page[field]:
                always_present = False
                break
        if always_present:
            fields.append(field)

    passed = True
    for page in samples.values():
        in_review = []
        for display_id in page["numbers"]:
            if sections[display_id] == "review your total":
                in_review.append(display_id)
        if len(in_review) < 3:
            passed = False
            break

        for field in fields:
            found = False
            for display_id in page[field]:
                if display_id in in_review:
                    found = True
                    break
            if not found:
                passed = False
                break
        if not passed:
            break

    hint = "Keep the quantity, unit price, and total visible under “Review Your Total.”"
    label = "The quantity, unit price, and total remain visible under “Review Your Total.”"
    result = make_test("placement", label, passed, hint)
    return result


def has_separate_inputs(page, total_id):
    """Find three different displays even when two numbers happen to be equal."""
    for quantity_id in page["quantity"]:
        if quantity_id == total_id:
            continue
        for price_id in page["price"]:
            if price_id != total_id and price_id != quantity_id:
                return True
    return False


def total_changed(before, after):
    """A wrong formula can still respond to the slider."""
    for display_id, old_amount in before["possible_totals"].items():
        if display_id in after["numbers"]:
            new_amount = after["numbers"][display_id]
            if new_amount != old_amount:
                return True
        else:
            # A conditional can replace one total display with another.
            for new_amount in after["possible_totals"].values():
                if new_amount != old_amount:
                    return True
    return False


def heading_text(node):
    if node.get("type") == "textnode":
        return node["value"]
    parts = []
    for child in node.get("children", []):
        parts.append(heading_text(child))
    heading = " ".join(parts)
    return heading


def read_article(ast, article, platform):
    """Remember the heading above each slider and number, even if the author renamed variables."""
    sections = {}
    variables = set()
    ranges = {}
    heading = ""
    pending = [(ast, 0)]
    count = 0
    while pending:
        node, depth = pending.pop()
        count += 1
        if count > 3000 or depth > 60 or not isinstance(node, dict):
            raise ValueError("Invalid article structure.")
        properties = node.get("properties", {})
        for key in properties:
            name = key.lower()
            if name in ("style", "class", "classname", "hidden", "inert", "aria-hidden"):
                raise ValueError("Use visible, unstyled components.")
            if name.startswith("on") or name == "dangerouslysetinnerhtml":
                raise ValueError("Custom event handlers and HTML are unavailable.")

        component = node.get("name", "").lower().replace("-", "")
        if component in ("h1", "h2"):
            heading = heading_text(node).strip().lower()
        sections[node["id"]] = heading
        if node.get("type") == "var":
            variables.add(properties["name"]["value"])
        if component == "range":
            ranges[node["id"]] = properties.get("value", {})

        # Visit the children from top to bottom in the article.
        for child in reversed(node.get("children", [])):
            pending.append((child, depth + 1))

    first_page = render_calculator(ast, [{}], platform)[0]
    sliders = []
    for control in first_page["controls"]:
        control_id = control["id"]
        if control_id not in ranges:
            continue
        slider = slider_settings(control)
        slider["section"] = sections[control_id]
        slider["samples"] = []
        slider["variable"] = None
        value = ranges[control_id]
        if value.get("type") == "variable" and value["value"] in variables:
            slider["variable"] = value["value"]
        sliders.append(slider)

    article["sections"] = sections
    article["control_count"] = len(first_page["controls"])
    article["quantity"] = find_slider(sliders, 0, 10, "choose your quantity")
    article["price"] = find_slider(sliders, 1, 20, "set the unit price")
    article["samples"] = {}


def slider_settings(control):
    # Python counts True as 1 and False as 0. They are not numbers on an Idyll slider.
    settings = control.copy()
    for key in ("value", "min", "max", "step"):
        if isinstance(settings.get(key), bool):
            settings[key] = None
    return settings


def find_slider(sliders, minimum, maximum, heading):
    # Try the range first so a misplaced slider gets a placement hint.
    for slider in sliders:
        if slider.get("min") == minimum and slider.get("max") == maximum:
            return slider
    for slider in sliders:
        if slider["section"] == heading:
            return slider
    return None


def try_all_selections(ast, article, platform):
    """Record the visible numbers and slider settings for every shopping basket."""
    quantity_slider = article["quantity"]
    price_slider = article["price"]
    quantity_name = quantity_slider["variable"]
    price_name = price_slider["variable"]
    choices = []
    for quantity in range(11):
        for price in range(1, 21):
            choices.append({quantity_name: quantity, price_name: price})

    pages = render_calculator(ast, choices, platform)
    for choice, page in zip(choices, pages, strict=True):
        for control in page["controls"]:
            settings = slider_settings(control)
            if control["id"] == quantity_slider["id"]:
                quantity_slider["samples"].append(settings)
            if control["id"] == price_slider["id"]:
                price_slider["samples"].append(settings)

        quantity = choice[quantity_name]
        price = choice[price_name]
        article["samples"][quantity, price] = page

    identify_displays(article["samples"], quantity_name, price_name)


def identify_displays(samples, quantity_name, price_name):
    """Find which numbers follow which sliders, without relying on labels or display order."""
    wrong_quantity = set()
    wrong_price = set()
    wrong_total = set()
    wrong_zero = set()

    # A fixed number can match by chance. A real readout must follow its inputs
    # every time it is visible, even if another readout replaces it at zero.
    for (quantity, price), page in samples.items():
        page["numbers"] = {}
        page["matches_total"] = set()
        for display in page["displays"]:
            display_id = display["id"]
            number = display["value"]
            reads_quantity = quantity_name in display["reads"]
            reads_price = price_name in display["reads"]
            if number is not None:
                page["numbers"][display_id] = number

            if not reads_quantity or number is None or abs(number - quantity) >= TOLERANCE:
                wrong_quantity.add(display_id)
            if not reads_price or number is None or abs(number - price) >= TOLERANCE:
                wrong_price.add(display_id)

            # A zero total needs only the quantity. Other totals need both inputs.
            if quantity == 0:
                if not reads_quantity or number is None or abs(number) >= TOLERANCE:
                    wrong_zero.add(display_id)
                else:
                    page["matches_total"].add(display_id)
            else:
                expected_cost = quantity * price
                if not reads_quantity or not reads_price:
                    wrong_total.add(display_id)
                elif number is None or abs(number - expected_cost) >= TOLERANCE:
                    wrong_total.add(display_id)
                else:
                    page["matches_total"].add(display_id)

    for page in samples.values():
        page["quantity"] = {}
        page["price"] = {}
        page["total"] = {}
        page["zero"] = {}
        page["possible_totals"] = {}
        for display_id, number in page["numbers"].items():
            if display_id not in wrong_quantity:
                page["quantity"][display_id] = number
            if display_id not in wrong_price:
                page["price"][display_id] = number
            if display_id in page["matches_total"]:
                if display_id not in wrong_total:
                    page["total"][display_id] = number
                if display_id not in wrong_zero:
                    page["zero"][display_id] = number

            # Count an incorrect result when checking if the total changes.
            if display_id in page["total"]:
                page["possible_totals"][display_id] = number
            elif display_id in wrong_quantity and display_id in wrong_price:
                page["possible_totals"][display_id] = number
