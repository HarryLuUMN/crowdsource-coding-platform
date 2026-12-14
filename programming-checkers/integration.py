"""Dispatch compiled platform results without recompiling participant source.

Unknown task IDs raise ValueError so a stale task catalog fails visibly. Invalid
submissions and runner failures instead return the frontend's normal check shape.
"""

import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PACKAGE = __package__ or "crowd_checker_units"
SOURCE_REQUIRED = {"vega-lite-bar-v1", "vega-lite-linked-sales-v1", "penrose-regions-v1"}
CHECK_ERRORS = (ValueError, TypeError, KeyError, AttributeError, IndexError,
                OSError, RuntimeError, OverflowError, ImportError, subprocess.TimeoutExpired)


def _platform_root(platform=None):
    return Path(platform or os.environ.get("CROWDCODE_PLATFORM_ROOT")
                or os.environ.get("CROWDCODE_PLATFORM")
                or ROOT.parent / "crowdsource-code-platform").resolve()


def _task_entry(task_id):
    tasks = {task["id"]: task for task in json.loads((ROOT / "tasks.json").read_text())["tasks"]}
    registry = json.loads((ROOT / "registry.json").read_text())
    if task_id not in tasks or task_id not in registry:
        raise ValueError("Choose one of the six current task IDs in tasks.json.")
    relative = registry[task_id]
    checker_path = (ROOT / relative).resolve()
    if not checker_path.is_relative_to(ROOT) or not checker_path.is_file():
        raise ValueError("Checker registry paths must refer to files in this repository.")
    return tasks[task_id], relative, checker_path


def _node(script, payload, platform, *arguments):
    # Reuse the application's pinned Node dependencies, without installing more.
    environment = {**os.environ, "NODE_PATH": str(platform / "node_modules")}
    child = subprocess.run(
        ["node", "--max-old-space-size=256", str(script), *map(str, arguments)],
        input=json.dumps(payload), text=True, capture_output=True,
        cwd=platform, env=environment, timeout=45, check=False,
    )
    if child.returncode or not child.stdout.strip():
        raise RuntimeError((child.stderr or child.stdout or "No compiler result.")[-2000:])
    return json.loads(child.stdout)


def _load_checker(relative):
    # This also supports a checkout whose directory contains hyphens.
    if PACKAGE not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            PACKAGE, ROOT / "__init__.py", submodule_search_locations=[str(ROOT)],
        )
        package = importlib.util.module_from_spec(spec)
        sys.modules[PACKAGE] = package
        spec.loader.exec_module(package)
    return importlib.import_module(PACKAGE + "." + ".".join(Path(relative).with_suffix("").parts))


def _summarize(task_id, tests):
    # Refuse malformed units rather than letting an empty rubric pass.
    if (not isinstance(tests, list) or not tests
            or any(not isinstance(test, dict)
                   or not isinstance(test.get("passed"), bool)
                   or any(not isinstance(test.get(key), str) or not test[key]
                          for key in ("id", "label", "message")) for test in tests)):
        raise ValueError("Return nonempty test units with IDs, labels, messages, and boolean passed values.")
    if len({test["id"] for test in tests}) != len(tests):
        raise ValueError("Checker test IDs must be unique.")
    count = sum(test["passed"] for test in tests)
    return {"task_id": task_id, "passed": count == len(tests), "passed_count": count,
            "total_count": len(tests), "tests": tests}


def _failure(task_id, error):
    message = str(error) or type(error).__name__
    output = _summarize(task_id, [{"id": "execution", "label": "Compile and check safely",
                                  "passed": False, "message": message}])
    output["error"] = {"type": type(error).__name__, "message": message}
    return output


def check_task(task_id, result, *, source=None, platform=None):
    """Return UI-compatible checks for a result from the existing DSL compiler.

    Pass the exact source used to compile result. It may instead be retained in
    result['source']; indexed Penrose and Vega provenance checks require it.
    platform is the application's root, used for its trusted runtime dependencies.
    """
    task, relative, checker_path = _task_entry(task_id)
    try:
        if not isinstance(result, dict) or type(result.get("ok")) is not bool:
            raise ValueError("Supply a compiled result with a boolean ok field.")
        if not result["ok"]:
            error = result.get("error")
            message = error.get("message") if isinstance(error, dict) else error
            raise ValueError(message or "Compilation failed.")
        if source is None:
            source = result.get("source")
        if task_id in SOURCE_REQUIRED and (
                not isinstance(source, str) or not source.strip() or len(source) > 100000):
            raise ValueError("Provide the exact compiled source via source=source or result['source'] for this task.")
        platform = _platform_root(platform)
        if str(platform) not in sys.path:
            sys.path.insert(0, str(platform))
        if task["dsl"] == "idyll":
            from vega_task import SALES_DATA
            if not isinstance(result.get("ast"), dict):
                raise ValueError("The compiled Idyll result must contain an AST.")
            tests = _node(ROOT / "scripts" / "run_idyll_check.cjs",
                          {"ast": result["ast"], "data": SALES_DATA}, platform, checker_path)
            checked = {}
        else:
            if not isinstance(result.get("evidence"), dict):
                raise ValueError("The compiled result must contain DSL evidence.")
            if task["dsl"] == "vegalite" and any(
                    not isinstance(result["evidence"].get(key), list)
                    or any(not isinstance(item, dict) for item in result["evidence"][key])
                    for key in ("marks", "titles")):
                raise ValueError("The compiled Vega-Lite evidence must contain mark and title records.")
            checked = _load_checker(relative).check(result, task_id, source=source, platform=platform)
            tests = checked["tests"]
        output = _summarize(task_id, tests)
        output["error"] = None
        if "runtime_cases" in checked:
            output["runtime_cases"] = checked["runtime_cases"]
        return output
    except CHECK_ERRORS as error:
        return _failure(task_id, error)
