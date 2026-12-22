import unittest

from real_project.calculator import add, divide
from real_project.store import Store


class BaselineTests(unittest.TestCase):
    def test_add(self) -> None:
        self.assertEqual(add(2, 3), 5)

    def test_divide(self) -> None:
        self.assertEqual(divide(8, 2), 4)

    def test_divide_by_zero(self) -> None:
        with self.assertRaises(ValueError):
            divide(1, 0)

    def test_store_roundtrip(self) -> None:
        store = Store()
        store.put("language", "zh-CN")
        self.assertEqual(store.get("language"), "zh-CN")
        self.assertIsNone(store.get("missing"))


if __name__ == "__main__":
    unittest.main()
