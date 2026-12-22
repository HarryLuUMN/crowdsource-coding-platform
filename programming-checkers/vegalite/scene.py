"""Read the titles, points and bars that Vega actually drew."""

import re

from ..shared.charts import number


def panel_titles(scene, panel=None):
    """Find the chart and axis titles inside a single panel, or the whole chart."""
    titles = []
    for item in scene["titles"]:
        if panel and panel.get("name") not in item["parents"]:
            continue
        if not item["text"].strip():
            continue

        if item["role"] == "title-text":
            title = "title"
        else:
            # Vega prefixes the scale with the panel name, for example 'plot_x'.
            scale = item.get("scale", "")
            title = scale.split("_")[-1]
            if title not in ("x", "y"):
                continue
        if title not in titles:
            titles.append(title)
    return titles


def vega_number(value):
    """Match Vega's number conversion for control values and mark properties."""
    # JavaScript reads a one-item list like [120] as the string "120".
    while isinstance(value, list):
        if len(value) == 0:
            return 0
        if len(value) > 1:
            return None
        value = value[0]
        if isinstance(value, bool):
            return None
    if value is None:
        return 0
    if isinstance(value, str) and not value.strip():
        return 0
    try:
        converted = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not number(converted):
        return None
    return converted


def style_number(item, key, default):
    """Missing or null style properties use Vega's default for that property."""
    if item.get(key) is None:
        return default
    value = vega_number(item[key])
    if value is None:
        return 0
    return value


def paint_opacity(item, paint):
    """Combine the transparency in a color with its fill or outline opacity."""
    if item.get(paint) in (None, "", "none", "transparent"):
        return 0
    alpha = item.get(paint + "Alpha")
    if not number(alpha):
        return 0
    opacity = alpha * style_number(item, paint + "Opacity", 1)
    return opacity


def visible_paint(item):
    """A transparent interior can still have a visible outline."""
    if style_number(item, "opacity", 1) <= 0:
        return False
    if paint_opacity(item, "fill") > 0:
        return True
    if style_number(item, "strokeWidth", 0) > 0 and paint_opacity(item, "stroke") > 0:
        return True
    return False


def rectangle(item):
    """Record where Vega placed a bar and whether it has visible paint."""
    bar = {}
    for key in ("x", "y", "width", "height"):
        if key in item:
            bar[key] = item[key]
    bar["painted"] = visible_paint(item)
    return bar


def read_point(item):
    """Keep the sales record separate from the values plotted on each axis."""
    point = item["datum"].copy()
    point.update(item["channels"])
    if item.get("fill") and item["fill"] != "transparent":
        point["color"] = item["fill"]
        opacity = style_number(item, "fillOpacity", 1)
    else:
        if "stroke" in item:
            point["color"] = item["stroke"]
        opacity = style_number(item, "strokeOpacity", 1)
    point["alpha"] = style_number(item, "opacity", 1) * opacity
    point["painted"] = visible_paint(item)
    point["size"] = style_number(item, "size", 0)
    point["positioned"] = number(item.get("x")) and number(item.get("y"))
    return point


def tooltip_numbers(value):
    """Collect numbers from single values, formatted amounts and multi-field tooltips."""
    numbers = []
    if number(value):
        numbers.append(value)
    elif isinstance(value, str):
        # A formatted amount such as '$1,200.00' represents 1200.
        amount = re.sub(r"[^0-9.\-]", "", value)
        try:
            amount = float(amount)
        except ValueError:
            return numbers
        if number(amount):
            numbers.append(amount)
    elif isinstance(value, dict):
        for field in value.values():
            numbers.extend(tooltip_numbers(field))
    elif isinstance(value, list):
        for entry in value:
            numbers.extend(tooltip_numbers(entry))
    return numbers


def read_bar(item):
    """Identify category and amount for either horizontal or vertical bars."""
    bar = rectangle(item)
    channels = item["channels"]
    x = channels.get("x")
    if isinstance(x, str):
        bar["category"] = x
    elif "y" in channels:
        bar["category"] = channels["y"]
    if number(x):
        bar["total"] = x
    elif "y" in channels:
        bar["total"] = channels["y"]
    bar["tooltip"] = tooltip_numbers(item.get("tooltip"))
    return bar
