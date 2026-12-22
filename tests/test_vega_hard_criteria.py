"""One passing and one failing test for each linked sales criterion."""
from importlib import import_module
import json
from pathlib import Path
import unittest

from vega_task import evaluate_vega_runtime

ROOT = Path(__file__).resolve().parents[1]
checker = import_module("programming-checkers.vegalite.task2_checker")


def fixture():
    return json.loads((ROOT / "tests/fixtures/current/vegalite/hard.json").read_text())


def evaluate(spec):
    source = json.dumps(spec)
    result = evaluate_vega_runtime(source)
    return checker.check(result, "vega-lite-linked-sales-v1", source=source, platform=ROOT)


class HardVegaCriteria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.correct = evaluate(fixture())

    def assert_criterion(self, report, criterion_id, expected):
        for test in report["tests"]:
            if test["id"] == criterion_id:
                self.assertIs(test["passed"], expected, test)
                return
        self.fail(f"Missing criterion {criterion_id}: {report}")

    def test_compiles_pass_valid_pair(self):
        self.assert_criterion(self.correct, "compiles", True)

    def test_compiles_fail_invalid_mark(self):
        source = fixture()
        source["vconcat"][0]["mark"] = "unknown"
        self.assert_criterion(evaluate(source), "compiles", False)

    def test_scatterplot_pass_point_marks(self):
        self.assert_criterion(self.correct, "scatterplot", True)

    def test_scatterplot_fail_line_chart(self):
        source = fixture()
        source["vconcat"][0]["mark"] = "line"
        self.assert_criterion(evaluate(source), "scatterplot", False)

    def test_bars_pass_visible_bars(self):
        self.assert_criterion(self.correct, "bars", True)

    def test_bars_fail_missing_bar_chart(self):
        source = fixture()
        source["vconcat"].pop(1)
        self.assert_criterion(evaluate(source), "bars", False)

    def test_scatter_title_pass_monthly_title(self):
        self.assert_criterion(self.correct, "scatter-title", True)

    def test_scatter_title_fail_global_title_only(self):
        source = fixture()
        del source["vconcat"][0]["title"]
        self.assert_criterion(evaluate(source), "scatter-title", False)

    def test_bar_title_pass_totals_title(self):
        self.assert_criterion(self.correct, "bar-title", True)

    def test_bar_title_fail_global_title_only(self):
        source = fixture()
        del source["vconcat"][1]["title"]
        self.assert_criterion(evaluate(source), "bar-title", False)

    def test_scatter_axes_pass_month_and_price(self):
        self.assert_criterion(self.correct, "scatter-axes", True)

    def test_scatter_axes_fail_missing_month_title(self):
        source = fixture()
        source["vconcat"][0]["encoding"]["x"]["title"] = None
        self.assert_criterion(evaluate(source), "scatter-axes", False)

    def test_bar_axes_pass_category_and_total(self):
        self.assert_criterion(self.correct, "bar-axes", True)

    def test_bar_axes_fail_missing_total_title(self):
        source = fixture()
        source["vconcat"][1]["encoding"]["y"]["title"] = None
        self.assert_criterion(evaluate(source), "bar-axes", False)

    def test_slider_default_pass_starts_at_120(self):
        self.assert_criterion(self.correct, "slider-default", True)

    def test_slider_default_fail_starts_at_110(self):
        source = fixture()
        source["params"][0]["value"] = 110
        self.assert_criterion(evaluate(source), "slider-default", False)

    def test_slider_min_pass_starts_at_zero(self):
        self.assert_criterion(self.correct, "slider-min", True)

    def test_slider_min_fail_minimum_ten(self):
        source = fixture()
        source["params"][0]["bind"]["min"] = 10
        self.assert_criterion(evaluate(source), "slider-min", False)

    def test_slider_max_pass_reaches_250(self):
        self.assert_criterion(self.correct, "slider-max", True)

    def test_slider_max_fail_stops_at_200(self):
        source = fixture()
        source["params"][0]["bind"]["max"] = 200
        self.assert_criterion(evaluate(source), "slider-max", False)

    def test_slider_step_pass_increments_of_ten(self):
        self.assert_criterion(self.correct, "slider-step", True)

    def test_slider_step_fail_increments_of_five(self):
        source = fixture()
        source["params"][0]["bind"]["step"] = 5
        self.assert_criterion(evaluate(source), "slider-step", False)

    def test_month_pass_january_is_one(self):
        self.assert_criterion(self.correct, "month", True)

    def test_month_fail_zero_based_months(self):
        source = fixture()
        source["transform"][0]["calculate"] = "utcmonth(toDate(datum.month))"
        self.assert_criterion(evaluate(source), "month", False)

    def test_price_pass_item_sales(self):
        self.assert_criterion(self.correct, "price", True)

    def test_price_fail_month_plotted_as_price(self):
        source = fixture()
        source["vconcat"][0]["encoding"]["y"]["field"] = "month_number"
        self.assert_criterion(evaluate(source), "price", False)

    def test_category_colors_pass_distinct_colors(self):
        self.assert_criterion(self.correct, "category-colors", True)

    def test_category_colors_fail_all_blue(self):
        source = fixture()
        source["vconcat"][0]["encoding"]["color"] = {"value": "steelblue"}
        self.assert_criterion(evaluate(source), "category-colors", False)

    def test_point_filter_pass_includes_books_at_120(self):
        self.assert_criterion(self.correct, "point-filter", True)

    def test_point_filter_fail_excludes_equal_prices(self):
        source = fixture()
        source["transform"][1]["filter"] = "datum.sales > threshold"
        self.assert_criterion(evaluate(source), "point-filter", False)

    def test_bar_filter_pass_includes_books_at_120(self):
        self.assert_criterion(self.correct, "bar-filter", True)

    def test_bar_filter_fail_excludes_equal_prices(self):
        source = fixture()
        source["vconcat"][1]["transform"].append({"filter": "datum.sales > threshold"})
        self.assert_criterion(evaluate(source), "bar-filter", False)

    def test_brush_target_pass_months_on_scatterplot(self):
        self.assert_criterion(self.correct, "brush-target", True)

    def test_brush_target_fail_category_on_bars(self):
        source = fixture()
        source["vconcat"][1]["params"] = source["vconcat"][0].pop("params")
        self.assert_criterion(evaluate(source), "brush-target", False)

    def test_totals_pass_sum_selected_months(self):
        self.assert_criterion(self.correct, "totals", True)

    def test_totals_fail_average_instead_of_total(self):
        source = fixture()
        source["vconcat"][1]["encoding"]["y"]["aggregate"] = "mean"
        self.assert_criterion(evaluate(source), "totals", False)

    def test_tooltip_pass_current_total(self):
        self.assert_criterion(self.correct, "tooltip", True)

    def test_tooltip_fail_only_category_name(self):
        source = fixture()
        source["vconcat"][1]["encoding"]["tooltip"] = [{"field": "category"}]
        self.assert_criterion(evaluate(source), "tooltip", False)

    def test_initial_totals_pass_all_months(self):
        self.assert_criterion(self.correct, "initial-totals", True)

    def test_initial_totals_fail_preselected_months(self):
        source = fixture()
        source["vconcat"][0]["params"][0]["value"] = {"x": [2, 4]}
        self.assert_criterion(evaluate(source), "initial-totals", False)

    def test_clear_pass_double_click(self):
        self.assert_criterion(self.correct, "clear", True)

    def test_clear_fail_disabled(self):
        source = fixture()
        source["vconcat"][0]["params"][0]["select"]["clear"] = False
        self.assert_criterion(evaluate(source), "clear", False)

    def test_cleared_totals_pass_all_eligible_months(self):
        self.assert_criterion(self.correct, "cleared-totals", True)

    def test_cleared_totals_fail_bars_stuck_on_months_two_to_four(self):
        states = checker.observe(fixture(), ROOT, "hard")["states"]
        cleared = next(state for state in states if state["phase"] == "cleared")
        selected = next(state for state in states if state["range"] == [2, 4] and state["threshold"] == cleared["threshold"])
        cleared["bars"] = selected["bars"]
        self.assertFalse(checker.check_cleared_totals(states))

    def test_update_points_pass_changing_prices(self):
        self.assert_criterion(self.correct, "update-points", True)

    def test_update_points_fail_fixed_price(self):
        source = fixture()
        source["transform"][1]["filter"] = "datum.sales >= 120"
        self.assert_criterion(evaluate(source), "update-points", False)

    def test_update_bars_pass_changing_totals(self):
        self.assert_criterion(self.correct, "update-bars", True)

    def test_update_bars_fail_fixed_price(self):
        source = fixture()
        source["transform"][1]["filter"] = "datum.sales >= 120"
        self.assert_criterion(evaluate(source), "update-bars", False)

    def test_persistence_pass_selection_retained_at_250(self):
        self.assert_criterion(self.correct, "persistence", True)

    def test_persistence_fail_selection_reset_at_250(self):
        states = checker.observe(fixture(), ROOT, "hard")["states"]
        expensive = next(state for state in states if state["range"] == [2, 4] and state["threshold"] == 250)
        self.assertEqual(expensive["store"][0]["values"][0], [2, 4])
        expensive["store"] = []
        self.assertFalse(checker.check_persistence(states))


if __name__ == "__main__":
    unittest.main()
