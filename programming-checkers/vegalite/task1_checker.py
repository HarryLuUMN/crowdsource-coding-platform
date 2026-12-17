"""Category sales totals rendered as bars."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess

from vega_task import SALES_DATA
from ..shared.charts import number
from ..shared.results import make_test, summarize


def check(result, task_id, *, source=None, platform=None):
    # Three hard-coded bars could mimic the totals. Verify the original data
    # declaration as well as the compiler's evaluated visual evidence.
    try:
        spec = json.loads(source if source is not None else result.get("source", ""))
        supplied_data = spec.get("data") == {"url": "/sales-data.json"}
        def inline_data(node):
            if isinstance(node, list):
                return any(inline_data(child) for child in node)
            if not isinstance(node, dict):
                return False
            return "datasets" in node or (isinstance(node.get("data"), dict) and "values" in node["data"]) or any(inline_data(child) for child in node.values())
        supplied_data = supplied_data and not inline_data(spec)
    except (ValueError, TypeError, AttributeError):
        supplied_data = False
    if not supplied_data:
        return summarize(task_id, [make_test("supplied-data", "Sales data", False, "Load the sales data from /sales-data.json.")])
    marks = result.get("evidence", {}).get("marks", [])
    bars = [mark for mark in marks if mark.get("type") == "rect"]
    tests = [
        make_test("compiles", "Your chart runs without errors.", result.get("ok"), "Fix the error shown in Console output."),
        make_test("mark", "Your chart uses bars to show sales.", bars and len(bars) == len(marks), "Show sales using bars."),
    ]
    if not bars:
        return summarize(task_id, tests)
    # Read category and amount separately so a wrong total does not also
    # flag the number of bars. Either horizontal or vertical bars work.
    totals = Counter()
    for row in SALES_DATA:
        totals[row["category"]] += row["sales"]
    observed = {category: [] for category in totals}
    for mark in bars:
        channels = mark.get("channels", {})
        x = channels.get("x", channels.get("xc"))
        y = channels.get("y", channels.get("yc"))
        category, value = (x, y) if isinstance(x, str) else (y, x)
        if isinstance(category, str) and category in observed:
            observed[category].append(round(value, 6) if number(value) else None)
    for category, values in observed.items():
        tests.append(make_test(f"bar-{category.lower()}", f"There is exactly one bar for {category}.",
                               len(values) == 1, f"Show exactly one bar for {category}."))
    for category, total in totals.items():
        if len(observed[category]) != 1:
            continue
        tests.append(make_test(f"total-{category.lower()}", f"The {category} bar shows total sales of ${total}.",
                               observed[category] == [total], f"Add up sales for {category} to show ${total}."))
    # The normal compiler evidence omits fillOpacity/strokeOpacity. A bounded
    # scenegraph pass verifies that at least one paint channel is visible.
    if result.get("ok") is True:
        try:
            root = Path(platform or os.environ.get("CROWDCODE_PLATFORM_ROOT", Path(__file__).resolve().parents[2] / "crowdsource-code-platform")).resolve()
            completed = subprocess.run(
                ["node", "--max-old-space-size=192", str(Path(__file__).with_name("linked_runtime.cjs"))],
                input=json.dumps({"mode": "easy", "spec": spec, "data": SALES_DATA, "platform": str(root)}),
                text=True, capture_output=True, timeout=20, check=False,
            )
            output = json.loads(completed.stdout)
            rendered = output.get("tests", [])
            if completed.returncode or not rendered:
                raise ValueError("Missing chart result.")
            tests.extend(rendered)
        except (ValueError, TypeError, OSError, subprocess.TimeoutExpired):
            tests.append(make_test("runtime", "Chart preview", False, "We could not check your chart. Try running it again."))
    return summarize(task_id, tests)
