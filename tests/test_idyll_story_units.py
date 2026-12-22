"""Step through individual story criteria with real January–June sales in VS Code."""

import unittest
from copy import deepcopy
from importlib import import_module
from pathlib import Path

from dsl_runtime import evaluate_runtime
from server import evaluate_source
from vega_task import SALES_DATA

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = (ROOT / "tests/fixtures/current/idyll/hard.idyll").read_text()
checker = import_module("programming-checkers.idyll.task2_checker")


class StoryCriteria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, result = evaluate_runtime(ARTICLE, "idyll-playground-v1")
        cls.original = checker.Story(result["ast"], ROOT)
        views = checker.simulate_scrolling(cls.original, SALES_DATA)
        cls.sample = []
        for view in views:
            if view.categories in (["Books", "Games"], ["Games"]) and view.target in (0, 150, 500):
                cls.sample.append(view)

    def setUp(self):
        self.story = deepcopy(self.original)
        self.views = deepcopy(self.sample)
        self.threshold_views = []
        for view in self.views:
            if view.stage == 2:
                self.threshold_views.append(view)
            if view.categories == ["Books", "Games"] and view.target == 150:
                if view.visit == 0:
                    self.overview = view
                if view.visit == 1:
                    self.focus = view
                if view.visit == 2:
                    self.threshold = view
                if view.visit == 3:
                    self.returning = view
            if view.categories == ["Books", "Games"] and view.target == 500 and view.stage == 2:
                self.empty = view
        self.summaries = checker.Summaries(self.views)
        self.count = self.threshold.count_ids[0]
        self.total = self.threshold.total_ids[0]

    def verify(self, result, criterion, expected):
        self.assertEqual(result["id"], criterion)
        self.assertIs(result["passed"], expected, result)

    def test_summary_in_step_without_extra_visibility_condition(self):
        source = ARTICLE.replace('[Conditional if:`step === 2`]', '')
        source = source.replace('[/Conditional]\n[/Step]', '[/Step]')
        _, response = evaluate_source(source, "idyll-scroll-story-v1")
        self.assertTrue(response["check"]["passed"], response["check"])

    def test_program_pass(self):
        result = checker.check_program(self.story)
        self.verify(result, "program", True)

    def test_program_fail(self):
        self.story.variables["threshold"]["accessed"] = ["step"]
        result = checker.check_program(self.story)
        self.verify(result, "program", False)

    def test_layout_pass(self):
        result = checker.check_layout(self.story, self.views)
        self.verify(result, "layout", True)

    def test_layout_fail(self):
        self.story.steps.reverse()
        result = checker.check_layout(self.story, self.views)
        self.verify(result, "layout", False)

    def test_pinned_chart_pass(self):
        result = checker.check_pinned_chart(self.story, self.views)
        self.verify(result, "pinned-chart", True)

    def test_pinned_chart_fail(self):
        self.story.parents[self.story.charts[0]["id"]] = []
        result = checker.check_pinned_chart(self.story, self.views)
        self.verify(result, "pinned-chart", False)

    def test_controls_pass(self):
        result = checker.check_controls(self.story, self.views)
        self.verify(result, "controls", True)

    def test_controls_fail(self):
        self.focus.selector["disabled"] = True
        result = checker.check_controls(self.story, self.views)
        self.verify(result, "controls", False)

    def test_monthly_sales_pass(self):
        result = checker.check_monthly_sales(self.views)
        self.verify(result, "monthly-sales", True)

    def test_monthly_sales_fail(self):
        self.focus.chart["props"]["type"] = "point"
        result = checker.check_monthly_sales(self.views)
        self.verify(result, "monthly-sales", False)

    def test_colors_pass(self):
        result = checker.check_category_colors(self.views)
        self.verify(result, "colors", True)

    def test_colors_fail(self):
        self.focus.chart["props"]["color"] = "month"
        result = checker.check_category_colors(self.views)
        self.verify(result, "colors", False)

    def test_stage_name_pass(self):
        result = checker.check_stage_name(self.views)
        self.verify(result, "stage-name", True)

    def test_stage_name_fail(self):
        self.threshold.first_pinned_item = "select"
        result = checker.check_stage_name(self.views)
        self.verify(result, "stage-name", False)

    def test_categories_pass(self):
        result = checker.check_category_options(self.story, self.views)
        self.verify(result, "categories", True)

    def test_categories_fail(self):
        self.focus.selector["multiple"] = False
        result = checker.check_category_options(self.story, self.views)
        self.verify(result, "categories", False)

    def test_default_category_pass(self):
        result = checker.check_default_category(self.story)
        self.verify(result, "default-category", True)

    def test_default_category_fail(self):
        self.story.selectors[0]["props"]["value"] = ["Books", "Music"]
        result = checker.check_default_category(self.story)
        self.verify(result, "default-category", False)

    def test_keep_target_pass(self):
        result = checker.check_keep_target(self.story, self.views)
        self.verify(result, "keep-target", True)

    def test_keep_target_fail(self):
        self.threshold.slider["value"] = 0
        result = checker.check_keep_target(self.story, self.views)
        self.verify(result, "keep-target", False)

    def test_default_target_pass(self):
        result = checker.check_default_target(self.story)
        self.verify(result, "default-target", True)

    def test_default_target_fail(self):
        self.story.sliders[0]["props"]["value"] = 120
        result = checker.check_default_target(self.story)
        self.verify(result, "default-target", False)

    def test_min_target_pass(self):
        result = checker.check_minimum_target(self.views)
        self.verify(result, "min-target", True)

    def test_min_target_fail(self):
        self.overview.slider["min"] = 10
        result = checker.check_minimum_target(self.views)
        self.verify(result, "min-target", False)

    def test_max_target_pass(self):
        result = checker.check_maximum_target(self.views)
        self.verify(result, "max-target", True)

    def test_max_target_fail(self):
        self.overview.slider["max"] = 250
        result = checker.check_maximum_target(self.views)
        self.verify(result, "max-target", False)

    def test_target_step_pass(self):
        result = checker.check_target_step(self.views)
        self.verify(result, "target-step", True)

    def test_target_step_fail(self):
        self.focus.slider["step"] = 5
        result = checker.check_target_step(self.views)
        self.verify(result, "target-step", False)

    def test_keep_category_pass(self):
        result = checker.check_keep_category(self.views)
        self.verify(result, "keep-category", True)

    def test_keep_category_fail(self):
        self.threshold.selector["value"] = ["Books"]
        result = checker.check_keep_category(self.views)
        self.verify(result, "keep-category", False)

    def test_overview_categories_pass(self):
        result = checker.check_overview_categories([self.overview])
        self.verify(result, "overview-categories", True)

    def test_overview_categories_fail(self):
        self.overview.rows = self.focus.rows
        result = checker.check_overview_categories([self.overview])
        self.verify(result, "overview-categories", False)

    def test_overview_months_pass(self):
        result = checker.check_overview_months([self.overview], SALES_DATA)
        self.verify(result, "overview-months", True)

    def test_overview_months_fail(self):
        self.overview.rows.pop()
        result = checker.check_overview_months([self.overview], SALES_DATA)
        self.verify(result, "overview-months", False)

    def test_overview_highlights_pass(self):
        result = checker.check_overview_highlights([self.overview])
        self.verify(result, "overview-highlights", True)

    def test_overview_highlights_fail(self):
        self.overview.marks = self.threshold.marks
        result = checker.check_overview_highlights([self.overview])
        self.verify(result, "overview-highlights", False)

    def test_focus_category_pass(self):
        result = checker.check_focus_category([self.focus])
        self.verify(result, "focus-category", True)

    def test_focus_category_fail(self):
        self.focus.rows = self.overview.rows
        result = checker.check_focus_category([self.focus])
        self.verify(result, "focus-category", False)

    def test_focus_months_pass(self):
        result = checker.check_focus_months([self.focus])
        self.verify(result, "focus-months", True)

    def test_focus_months_fail(self):
        self.focus.rows.pop()
        result = checker.check_focus_months([self.focus])
        self.verify(result, "focus-months", False)

    def test_focus_highlights_pass(self):
        result = checker.check_focus_highlights([self.focus])
        self.verify(result, "focus-highlights", True)

    def test_focus_highlights_fail(self):
        self.focus.marks = self.threshold.marks
        result = checker.check_focus_highlights([self.focus])
        self.verify(result, "focus-highlights", False)

    def test_threshold_category_pass(self):
        result = checker.check_threshold_category([self.threshold])
        self.verify(result, "threshold-category", True)

    def test_threshold_category_fail(self):
        self.threshold.rows = self.overview.rows
        result = checker.check_threshold_category([self.threshold])
        self.verify(result, "threshold-category", False)

    def test_threshold_months_pass(self):
        result = checker.check_threshold_months([self.threshold])
        self.verify(result, "threshold-months", True)

    def test_threshold_months_fail(self):
        self.threshold.rows = self.threshold.marks
        result = checker.check_threshold_months([self.threshold])
        self.verify(result, "threshold-months", False)

    def test_above_target_pass(self):
        result = checker.check_above_target([self.threshold])
        self.verify(result, "above-target", True)

    def test_above_target_fail(self):
        self.threshold.marks.pop()
        result = checker.check_above_target([self.threshold])
        self.verify(result, "above-target", False)

    def test_chart_stages_pass(self):
        result = checker.check_equal_target([self.threshold])
        self.verify(result, "chart-stages", True)

    def test_chart_stages_fail(self):
        self.threshold.marks.append({"month": "2025-03-01", "category": "Games", "sales": 150})
        result = checker.check_equal_target([self.threshold])
        self.verify(result, "chart-stages", False)

    def test_below_target_pass(self):
        result = checker.check_below_target([self.threshold])
        self.verify(result, "below-target", True)

    def test_below_target_fail(self):
        self.threshold.marks.append({"month": "2025-01-01", "category": "Books", "sales": 120})
        result = checker.check_below_target([self.threshold])
        self.verify(result, "below-target", False)

    def test_highlight_count_pass(self):
        result = checker.check_highlight_count(self.summaries)
        self.verify(result, "highlight-count", True)

    def test_highlight_count_fail(self):
        self.threshold.numbers[self.count] = 5  # Five points, but just three distinct months.
        result = checker.check_highlight_count(self.summaries)
        self.verify(result, "highlight-count", False)

    def test_highlight_summary_pass(self):
        result = checker.check_highlight_total(self.summaries)
        self.verify(result, "highlight-summary", True)

    def test_highlight_summary_fail(self):
        self.threshold.numbers[self.total] = 555  # Books alone misses the Games sales.
        result = checker.check_highlight_total(self.summaries)
        self.verify(result, "highlight-summary", False)

    def test_zero_count_pass(self):
        result = checker.check_zero_count(self.summaries)
        self.verify(result, "zero-count", True)

    def test_zero_count_fail(self):
        self.empty.numbers[self.count] = 1
        self.summaries = checker.Summaries(self.views)
        result = checker.check_zero_count(self.summaries)
        self.verify(result, "zero-count", False)

    def test_zero_total_pass(self):
        result = checker.check_zero_total(self.summaries)
        self.verify(result, "zero-total", True)

    def test_zero_total_fail(self):
        self.empty.numbers[self.total] = 1
        self.summaries = checker.Summaries(self.views)
        result = checker.check_zero_total(self.summaries)
        self.verify(result, "zero-total", False)

    def test_empty_message_pass(self):
        result = checker.check_empty_message([self.empty])
        self.verify(result, "empty-message", True)

    def test_empty_message_fail(self):
        self.empty.messages = 2
        result = checker.check_empty_message([self.empty])
        self.verify(result, "empty-message", False)

    def test_hide_message_pass(self):
        result = checker.check_hide_message([self.threshold])
        self.verify(result, "hide-message", True)

    def test_hide_message_fail(self):
        self.threshold.messages = 1
        result = checker.check_hide_message([self.threshold])
        self.verify(result, "hide-message", False)

    def test_threshold_count_pass(self):
        result = checker.check_threshold_count(self.summaries)
        self.verify(result, "threshold-count", True)

    def test_threshold_count_fail(self):
        self.threshold.section_displays.remove(self.count)
        self.summaries = checker.Summaries(self.views)
        result = checker.check_threshold_count(self.summaries)
        self.verify(result, "threshold-count", False)

    def test_threshold_total_pass(self):
        result = checker.check_threshold_total(self.summaries)
        self.verify(result, "threshold-total", True)

    def test_threshold_total_fail(self):
        self.threshold.section_displays.remove(self.total)
        self.summaries = checker.Summaries(self.views)
        result = checker.check_threshold_total(self.summaries)
        self.verify(result, "threshold-total", False)

    def test_threshold_message_pass(self):
        result = checker.check_threshold_message([self.empty])
        self.verify(result, "threshold-message", True)

    def test_threshold_message_fail(self):
        self.empty.section_messages = 0
        result = checker.check_threshold_message([self.empty])
        self.verify(result, "threshold-message", False)

    def test_scroll_forward_pass(self):
        result = checker.check_scroll_forward(self.views)
        self.verify(result, "scroll-forward", True)

    def test_scroll_forward_fail(self):
        self.focus.rows = self.overview.rows
        result = checker.check_scroll_forward(self.views)
        self.verify(result, "scroll-forward", False)

    def test_scroll_back_pass(self):
        result = checker.check_scroll_back(self.views)
        self.verify(result, "scroll-back", True)

    def test_scroll_back_fail(self):
        self.returning.marks = self.threshold.marks
        result = checker.check_scroll_back(self.views)
        self.verify(result, "scroll-back", False)

    def test_scroll_category_pass(self):
        result = checker.check_scroll_category(self.story, self.views)
        self.verify(result, "scroll-category", True)

    def test_scroll_category_fail(self):
        self.returning.selector["value"] = ["Books"]
        result = checker.check_scroll_category(self.story, self.views)
        self.verify(result, "scroll-category", False)

    def test_scroll_target_pass(self):
        result = checker.check_scroll_target(self.story, self.views)
        self.verify(result, "scroll-target", True)

    def test_scroll_target_fail(self):
        self.returning.slider["value"] = 0
        result = checker.check_scroll_target(self.story, self.views)
        self.verify(result, "scroll-target", False)

    def test_change_category_pass(self):
        result = checker.check_change_category(self.views)
        self.verify(result, "change-category", True)

    def test_change_category_fail(self):
        self.focus.rows = SALES_DATA[6:12]  # Still only Games after selecting Books too.
        result = checker.check_change_category(self.views)
        self.verify(result, "change-category", False)

    def test_change_target_pass(self):
        result = checker.check_change_target(self.threshold_views)
        self.verify(result, "change-target", True)

    def test_change_target_fail(self):
        self.empty.marks = self.empty.rows  # Still shows every highlight at $500.
        result = checker.check_change_target(self.threshold_views)
        self.verify(result, "change-target", False)


if __name__ == "__main__":
    unittest.main()
