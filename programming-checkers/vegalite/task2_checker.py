"""Execute the linked explorer across slider and month-brush states."""
import json
import os
from pathlib import Path
import subprocess

from vega_task import SALES_DATA
from ..shared.results import make_test, summarize


def check(result, task_id, *, source=None, platform=None):
    # One compiled picture cannot establish linkage. Execute the submitted
    # JSON in the pinned runtime and inspect its actual changing dataflow.
    if result.get("ok") is not True:
        return summarize(task_id, [make_test("compiles", "Chart compiles and executes", False, "Fix the Vega-Lite compilation error.")])
    try:
        specification = json.loads(source if source is not None else result.get("source", ""))
        root = Path(platform or os.environ.get("CROWDCODE_PLATFORM_ROOT", Path(__file__).resolve().parents[2] / "crowdsource-code-platform")).resolve()
        completed = subprocess.run(
            ["node", "--max-old-space-size=192", str(Path(__file__).with_name("linked_runtime.cjs"))],
            input=json.dumps({"spec": specification, "data": SALES_DATA, "platform": str(root)}),
            text=True, capture_output=True, timeout=20, check=False,
        )
        output = json.loads(completed.stdout)
        if completed.returncode or not isinstance(output.get("tests"), list):
            raise ValueError(output.get("error") or "The interaction checker stopped unexpectedly.")
        summary = summarize(task_id, output["tests"])
        summary["runtime_cases"] = output.get("runtime_cases", 0)
        return summary
    except (ValueError, TypeError, AttributeError, OSError, subprocess.TimeoutExpired) as error:
        return summarize(task_id, [make_test("runtime", "Interactive chart evaluation", False, str(error))])
