"""Adversarial tests for Storage module - B+ Tree Index, Table, and Persistence."""

import os
import unittest
import tempfile
import shutil
import json
from minidb.storage.index import BTreeIndex, BTreeNode
from minidb.storage.table import Table, Row
from minidb.storage.persistence import PersistenceManager
from minidb.catalog.schema import ColumnDef, DataType, TableSchema, SchemaManager


class TestBTreeIndexEmpty(unittest.TestCase):
    """Adversarial tests for empty B+ Tree operations."""

    def test_search_empty_tree(self):
        """Search in empty tree should return empty list."""
        idx = BTreeIndex()
        result = idx.search(1)
        self.assertEqual(result, [])

    def test_search_range_empty_tree(self):
        """Range search in empty tree should return empty list."""
        idx = BTreeIndex()
        result = idx.search_range(1, 10)
        self.assertEqual(result, [])

    def test_get_all_empty_tree(self):
        """Get all from empty tree should return empty list."""
        idx = BTreeIndex()
        result = idx.get_all()
        self.assertEqual(result, [])

    def test_is_empty_on_new_tree(self):
        """New tree should be empty."""
        idx = BTreeIndex()
        self.assertTrue(idx.is_empty())

    def test_clear_empty_tree(self):
        """Clearing empty tree should not crash."""
        idx = BTreeIndex()
        idx.clear()
        self.assertTrue(idx.is_empty())


class TestBTreeIndexSingleElement(unittest.TestCase):
    """Adversarial tests for single-element B+ Tree."""

    def test_insert_and_search_single(self):
        """Insert and search single element."""
        idx = BTreeIndex()
        idx.insert(1, 100)
        result = idx.search(1)
        self.assertEqual(result, [100])

    def test_search_nonexistent_single_element(self):
        """Search for non-existent key in single-element tree."""
        idx = BTreeIndex()
        idx.insert(1, 100)
        result = idx.search(2)
        self.assertEqual(result, [])

    def test_insert_duplicate_single_element(self):
        """Insert duplicate key in single-element tree."""
        idx = BTreeIndex()
        idx.insert(1, 100)
        idx.insert(1, 101)
        result = idx.search(1)
        self.assertEqual(sorted(result), [100, 101])

    def test_search_range_single_element_within(self):
        """Range search that includes single element."""
        idx = BTreeIndex()
        idx.insert(5, 100)
        result = idx.search_range(1, 10)
        self.assertEqual(result, [(5, 100)])

    def test_search_range_single_element_below(self):
        """Range search below single element."""
        idx = BTreeIndex()
        idx.insert(5, 100)
        result = idx.search_range(1, 4)
        self.assertEqual(result, [])

    def test_search_range_single_element_above(self):
        """Range search above single element."""
        idx = BTreeIndex()
        idx.insert(5, 100)
        result = idx.search_range(6, 10)
        self.assertEqual(result, [])


class TestBTreeIndexFullNode(unittest.TestCase):
    """Adversarial tests for B+ Tree node splitting (ORDER=4, max 3 keys)."""

    def test_insert_four_keys_causes_split(self):
        """Inserting 4 keys should cause a split."""
        idx = BTreeIndex()
        idx.insert(1, 0)
        idx.insert(2, 1)
        idx.insert(3, 2)
        idx.insert(4, 3)  # This should trigger a split
        result = idx.search(2)
        self.assertEqual(result, [1])

    def test_insert_many_keys_maintains_order(self):
        """Inserting many keys should maintain sorted order."""
        idx = BTreeIndex()
        for i in range(1, 101):
            idx.insert(i, i * 10)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(keys))

    def test_insert_reverse_order(self):
        """Inserting keys in reverse order."""
        idx = BTreeIndex()
        for i in range(100, 0, -1):
            idx.insert(i, i * 10)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(keys))

    def test_insert_many_duplicates(self):
        """Inserting many duplicate keys."""
        idx = BTreeIndex()
        for i in range(100):
            idx.insert(1, i)
        result = idx.search(1)
        self.assertEqual(len(result), 100)
        self.assertEqual(sorted(result), list(range(100)))

    def test_insert_alternating_keys(self):
        """Inserting alternating keys."""
        idx = BTreeIndex()
        for i in range(50):
            idx.insert(i * 2, i * 2)
            idx.insert(i * 2 + 1, i * 2 + 1)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(keys))

    def test_search_range_across_split_nodes(self):
        """Range search should work across split nodes."""
        idx = BTreeIndex()
        for i in range(1, 11):
            idx.insert(i, i * 10)
        result = idx.search_range(4, 7)
        keys_found = [r[0] for r in result]
        self.assertEqual(keys_found, [4, 5, 6, 7])

    def test_range_search_full_overlap(self):
        """Range search that covers all keys."""
        idx = BTreeIndex()
        for i in range(1, 51):
            idx.insert(i, i)
        result = idx.search_range(1, 50)
        self.assertEqual(len(result), 50)

    def test_range_search_no_overlap(self):
        """Range search that covers no keys."""
        idx = BTreeIndex()
        for i in range(1, 51):
            idx.insert(i, i)
        result = idx.search_range(100, 200)
        self.assertEqual(result, [])

    def test_range_search_single_point(self):
        """Range search where low == high."""
        idx = BTreeIndex()
        for i in range(1, 51):
            idx.insert(i, i)
        result = idx.search_range(25, 25)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][0], 25)


class TestBTreeIndexStringKeys(unittest.TestCase):
    """Adversarial tests for B+ Tree with string keys."""

    def test_insert_string_keys(self):
        """Insert and search with string keys."""
        idx = BTreeIndex()
        idx.insert("apple", 0)
        idx.insert("banana", 1)
        idx.insert("cherry", 2)
        result = idx.search("banana")
        self.assertEqual(result, [1])

    def test_insert_empty_string_key(self):
        """Insert empty string as key."""
        idx = BTreeIndex()
        idx.insert("", 0)
        result = idx.search("")
        self.assertEqual(result, [0])

    def test_insert_unicode_keys(self):
        """Insert unicode string keys."""
        idx = BTreeIndex()
        idx.insert("日本語", 0)
        idx.insert("中文", 1)
        idx.insert("한국어", 2)
        result = idx.search("中文")
        self.assertEqual(result, [1])

    def test_insert_very_long_string_keys(self):
        """Insert very long string keys."""
        idx = BTreeIndex()
        long_key = "a" * 1000
        idx.insert(long_key, 0)
        result = idx.search(long_key)
        self.assertEqual(result, [0])

    def test_search_range_string_keys(self):
        """Range search with string keys."""
        idx = BTreeIndex()
        for word in ["apple", "banana", "cherry", "date", "elderberry"]:
            idx.insert(word, 0)
        result = idx.search_range("banana", "date")
        keys_found = [r[0] for r in result]
        self.assertEqual(keys_found, ["banana", "cherry", "date"])


class TestBTreeIndexMixedTypes(unittest.TestCase):
    """Adversarial tests for B+ Tree with mixed type keys."""

    def test_insert_none_key_raises(self):
        """Insert None as key should fail because None comparison is not supported."""
        idx = BTreeIndex()
        idx.insert(None, 0)
        # Searching for None should raise TypeError because '>' is not supported
        with self.assertRaises(TypeError):
            idx.search(None)

    def test_insert_boolean_keys(self):
        """Insert boolean keys."""
        idx = BTreeIndex()
        idx.insert(True, 0)
        idx.insert(False, 1)
        result = idx.search(True)
        self.assertEqual(result, [0])

    def test_insert_float_keys(self):
        """Insert float keys."""
        idx = BTreeIndex()
        idx.insert(1.5, 0)
        idx.insert(2.7, 1)
        idx.insert(3.14, 2)
        result = idx.search(2.7)
        self.assertEqual(result, [1])

    def test_insert_float_vs_int(self):
        """Insert float and int keys that are numerically equal."""
        idx = BTreeIndex()
        idx.insert(1.0, 0)
        idx.insert(1, 1)
        # In Python, 1.0 == 1, so they should be treated as the same key
        result = idx.search(1)
        self.assertIn(0, result)
        self.assertIn(1, result)

    def test_mixed_numeric_types(self):
        """Mix of int and float keys."""
        idx = BTreeIndex()
        idx.insert(1, 0)
        idx.insert(2.5, 1)
        idx.insert(3, 2)
        all_entries = idx.get_all()
        self.assertEqual(len(all_entries), 3)


class TestBTreeIndexEdgeCases(unittest.TestCase):
    """Adversarial edge cases for B+ Tree."""

    def test_insert_same_key_many_times(self):
        """Insert same key many times."""
        idx = BTreeIndex()
        for i in range(1000):
            idx.insert(42, i)
        result = idx.search(42)
        self.assertEqual(len(result), 1000)

    def test_insert_negative_numbers(self):
        """Insert negative numbers."""
        idx = BTreeIndex()
        for i in range(-50, 51):
            idx.insert(i, i)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(keys))

    def test_insert_zero(self):
        """Insert zero as key."""
        idx = BTreeIndex()
        idx.insert(0, 100)
        result = idx.search(0)
        self.assertEqual(result, [100])

    def test_clear_and_reuse(self):
        """Clear tree and reuse."""
        idx = BTreeIndex()
        for i in range(100):
            idx.insert(i, i)
        idx.clear()
        self.assertTrue(idx.is_empty())
        idx.insert(1, 100)
        result = idx.search(1)
        self.assertEqual(result, [100])

    def test_is_empty_after_insert(self):
        """Tree should not be empty after insert."""
        idx = BTreeIndex()
        idx.insert(1, 100)
        self.assertFalse(idx.is_empty())

    def test_get_all_preserves_order(self):
        """get_all should return entries in sorted key order."""
        idx = BTreeIndex()
        insert_order = [5, 2, 8, 1, 9, 3, 7, 4, 6]
        for k in insert_order:
            idx.insert(k, k * 10)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(insert_order))

    def test_range_search_boundary_exact_low(self):
        """Range search where low matches a key exactly."""
        idx = BTreeIndex()
        for i in range(1, 51):
            idx.insert(i, i)
        result = idx.search_range(25, 30)
        keys_found = [r[0] for r in result]
        self.assertEqual(keys_found, [25, 26, 27, 28, 29, 30])

    def test_range_search_boundary_exact_high(self):
        """Range search where high matches a key exactly."""
        idx = BTreeIndex()
        for i in range(1, 51):
            idx.insert(i, i)
        result = idx.search_range(20, 25)
        keys_found = [r[0] for r in result]
        self.assertEqual(keys_found, [20, 21, 22, 23, 24, 25])

    def test_negative_row_index(self):
        """Insert negative row index."""
        idx = BTreeIndex()
        idx.insert(1, -1)
        result = idx.search(1)
        self.assertEqual(result, [-1])

    def test_zero_row_index(self):
        """Insert zero row index."""
        idx = BTreeIndex()
        idx.insert(1, 0)
        result = idx.search(1)
        self.assertEqual(result, [0])

    def test_large_row_index(self):
        """Insert very large row index."""
        idx = BTreeIndex()
        idx.insert(1, 9999999)
        result = idx.search(1)
        self.assertEqual(result, [9999999])


class TestTableAdversarial(unittest.TestCase):
    """Adversarial tests for Table storage."""

    def _create_test_table(self):
        """Helper to create a test table."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
            ColumnDef("score", DataType.FLOAT),
        ]
        schema = TableSchema("test", columns)
        return Table(schema)

    def test_insert_empty_values(self):
        """Insert row with all None values."""
        table = self._create_test_table()
        table.insert_values([None, None, None])
        self.assertEqual(table.row_count, 1)
        row = table.get_row(0)
        self.assertIsNone(row[0])
        self.assertIsNone(row[1])
        self.assertIsNone(row[2])

    def test_insert_and_get_values(self):
        """Insert row and retrieve values."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 95.5])
        row = table.get_row(0)
        self.assertEqual(row[0], 1)
        self.assertEqual(row[1], "Alice")
        self.assertEqual(row[2], 95.5)

    def test_insert_multiple_rows(self):
        """Insert multiple rows and verify count."""
        table = self._create_test_table()
        for i in range(100):
            table.insert_values([i, f"name_{i}", float(i * 1.5)])
        self.assertEqual(table.row_count, 100)

    def test_insert_row_object(self):
        """Insert using Row object."""
        table = self._create_test_table()
        row = Row([42, "Test", 3.14])
        table.insert(row)
        self.assertEqual(table.row_count, 1)
        retrieved = table.get_row(0)
        self.assertEqual(retrieved[0], 42)

    def test_insert_wrong_length_raises(self):
        """Insert row with wrong number of columns should raise StorageError."""
        table = self._create_test_table()
        with self.assertRaises(Exception):  # StorageError
            table.insert_values([1, "Alice"])  # Missing score

    def test_insert_wrong_length_too_many(self):
        """Insert row with too many columns should raise."""
        table = self._create_test_table()
        with self.assertRaises(Exception):
            table.insert_values([1, "Alice", 95.5, "extra"])

    def test_get_row_out_of_range_raises(self):
        """Get row with out-of-range index should raise IndexError."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 95.5])
        with self.assertRaises(IndexError):
            table.get_row(1)

    def test_get_row_negative_index(self):
        """Get row with negative index should use Python negative indexing."""
        table = self._create_test_table()
        table.insert_values([1, "First", 1.0])
        table.insert_values([2, "Second", 2.0])
        row = table.get_row(-1)
        self.assertEqual(row[0], 2)

    def test_delete_with_predicate(self):
        """Delete rows matching predicate."""
        table = self._create_test_table()
        for i in range(10):
            table.insert_values([i, f"name_{i}", float(i)])
        deleted = table.delete(lambda row: row[0] is not None and row[0] < 5)
        self.assertEqual(deleted, 5)
        self.assertEqual(table.row_count, 5)

    def test_delete_no_matches(self):
        """Delete with no matching rows."""
        table = self._create_test_table()
        for i in range(10):
            table.insert_values([i, f"name_{i}", float(i)])
        deleted = table.delete(lambda row: row[0] is not None and row[0] > 100)
        self.assertEqual(deleted, 0)
        self.assertEqual(table.row_count, 10)

    def test_update_with_predicate(self):
        """Update rows matching predicate."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 90.0])
        table.insert_values([2, "Bob", 85.0])
        updated = table.update({2: 95.0}, lambda row: row[0] == 1)
        self.assertEqual(updated, 1)
        self.assertEqual(table.get_row(0)[2], 95.0)
        self.assertEqual(table.get_row(1)[2], 85.0)

    def test_update_multiple_columns(self):
        """Update multiple columns in matching rows."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 90.0])
        updated = table.update({1: "Alice Updated", 2: 100.0}, lambda row: row[0] == 1)
        self.assertEqual(updated, 1)
        row = table.get_row(0)
        self.assertEqual(row[1], "Alice Updated")
        self.assertEqual(row[2], 100.0)

    def test_scan_empty_table(self):
        """Scan empty table should return empty list."""
        table = self._create_test_table()
        result = table.scan()
        self.assertEqual(result, [])

    def test_scan_returns_copy(self):
        """Scan should return a copy, not the internal list."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 95.5])
        scan1 = table.scan()
        scan2 = table.scan()
        self.assertEqual(len(scan1), len(scan2))
        # Modifying scan result shouldn't affect table
        scan1.clear()
        self.assertEqual(table.row_count, 1)

    def test_scan_filtered(self):
        """Scan with filter should return matching rows."""
        table = self._create_test_table()
        for i in range(20):
            table.insert_values([i, f"name_{i}", float(i * 10)])
        result = table.scan_filtered(lambda row: row[0] is not None and row[0] >= 15)
        self.assertEqual(len(result), 5)

    def test_to_dicts(self):
        """Convert all rows to dictionaries."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 95.5])
        dicts = table.to_dicts()
        self.assertEqual(len(dicts), 1)
        self.assertEqual(dicts[0]["id"], 1)
        self.assertEqual(dicts[0]["name"], "Alice")
        self.assertEqual(dicts[0]["score"], 95.5)

    def test_clear_table(self):
        """Clear should remove all rows."""
        table = self._create_test_table()
        for i in range(100):
            table.insert_values([i, f"name_{i}", float(i)])
        table.clear()
        self.assertEqual(table.row_count, 0)
        self.assertEqual(table.scan(), [])

    def test_insert_unicode_values(self):
        """Insert rows with unicode values."""
        table = self._create_test_table()
        table.insert_values([1, "日本語テスト", 1.0])
        table.insert_values([2, "中文测试", 2.0])
        table.insert_values([3, "한국어 테스트", 3.0])
        self.assertEqual(table.row_count, 3)
        self.assertEqual(table.get_row(0)[1], "日本語テスト")

    def test_insert_very_long_text(self):
        """Insert very long text values."""
        table = self._create_test_table()
        long_text = "a" * 100000
        table.insert_values([1, long_text, 1.0])
        self.assertEqual(table.get_row(0)[1], long_text)

    def test_insert_null_bytes_in_text(self):
        """Insert text with null bytes."""
        table = self._create_test_table()
        table.insert_values([1, "test\x00null\x00bytes", 1.0])
        self.assertEqual(table.get_row(0)[1], "test\x00null\x00bytes")

    def test_many_rows_performance(self):
        """Table should handle many rows efficiently."""
        table = self._create_test_table()
        for i in range(10000):
            table.insert_values([i, f"name_{i}", float(i)])
        self.assertEqual(table.row_count, 10000)
        row = table.get_row(9999)
        self.assertEqual(row[0], 9999)

    def test_row_from_dict(self):
        """Create row from dictionary."""
        table = self._create_test_table()
        row = Row.from_dict({"id": 42, "name": "Test", "score": 3.14}, table.schema)
        table.insert(row)
        self.assertEqual(table.get_row(0)[0], 42)

    def test_row_from_dict_missing_column_raises(self):
        """Create row from dict with missing column should raise."""
        table = self._create_test_table()
        with self.assertRaises(Exception):
            Row.from_dict({"id": 42, "name": "Test"}, table.schema)

    def test_row_copy(self):
        """Row copy should be independent."""
        table = self._create_test_table()
        table.insert_values([1, "Alice", 95.5])
        original = table.get_row(0)
        copy = original.copy()
        copy[0] = 999
        self.assertEqual(table.get_row(0)[0], 1)
        self.assertEqual(copy[0], 999)

    def test_schema_property(self):
        """Schema property should return the schema."""
        table = self._create_test_table()
        self.assertEqual(table.schema.name, "test")
        self.assertEqual(len(table.schema.columns), 3)

    def test_insert_bool_as_int(self):
        """Insert boolean value in INT column."""
        table = self._create_test_table()
        table.insert_values([True, "name", 1.0])
        # Bool is a subclass of int in Python, this might be stored as-is
        row = table.get_row(0)
        self.assertEqual(row[0], True)

    def test_insert_float_that_is_int(self):
        """Insert float value that's a whole number in INT column."""
        table = self._create_test_table()
        table.insert_values([5.0, "name", 1.0])
        row = table.get_row(0)
        # Should be stored as 5.0, type coercion happens separately
        self.assertEqual(row[0], 5.0)


class TestTableIndexIntegration(unittest.TestCase):
    """Adversarial tests for Table + BTreeIndex external integration."""

    def _create_table_with_index(self):
        """Helper to create a table with external index."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("test", columns)
        table = Table(schema)
        idx = BTreeIndex()
        idx.name = "idx_name"
        idx.column_name = "name"
        return table, idx

    def test_index_insert_sync(self):
        """Insert row and maintain external index."""
        table, idx = self._create_table_with_index()
        table.insert_values([1, "Alice"])
        idx.insert("Alice", 0)  # Manually sync index
        result = idx.search("Alice")
        self.assertEqual(result, [0])

    def test_index_multiple_same_keys(self):
        """Index should handle multiple rows with same key."""
        table, idx = self._create_table_with_index()
        for i in range(100):
            table.insert_values([i, "same_name"])
            idx.insert("same_name", i)
        result = idx.search("same_name")
        self.assertEqual(len(result), 100)

    def test_index_range_search(self):
        """External index range search."""
        table, idx = self._create_table_with_index()
        for i, letter in enumerate(["a", "b", "c", "d", "e"]):
            table.insert_values([i, letter])
            idx.insert(letter, i)
        result = idx.search_range("b", "d")
        keys_found = [r[0] for r in result]
        self.assertEqual(keys_found, ["b", "c", "d"])

    def test_index_after_table_operations(self):
        """Index should be manually maintained after table ops."""
        table, idx = self._create_table_with_index()
        table.insert_values([1, "Alice"])
        idx.insert("Alice", 0)
        table.insert_values([2, "Bob"])
        idx.insert("Bob", 1)
        table.insert_values([3, "Alice"])
        idx.insert("Alice", 2)
        result = idx.search("Alice")
        self.assertEqual(sorted(result), [0, 2])

    def test_text_column_index_with_unicode(self):
        """Index on TEXT column with unicode values."""
        table, idx = self._create_table_with_index()
        table.insert_values([1, "日本語"])
        idx.insert("日本語", 0)
        table.insert_values([2, "中文"])
        idx.insert("中文", 1)
        result = idx.search("中文")
        self.assertEqual(result, [1])

    def test_index_get_all_sorted(self):
        """Index get_all should return sorted entries."""
        table, idx = self._create_table_with_index()
        insert_order = ["e", "a", "c", "b", "d"]
        for i, name in enumerate(insert_order):
            table.insert_values([i, name])
            idx.insert(name, i)
        all_entries = idx.get_all()
        keys = [entry[0] for entry in all_entries]
        self.assertEqual(keys, sorted(insert_order))

    def test_separate_indexes_for_columns(self):
        """Can have separate indexes for different columns."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
            ColumnDef("age", DataType.INT),
        ]
        schema = TableSchema("users", columns)
        table = Table(schema)
        idx_name = BTreeIndex()
        idx_name.name = "idx_name"
        idx_name.column_name = "name"
        idx_age = BTreeIndex()
        idx_age.name = "idx_age"
        idx_age.column_name = "age"

        table.insert_values([1, "Alice", 30])
        idx_name.insert("Alice", 0)
        idx_age.insert(30, 0)

        table.insert_values([2, "Bob", 25])
        idx_name.insert("Bob", 1)
        idx_age.insert(25, 1)

        self.assertEqual(idx_name.search("Alice"), [0])
        self.assertEqual(idx_age.search(30), [0])


class TestPersistenceAdversarial(unittest.TestCase):
    """Adversarial tests for persistence."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _create_persistence_manager(self, tables_dict, indexes_dict):
        """Helper to create persistence manager."""
        schema_mgr = SchemaManager()
        for name, table in tables_dict.items():
            schema_mgr.create_table(table.schema.name, table.schema.columns, table.schema.primary_key)
        return PersistenceManager(schema_mgr, tables_dict, indexes_dict), schema_mgr, tables_dict, indexes_dict

    def _create_test_table(self):
        """Helper to create a test table with data."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
            ColumnDef("score", DataType.FLOAT),
        ]
        schema = TableSchema("users", columns)
        table = Table(schema)
        table.insert_values([1, "Alice", 95.5])
        table.insert_values([2, "Bob", 87.3])
        return table

    def test_save_and_load_database(self):
        """Save and load entire database should preserve data."""
        table = self._create_test_table()
        tables = {"users": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertIn("users", tables2)
        loaded = tables2["users"]
        self.assertEqual(loaded.row_count, 2)
        self.assertEqual(loaded.get_row(0)[0], 1)
        self.assertEqual(loaded.get_row(0)[1], "Alice")

    def test_save_and_load_empty_table(self):
        """Save and load empty table."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("empty", columns)
        table = Table(schema)
        tables = {"empty": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertIn("empty", tables2)
        self.assertEqual(tables2["empty"].row_count, 0)

    def test_save_and_load_table_with_none_values(self):
        """Save and load table with None values."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("test", columns)
        table = Table(schema)
        table.insert_values([1, None])
        tables = {"test": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertIsNone(tables2["test"].get_row(0)[1])

    def test_save_and_load_indexes(self):
        """Save and load indexes with INT keys."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("users", columns)
        table = Table(schema)
        table.insert_values([1, "Alice"])
        table.insert_values([2, "Bob"])

        idx = BTreeIndex()
        idx.name = "idx_id"
        idx.column_name = "id"
        idx.insert(1, 0)
        idx.insert(2, 1)

        tables = {"users": table}
        indexes = {"idx_id": idx}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertIn("idx_id", indexes2)
        result = indexes2["idx_id"].search(1)
        self.assertEqual(len(result), 1)

    def test_save_and_load_nonexistent_path(self):
        """Load from non-existent path should raise error."""
        schema_mgr = SchemaManager()
        tables = {}
        indexes = {}
        pm = PersistenceManager(schema_mgr, tables, indexes)
        with self.assertRaises(Exception):
            pm.load("/nonexistent/path/that/does/not/exist")

    def test_save_creates_directory(self):
        """Save should create directory if it doesn't exist."""
        table = self._create_test_table()
        tables = {"users": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        nested_dir = os.path.join(self.test_dir, "nested", "dir")
        pm.save(nested_dir)
        self.assertTrue(os.path.exists(nested_dir))

    def test_save_and_load_large_table(self):
        """Save and load table with many rows."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("large", columns)
        table = Table(schema)
        for i in range(1000):
            table.insert_values([i, f"name_{i}"])
        tables = {"large": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        loaded = tables2["large"]
        self.assertEqual(loaded.row_count, 1000)
        self.assertEqual(loaded.get_row(500)[0], 500)

    def test_save_and_load_unicode_text(self):
        """Save and load table with unicode text."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("text", DataType.TEXT),
        ]
        schema = TableSchema("unicode_table", columns)
        table = Table(schema)
        table.insert_values([1, "日本語テスト中文测试한국어"])
        tables = {"unicode_table": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertEqual(tables2["unicode_table"].get_row(0)[1], "日本語テスト中文测试한국어")

    def test_save_and_load_very_long_text(self):
        """Save and load table with very long text."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("text", DataType.TEXT),
        ]
        schema = TableSchema("long_text", columns)
        table = Table(schema)
        table.insert_values([1, "x" * 10000])
        tables = {"long_text": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertEqual(len(tables2["long_text"].get_row(0)[1]), 10000)

    def test_save_and_load_bool_values(self):
        """Save and load table with boolean values."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("active", DataType.BOOL),
        ]
        schema = TableSchema("bools", columns)
        table = Table(schema)
        table.insert_values([1, True])
        table.insert_values([2, False])
        tables = {"bools": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertEqual(tables2["bools"].get_row(0)[1], True)
        self.assertEqual(tables2["bools"].get_row(1)[1], False)

    def test_save_and_load_float_values(self):
        """Save and load table with float values."""
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("score", DataType.FLOAT),
        ]
        schema = TableSchema("scores", columns)
        table = Table(schema)
        table.insert_values([1, 3.14159])
        table.insert_values([2, 2.71828])
        tables = {"scores": table}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertAlmostEqual(tables2["scores"].get_row(0)[1], 3.14159, places=5)

    def test_save_multiple_tables(self):
        """Save and load multiple tables."""
        schema1 = TableSchema("users", [ColumnDef("id", DataType.INT), ColumnDef("name", DataType.TEXT)])
        schema2 = TableSchema("posts", [ColumnDef("id", DataType.INT), ColumnDef("title", DataType.TEXT)])
        t1 = Table(schema1)
        t2 = Table(schema2)
        t1.insert_values([1, "Alice"])
        t2.insert_values([1, "Post1"])
        tables = {"users": t1, "posts": t2}
        indexes = {}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        self.assertIn("users", tables2)
        self.assertIn("posts", tables2)
        self.assertEqual(tables2["users"].row_count, 1)
        self.assertEqual(tables2["posts"].row_count, 1)

    def test_persistence_text_index_key_type_bug(self):
        """BUG: _load_indexes hardcodes DataType.INT for key deserialization.

        When an index is on a TEXT column, saving works fine (keys are serialized),
        but loading has a latent bug: it hardcodes DataType.INT for all keys.

        Currently this doesn't fail because _deserialize_value ignores the data_type
        parameter and returns raw data. But if _deserialize_value is ever fixed to
        actually enforce type conversion, TEXT indexes will break.

        The correct fix is to store and restore the actual column data type.
        """
        columns = [
            ColumnDef("id", DataType.INT),
            ColumnDef("name", DataType.TEXT),
        ]
        schema = TableSchema("test", columns)
        table = Table(schema)
        table.insert_values([1, "Alice"])
        table.insert_values([2, "Bob"])
        table.insert_values([3, "Charlie"])

        idx = BTreeIndex()
        idx.name = "idx_name"
        idx.column_name = "name"
        idx.insert("Alice", 0)
        idx.insert("Bob", 1)
        idx.insert("Charlie", 2)

        tables = {"test": table}
        indexes = {"idx_name": idx}
        pm, _, _, _ = self._create_persistence_manager(tables, indexes)
        pm.save(self.test_dir)

        # Verify the index data was saved correctly
        with open(os.path.join(self.test_dir, "indexes.json"), "r") as f:
            saved_data = json.load(f)
        # The key should be saved as a string "Alice", not as INT
        self.assertEqual(saved_data[0]["entries"][0]["key"], "Alice")

        # Load and verify - currently passes only because _deserialize_value
        # ignores the hardcoded DataType.INT parameter
        schema_mgr2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        pm2 = PersistenceManager(schema_mgr2, tables2, indexes2)
        pm2.load(self.test_dir)

        # The loaded index should be able to search TEXT keys
        idx_loaded = indexes2.get("idx_name")
        self.assertIsNotNone(idx_loaded)
        result = idx_loaded.search("Alice")
        self.assertEqual(len(result), 1)

        # Verify the key is still a string (not converted to int)
        all_entries = idx_loaded.get_all()
        first_key = all_entries[0][0]
        self.assertIsInstance(first_key, str)  # Should be str, not int


if __name__ == "__main__":
    unittest.main()
