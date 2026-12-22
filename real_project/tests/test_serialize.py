import unittest

from real_project.serialize import canonical_json


class SerializeTests(unittest.TestCase):
    def test_canonical_json(self) -> None:
        self.assertEqual(canonical_json({"b": 2, "a": "中文"}), '{"a":"中文","b":2}')


if __name__ == "__main__":
    unittest.main()
