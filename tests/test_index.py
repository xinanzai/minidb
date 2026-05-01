"""Unit tests for the B-Tree Index."""

import unittest
from minidb.storage.index import BTreeIndex


class TestBTreeBasic(unittest.TestCase):
    """Test basic B-Tree operations."""

    def test_empty_index(self) -> None:
        index = BTreeIndex()
        self.assertTrue(index.is_empty())
        self.assertEqual(index.search(1), [])

    def test_single_insert(self) -> None:
        index = BTreeIndex()
        index.insert(1, 0)
        self.assertFalse(index.is_empty())
        self.assertEqual(index.search(1), [0])

    def test_multiple_inserts(self) -> None:
        index = BTreeIndex()
        for i in range(10):
            index.insert(i, i)
        for i in range(10):
            self.assertEqual(index.search(i), [i])

    def test_same_key_multiple_rows(self) -> None:
        index = BTreeIndex()
        index.insert(5, 0)
        index.insert(5, 1)
        index.insert(5, 2)
        result = index.search(5)
        self.assertEqual(len(result), 3)
        self.assertIn(0, result)
        self.assertIn(1, result)
        self.assertIn(2, result)

    def test_key_not_found(self) -> None:
        index = BTreeIndex()
        index.insert(1, 0)
        index.insert(3, 1)
        self.assertEqual(index.search(2), [])
        self.assertEqual(index.search(99), [])


class TestBTreeSplitting(unittest.TestCase):
    """Test B-Tree node splitting."""

    def test_split_on_insert(self) -> None:
        index = BTreeIndex()
        # Insert enough keys to cause splits
        for i in range(20):
            index.insert(i, i)
        # Verify all keys are searchable
        for i in range(20):
            self.assertEqual(index.search(i), [i])

    def test_many_inserts(self) -> None:
        index = BTreeIndex()
        for i in range(100):
            index.insert(i, i)
        for i in range(100):
            self.assertEqual(index.search(i), [i])

    def test_reverse_order_inserts(self) -> None:
        index = BTreeIndex()
        for i in range(50, 0, -1):
            index.insert(i, i)
        for i in range(1, 50):
            self.assertEqual(index.search(i), [i])

    def test_random_order_inserts(self) -> None:
        index = BTreeIndex()
        keys = [23, 5, 67, 12, 89, 34, 56, 78, 1, 45]
        for i, key in enumerate(keys):
            index.insert(key, i)
        for i, key in enumerate(keys):
            self.assertEqual(index.search(key), [i])


class TestBTreeRange(unittest.TestCase):
    """Test B-Tree range queries."""

    def test_range_search_basic(self) -> None:
        index = BTreeIndex()
        for i in range(20):
            index.insert(i, i)
        results = index.search_range(5, 10)
        keys = [r[0] for r in results]
        self.assertIn(5, keys)
        self.assertIn(10, keys)
        self.assertNotIn(4, keys)
        self.assertNotIn(11, keys)

    def test_range_search_empty(self) -> None:
        index = BTreeIndex()
        for i in range(10):
            index.insert(i, i)
        results = index.search_range(50, 60)
        self.assertEqual(results, [])


class TestBTreeGetAll(unittest.TestCase):
    """Test getting all entries."""

    def test_get_all_sorted(self) -> None:
        index = BTreeIndex()
        for i in range(10):
            index.insert(i, i)
        results = index.get_all()
        keys = [r[0] for r in results]
        self.assertEqual(keys, sorted(keys))

    def test_clear(self) -> None:
        index = BTreeIndex()
        for i in range(10):
            index.insert(i, i)
        index.clear()
        self.assertTrue(index.is_empty())
        self.assertEqual(index.search(5), [])


class TestBTreeWithDataTypes(unittest.TestCase):
    """Test B-Tree with different data types."""

    def test_string_keys(self) -> None:
        index = BTreeIndex()
        index.insert("apple", 0)
        index.insert("banana", 1)
        index.insert("cherry", 2)
        self.assertEqual(index.search("apple"), [0])
        self.assertEqual(index.search("banana"), [1])
        self.assertEqual(index.search("cherry"), [2])

    def test_float_keys(self) -> None:
        index = BTreeIndex()
        index.insert(1.5, 0)
        index.insert(2.5, 1)
        index.insert(3.5, 2)
        self.assertEqual(index.search(1.5), [0])
        self.assertEqual(index.search(2.5), [1])
        self.assertEqual(index.search(3.5), [2])


if __name__ == "__main__":
    unittest.main()
