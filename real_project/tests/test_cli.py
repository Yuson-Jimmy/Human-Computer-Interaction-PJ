import unittest

from real_project.cli import parse_count


class CliTests(unittest.TestCase):
    def test_parse_count(self) -> None:
        self.assertEqual(parse_count([]), 1)
        self.assertEqual(parse_count(["--count", "3"]), 3)

    def test_reject_negative_count(self) -> None:
        with self.assertRaises(ValueError):
            parse_count(["--count", "-1"])


if __name__ == "__main__":
    unittest.main()
