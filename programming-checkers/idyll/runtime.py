"""Ask the bounded Idyll renderer what appears at each requested input setting."""

from pathlib import Path

from ..integration import _node, _platform_root


RENDERER = Path(__file__).resolve().parents[1] / "scripts" / "idyll" / "render.cjs"


def render_calculator(ast, choices, platform=None):
    request = {"mode": "calculator", "ast": ast, "choices": choices}
    frames = _node(RENDERER, request, _platform_root(platform))
    if isinstance(frames, dict):
        raise ValueError(frames["error"])
    return frames


def render_story(ast, choices, platform=None, data=None):
    if data is None:
        from vega_task import SALES_DATA
        data = SALES_DATA
    request = {"mode": "story", "ast": ast, "choices": choices, "data": data}
    frames = _node(RENDERER, request, _platform_root(platform))
    if isinstance(frames, dict):
        raise ValueError(frames["error"])
    return frames
