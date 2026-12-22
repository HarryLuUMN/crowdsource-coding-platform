"""Exercise the Task Book checks against the same sales data used by the site."""
import json
from pathlib import Path
import unittest

from server import evaluate_source


def example(level):
    path = Path(__file__).parent / "fixtures/current/vegalite" / f"{level}.json"
    return json.loads(path.read_text())


def failures(spec, level="hard"):
    task = "vega-lite-bar-v1" if level == "easy" else "vega-lite-linked-sales-v1"
    _, result = evaluate_source(json.dumps(spec), task)
    return {test["id"] for test in result["check"]["tests"] if not test["passed"]}


class VegaTaskBookTests(unittest.TestCase):
    def test_no_bars_does_not_report_unmeasurable_bar_totals(self):
        spec = example("easy")
        spec["mark"] = "point"
        self.assertEqual(failures(spec, "easy"), {"mark"})

    def test_one_changed_category_total(self):
        for category in ("Books", "Games", "Music"):
            with self.subTest(category=category):
                spec = example("easy")
                spec["transform"] = [{"filter": f"datum.category !== '{category}' || datum.sales > 120"}]
                self.assertEqual(failures(spec, "easy"), {"total-" + category.lower()})

    def test_one_missing_category(self):
        for category in ("Books", "Games", "Music"):
            with self.subTest(category=category):
                spec = example("easy")
                spec["transform"] = [{"filter": f"datum.category !== '{category}'"}]
                self.assertIn("bar-" + category.lower(), failures(spec, "easy"))

    def test_transparent_bars(self):
        spec = example("easy")
        spec["mark"] = {"type": "bar", "fillOpacity": 0}
        self.assertEqual(failures(spec, "easy"), {"visible-bars"})

    def test_overlapping_bars(self):
        spec = example("easy")
        spec["mark"] = {"type": "bar", "size": 100}
        self.assertEqual(failures(spec, "easy"), {"separate-bars"})

    def test_missing_title(self):
        for axis in ("x", "y"):
            spec = example("easy")
            spec["encoding"][axis]["title"] = None
            self.assertEqual(failures(spec, "easy"), {axis + "-title"})
        spec = example("easy")
        del spec["title"]
        self.assertEqual(failures(spec, "easy"), {"chart-title"})

    def test_individual_slider_settings(self):
        for field, value in (("min", 10), ("max", 200), ("step", 5)):
            spec = example("hard")
            spec["params"][0]["bind"][field] = value
            self.assertEqual(failures(spec), {"slider-" + field})
        spec = example("hard")
        spec["params"][0]["value"] = 110
        self.assertEqual(failures(spec), {"slider-default"})

    def test_titles_belong_to_their_own_charts(self):
        for index, name in enumerate(("scatter", "bar")):
            spec = example("hard")
            del spec["vconcat"][index]["title"]
            self.assertEqual(failures(spec), {name + "-title"})
            spec = example("hard")
            spec["vconcat"][index]["encoding"]["y"]["title"] = None
            self.assertEqual(failures(spec), {name + "-axes"})

    def test_points_placed_at_wrong_prices(self):
        spec = example("hard")
        spec["vconcat"][0]["encoding"]["y"]["field"] = "month_number"
        self.assertEqual(failures(spec), {"price"})

    def test_wrong_month_number(self):
        spec = example("hard")
        spec["transform"][0]["calculate"] = "utcmonth(toDate(datum.month))"
        self.assertIn("month", failures(spec))

    def test_colors_without_optional_fading(self):
        spec = example("hard")
        self.assertNotIn("opacity", spec["vconcat"][0]["encoding"])
        self.assertFalse(failures(spec))
        del spec["vconcat"][0]["encoding"]["color"]
        self.assertEqual(failures(spec), {"category-colors"})

    def test_months_can_be_dates_or_labels(self):
        for kind, unit in [("temporal", None), ("temporal", "month"), ("ordinal", None)]:
            with self.subTest(kind=kind, unit=unit):
                spec = example("hard")
                axis = {"field": "month", "type": kind, "title": "Month"}
                if unit:
                    axis["timeUnit"] = unit
                spec["vconcat"][0]["encoding"]["x"] = axis
                self.assertFalse(failures(spec))

    def test_hover(self):
        spec = example("hard")
        del spec["vconcat"][1]["encoding"]["tooltip"]
        self.assertEqual(failures(spec), {"tooltip"})

    def test_clear(self):
        spec = example("hard")
        spec["vconcat"][0]["params"][0]["select"]["clear"] = False
        self.assertEqual(failures(spec), {"clear"})

    def test_wrong_selection_direction(self):
        spec = example("hard")
        spec["vconcat"][0]["params"][0]["select"]["encodings"] = ["y"]
        self.assertIn("brush-target", failures(spec))

    def test_minimum_includes_equal_prices(self):
        spec = example("hard")
        spec["transform"][1]["filter"] = "datum.sales > threshold"
        issues = failures(spec)
        self.assertTrue({"point-filter", "bar-filter"} <= issues)
        self.assertFalse({"tooltip", "initial-totals", "cleared-totals"} & issues)

    def test_missing_slider_updates(self):
        spec = example("hard")
        spec["transform"][1]["filter"] = "datum.sales >= 120"
        self.assertTrue({"update-points", "update-bars"} <= failures(spec))

    def test_totals_change_with_selected_months(self):
        spec = example("hard")
        del spec["vconcat"][1]["transform"]
        self.assertTrue({"totals"} <= failures(spec))
