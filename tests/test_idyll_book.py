"""Exercise the Task Book's independent Idyll checks with edited study answers."""
from pathlib import Path
import unittest

from server import evaluate_source


FIXTURES = Path(__file__).parent / "fixtures/current/idyll"
EASY = "idyll-calculator-v2"
HARD = "idyll-scroll-story-v1"


class IdyllTaskBookTests(unittest.TestCase):
    def failures(self, task, old, new):
        fixture = "easy.idyll" if task == EASY else "hard.idyll"
        source = (FIXTURES / fixture).read_text()
        self.assertIn(old, source)
        _, result = evaluate_source(source.replace(old, new), task)
        self.assertTrue(result["ok"], result.get("error"))
        tests = result["check"]["tests"]
        return {t["id"] for t in tests if not t["passed"]}

    def test_calculator_slider_values(self):
        for old, new, criterion in [
            ('"quantity" value:0', '"quantity" value:1', 'quantity-value'),
            ('"unitPrice" value:5', '"unitPrice" value:6', 'price-value'),
            ('min:0', 'min:1', 'quantity-min'),
            ('max:10', 'max:11', 'quantity-max'),
            ('max:10 step:1', 'max:10 step:2', 'quantity-step'),
            ('min:1', 'min:0', 'price-min'),
            ('max:20', 'max:21', 'price-max'),
            ('max:20 step:1', 'max:20 step:2', 'price-step'),
        ]:
            with self.subTest(criterion=criterion):
                self.assertEqual(self.failures(EASY, old, new), {criterion})

    def test_calculator_sections(self):
        for section, criterion in [('Choose Your Quantity', 'controls'),
                                   ('Set the Unit Price', 'price-placement'),
                                   ('Review Your Total', 'placement')]:
            with self.subTest(section=section):
                self.assertEqual(self.failures(EASY, section, 'Other'), {criterion})

    def test_calculator_missing_or_fixed_values(self):
        self.assertEqual(self.failures(EASY, 'value:quantity format', 'value:0 format'), {'display-quantity'})
        self.assertEqual(self.failures(EASY, 'value:unitPrice format', 'value:5 format'), {'display-price'})
        self.assertEqual(self.failures(EASY, 'quantity * unitPrice', 'quantity * 5'),
                         {'reactive-results', 'price-updates-total'})
        self.assertEqual(self.failures(EASY, 'quantity * unitPrice', 'quantity * unitPrice * 2'),
                         {'reactive-results'})
        self.assertEqual(self.failures(EASY, 'quantity * unitPrice', 'quantity === 0 ? 0.5 : quantity * unitPrice'),
                         {'zero-total'})

    def test_total_can_use_a_separate_zero_quantity_message(self):
        self.assertFalse(self.failures(
            EASY, '[Display role:"total" value:total format:"$.2f" /]',
            '[Conditional if:`quantity === 0`][Display value:0 /][/Conditional]\n'
            '[Conditional if:`quantity > 0`][Display value:total /][/Conditional]'))

    def test_story_settings(self):
        for old, new, criterion in [
            ('value:`["Books"]`', 'value:`["Games"]`', 'default-category'),
            ('"Books", "Games", "Music"', '"Books", "Games"', 'categories'),
            ('value:150', 'value:120', 'default-target'),
            ('min:0', 'min:10', 'min-target'),
            ('max:500', 'max:250', 'max-target'),
            ('step:10', 'step:20', 'target-step'),
            ('index:2', 'index:3', 'layout'),
            ('## 1. Overview', '## 1. Threshold', 'layout'),
            ('type:"line"', 'type:"point"', 'monthly-sales'),
            ('value:stageName', 'value:"Overview"', 'stage-name'),
            ('row.sales > threshold', 'row.sales >= threshold', 'chart-stages'),
        ]:
            with self.subTest(criterion=criterion):
                self.assertEqual(self.failures(HARD, old, new), {criterion})

    def test_story_empty_results(self):
        message = 'No sales exceed the threshold.'
        self.assertEqual(self.failures(HARD, message, message + ' ' + message), {'empty-message'})
        self.assertEqual(self.failures(HARD, 'highlighted.length === 0', 'true'), {'hide-message'})
        for old, new, criterion in [
            ('value:monthCount format', 'value:`monthCount || 1` format', 'zero-count'),
            ('value:highlightedTotal', 'value:`highlightedTotal || 1`', 'zero-total'),
            ('value:monthCount format', 'value:`monthCount * 2` format', 'highlight-count'),
            ('value:highlightedTotal', 'value:`highlightedTotal * 2`', 'highlight-summary'),
        ]:
            with self.subTest(criterion=criterion):
                self.assertEqual(self.failures(HARD, old, new), {criterion})
