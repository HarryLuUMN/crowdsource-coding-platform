"""Category sales totals rendered as bars."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess

from vega_task import SALES_DATA
from ..shared.charts import chart_checks, number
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
    marks = result.get("evidence", {}).get("marks", [])
    bars = [mark for mark in marks if mark.get("type") == "rect"]
    observed = []
    # Evaluated position channels accept either orientation and legitimate
    # aggregate aliases; there is no reference-answer source comparison.
    for mark in bars:
        channels = mark.get("channels", {})
        x, y = channels.get("x"), channels.get("y")
        if isinstance(x, str) and number(y):
            observed.append((x, round(y, 6)))
        elif isinstance(y, str) and number(x):
            observed.append((y, round(x, 6)))
    totals = Counter()
    for row in SALES_DATA:
        totals[row["category"]] += row["sales"]
    expected = Counter((category, total) for category, total in totals.items())
    # Numerically correct rectangles must also be visible and separated.
    visible = (len({mark.get("appearance", {}).get("x") for mark in bars}) > 1 or len({mark.get("appearance", {}).get("y") for mark in bars}) > 1) and all(mark.get("appearance", {}).get("width", 0) > 0 and mark.get("appearance", {}).get("height", 0) > 0 and mark.get("appearance", {}).get("opacity", 1) > 0 for mark in bars)
    tests = chart_checks(result, task_id, bars, observed, expected, visible)["tests"]
    tests.insert(1, make_test("supplied-data", "Supplied sales dataset", supplied_data, "Load /sales-data.json rather than supplying precomputed bars."))
    # The normal compiler evidence omits fillOpacity/strokeOpacity. A bounded
    # scenegraph pass verifies that at least one paint channel is visible.
    if result.get("ok") is True and supplied_data:
        try:
            root = Path(platform or os.environ.get("CROWDCODE_PLATFORM_ROOT", Path(__file__).resolve().parents[2] / "crowdsource-code-platform")).resolve()
            completed = subprocess.run(
                ["node", "--max-old-space-size=192", str(Path(__file__).with_name("linked_runtime.cjs"))],
                input=json.dumps({"mode": "easy", "spec": spec, "data": SALES_DATA, "platform": str(root)}),
                text=True, capture_output=True, timeout=20, check=False,
            )
            output = json.loads(completed.stdout)
            paint = next((test for test in output.get("tests", []) if test["id"] == "visible-bars"), None)
            if completed.returncode or paint is None:
                raise ValueError("Could not verify the rendered bar paint.")
            tests.append(paint)
        except (ValueError, TypeError, OSError, subprocess.TimeoutExpired) as error:
            tests.append(make_test("visible-bars", "Visible category bars", False, str(error)))
    return summarize(task_id, tests)
