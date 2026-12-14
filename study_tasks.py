"""The participant catalog and checker dispatch share one task manifest."""

import json
from pathlib import Path

CHECKERS = Path(__file__).resolve().parent / "programming-checkers"
LANGUAGES = {"vegalite": ("vega-lite", "Vega-Lite"), "penrose": ("penrose", "Penrose"), "idyll": ("idyll", "Idyll")}


def _catalog():
    tasks = json.loads((CHECKERS / "tasks.json").read_text())["tasks"]
    descriptions = json.loads((CHECKERS / "descriptions.json").read_text())
    registry = json.loads((CHECKERS / "registry.json").read_text())
    if {task["id"] for task in tasks} != registry.keys() or descriptions.keys() != registry.keys():
        raise ValueError("Study tasks, descriptions and checker IDs must match")
    catalog = {}
    for task in tasks:
        dsl, label = LANGUAGES[task["dsl"]]
        group = catalog.setdefault(dsl, {"label": label, "tasks": []})
        number = len(group["tasks"]) + 1
        group["tasks"].append({
            "id": task["id"], "difficulty": task["difficulty"],
            "label": f"Task {number:02} — {task['title']}",
            **descriptions[task["id"]],
        })
    return catalog


DSL_TASK_CATALOG = _catalog()
TASK_DSL = {task["id"]: dsl for dsl, entry in DSL_TASK_CATALOG.items() for task in entry["tasks"]}
LEGACY_TASK_DSL = {
    "stockinette-swatch-v1": "knitscript",
    "vega-lite-sales-v1": "vega-lite",
    "idyll-playground-v1": "idyll",
    "penrose-playground-v1": "penrose",
}


def validate_task_dsl(task_id, dsl):
    if not isinstance(task_id, str):
        raise ValueError("task_id must be a string")
    expected = TASK_DSL.get(task_id) or LEGACY_TASK_DSL.get(task_id)
    if expected is None and task_id != "playground":
        raise ValueError("Unknown task")
    if task_id in TASK_DSL and dsl is None:
        raise ValueError("dsl is required for this task")
    if dsl is not None and (not isinstance(dsl, str) or dsl != expected):
        raise ValueError("Task does not belong to the selected DSL")
