import unittest

from real_project.store import Store


class StoreFeatureTests(unittest.TestCase):
    def test_delete(self) -> None:
        store = Store()
        store.put("key", "value")
        self.assertTrue(store.delete("key"))
        self.assertIsNone(store.get("key"))
        self.assertFalse(store.delete("key"))


if __name__ == "__main__":
    unittest.main()
