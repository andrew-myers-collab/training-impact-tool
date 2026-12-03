import unittest

from trainimpact.revs import compare


class RevTests(unittest.TestCase):
    def test_rev_letters(self):
        self.assertEqual(compare("A", "B"), -1)
        self.assertEqual(compare("C", "B"), 1)
        self.assertEqual(compare("C", "C"), 0)

    def test_rev_double_letters(self):
        self.assertEqual(compare("Z", "AA"), -1)
        self.assertEqual(compare("AB", "AA"), 1)

    def test_rev_digits(self):
        self.assertEqual(compare("2", "10"), -1)
        self.assertEqual(compare("10", "9"), 1)

    def test_rev_mixed_error(self):
        self.assertIsNone(compare("A", "1"))
        self.assertIsNone(compare("1", "A"))

    def test_rev_invalid_text(self):
        self.assertIsNone(compare("a1", "B"))
