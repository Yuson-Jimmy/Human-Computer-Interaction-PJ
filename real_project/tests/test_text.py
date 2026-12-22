import unittest

from real_project.text import normalize_whitespace


class TextTests(unittest.TestCase):
    def test_normalize_whitespace(self) -> None:
        self.assertEqual(normalize_whitespace("  hello\n\tworld  "), "hello world")
        self.assertEqual(normalize_whitespace(" \n\t "), "")


if __name__ == "__main__":
    unittest.main()
