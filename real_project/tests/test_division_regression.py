import unittest

from real_project.calculator import divide


class DivisionRegressionTests(unittest.TestCase):
    def test_fractional_result_is_preserved(self) -> None:
        self.assertEqual(divide(5, 2), 2.5)


if __name__ == "__main__":
    unittest.main()
