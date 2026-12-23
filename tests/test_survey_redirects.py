import unittest

from scripts.check_survey_redirects import check_redirects


class SurveyRedirectTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for dsl, code in [('vega-lite', 'TESTO'), ('idyll', 'TEST0'), ('penrose', 'TESTP')]:
            study = f'study-{dsl}'
            url = f'https://app.prolific.com/submissions/complete?cc={code}'
            self.rows.append([dsl, study, url, study, url])

    def test_independent_studies_can_have_different_or_identical_codes(self):
        check_redirects(self.rows)
        self.rows[1][2] = self.rows[1][4] = self.rows[0][2]
        check_redirects(self.rows)

    def test_reject_missing_duplicate_or_wrong_study_and_redirect(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                check_redirects(rows)
        for field in (3, 4):
            with self.subTest(field=field), self.assertRaises(ValueError):
                wrong = self.rows[0].copy()
                wrong[field] = self.rows[1][field]
                check_redirects([wrong, *self.rows[1:]])
        self.rows[0][1] = self.rows[0][3] = self.rows[1][1]
        with self.assertRaises(ValueError):
            check_redirects(self.rows)

    def test_matching_but_invalid_destinations_fail(self):
        for url in ('', 'https://example.org/?cc=TEST', self.rows[0][2] + '&cc=OTHER'):
            self.rows[0][2] = self.rows[0][4] = url
            with self.assertRaises(ValueError):
                check_redirects(self.rows)
