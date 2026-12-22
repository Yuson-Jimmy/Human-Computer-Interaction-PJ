import unittest

from real_project.calculator import power


class CalculatorFeatureTests(unittest.TestCase):
    def test_power(self) -> None:
        self.assertEqual(power(2, 4), 16)
        self.assertEqual(power(9, 0), 1)

    def test_power_rejects_negative_exponent(self) -> None:
        with self.assertRaises(ValueError):
            power(2, -1)


if __name__ == "__main__":
    unittest.main()
