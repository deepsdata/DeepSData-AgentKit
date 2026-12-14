import unittest

from invoice import total


class Totals(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(total([]), 0)

    def test_quantities(self):
        self.assertEqual(total([(125, 3), (50, 2)]), 475)
