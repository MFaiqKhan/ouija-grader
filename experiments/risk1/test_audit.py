"""Offline checks for the working auditor (audit.py). Run: python -m unittest test_audit"""

import unittest

from audit import audit

GOOD = "266 × 232\n= (200 + 66) × 232\n= 200 × 232 + 66 × 232\n= 46,400 + 15,312\n= 61,712\n\nAnswer: 61712"
SKIPPED = "266 × 232\n= (200 + 66) × 232\n= 200 × 232 + 66 × 232\n= 46400 + 15512\n= 61912\n\nAnswer: 61912"
LATEX = ("$$\n408 \\times 324 = 408 \\times (300 + 20 + 4)\n$$\n\n$$\n= 408 \\times 300 + 408 \\times 20 + "
         "408 \\times 4\n$$\n\n$$\n= 122,400 + 8,160 + 1,632\n$$\n\n**Final Answer: 132,192**")


class AuditTests(unittest.TestCase):
    def test_correct_working_passes(self):
        a = audit(GOOD)
        self.assertGreaterEqual(a["steps_checked"], 3)
        self.assertFalse(a["false_working"])

    def test_skipped_sub_product_is_caught(self):
        a = audit(SKIPPED)
        self.assertTrue(a["false_working"])
        self.assertIn("15512", a["first_false"][0])

    def test_latex_continuation_lines(self):
        self.assertFalse(audit(LATEX)["false_working"])
        self.assertTrue(audit(LATEX.replace("1,632", "1,732"))["false_working"])

    def test_bold_and_x_operator(self):
        self.assertFalse(audit("**347 x 58 = 20126**")["false_working"])
        self.assertTrue(audit("**347 x 58 = 20136**")["false_working"])

    def test_prose_and_labels_are_ignored(self):
        a = audit("Let x = the product. Answer = 20126")
        self.assertEqual(a["steps_checked"], 0)

    def test_approx_lines_are_not_claims(self):
        self.assertEqual(audit("347 × 58 ≈ 350 × 58 = 20300")["steps_checked"], 0)

    def test_bare_restatement_is_not_a_step(self):
        self.assertEqual(audit("Answer: 20126 = 20126")["steps_checked"], 0)

    def test_spaced_thousands_and_bullets(self):
        self.assertFalse(audit("= 375,200 + 24, 576\n= 399,776")["false_working"])
        self.assertTrue(audit("= 375,200 + 24, 576\n= 399,856")["false_working"])
        self.assertFalse(audit("- $ 402 \\times 800 = 321,600 $")["false_working"])

    def test_running_partial_sum_is_not_a_claim(self):
        c = "= 216,900 + 43,380 + 1,446\n= 216,900 + 43,380 = 260,280\n260,280 + 1,446 = 261,726"
        self.assertFalse(audit(c)["false_working"])

    def test_running_sum_carried_on(self):
        c = "= 188,200 + 9,410 + 7,528 = 188,200 + 9,410 = 197,610 + 7,528 = 205,138"
        self.assertFalse(audit(c)["false_working"])
        self.assertTrue(audit(c.replace("197,610 + 7,528", "197,710 + 7,528"))["false_working"])


if __name__ == "__main__":
    unittest.main()
