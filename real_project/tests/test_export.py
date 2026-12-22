import unittest

from real_project.export import rows_to_csv


class ExportTests(unittest.TestCase):
    def test_rows_to_csv_quotes_content(self) -> None:
        result = rows_to_csv([{"name": "李,雷", "role": "开发者"}], ["name", "role"])
        self.assertEqual(result, 'name,role\n"李,雷",开发者\n')

    def test_empty_rows_keep_header(self) -> None:
        self.assertEqual(rows_to_csv([], ["name"]), "name\n")


if __name__ == "__main__":
    unittest.main()
