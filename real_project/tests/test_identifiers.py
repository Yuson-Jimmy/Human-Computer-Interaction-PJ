import unittest

from real_project.identifiers import normalize_identifier


class IdentifierTests(unittest.TestCase):
    def test_normalize_identifier(self) -> None:
        self.assertEqual(normalize_identifier("  User-ID  "), "user-id")
        self.assertEqual(normalize_identifier("STRASSE"), "strasse")

    def test_blank_identifier(self) -> None:
        with self.assertRaises(ValueError):
            normalize_identifier(" \t ")


if __name__ == "__main__":
    unittest.main()
