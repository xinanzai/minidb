"""Unit tests for persistence."""

import os
import shutil
import tempfile
import unittest
from minidb.catalog.schema import SchemaManager
from minidb.parser.ast_nodes import ColumnDef, DataType
from minidb.storage.index import BTreeIndex
from minidb.storage.table import Table
from minidb.storage.persistence import PersistenceManager


class TestPersistence(unittest.TestCase):
    """Test save and load database."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.mkdtemp()
        self._db_path = os.path.join(self._temp_dir, "testdb")
        self._schema_manager = SchemaManager()
        self._tables: dict[str, Table] = {}
        self._indexes: dict[str, BTreeIndex] = {}

        # Create a test table
        columns = [
            ColumnDef("id", DataType.INT, True),
            ColumnDef("name", DataType.TEXT),
            ColumnDef("age", DataType.INT),
        ]
        self._schema_manager.create_table("users", columns, ["id"])
        schema = self._schema_manager.get_schema("users")
        table = Table(schema)
        table.insert_values([1, "Alice", 30])
        table.insert_values([2, "Bob", 25])
        table.insert_values([3, "Charlie", 35])
        self._tables["users"] = table

        self._persistence = PersistenceManager(
            self._schema_manager, self._tables, self._indexes
        )

    def tearDown(self) -> None:
        if os.path.exists(self._temp_dir):
            shutil.rmtree(self._temp_dir)

    def test_save_and_load(self) -> None:
        self._persistence.save(self._db_path)

        # Create new instances
        new_schema_manager = SchemaManager()
        new_tables: dict[str, Table] = {}
        new_indexes: dict[str, BTreeIndex] = {}
        new_persistence = PersistenceManager(
            new_schema_manager, new_tables, new_indexes
        )
        new_persistence.load(self._db_path)

        # Verify schema
        self.assertTrue(new_schema_manager.table_exists("users"))
        schema = new_schema_manager.get_schema("users")
        self.assertEqual(schema.name, "users")
        self.assertEqual(len(schema.columns), 3)

        # Verify data
        table = new_tables["users"]
        self.assertEqual(table.row_count, 3)
        rows = table.scan()
        self.assertEqual(rows[0][0], 1)
        self.assertEqual(rows[0][1], "Alice")
        self.assertEqual(rows[0][2], 30)

    def test_save_creates_directory(self) -> None:
        new_path = os.path.join(self._db_path, "nested", "path")
        self._persistence.save(new_path)
        self.assertTrue(os.path.isdir(new_path))

    def test_load_nonexistent_path(self) -> None:
        with self.assertRaises(Exception):
            self._persistence.load("/nonexistent/path")


class TestPersistenceDataTypes(unittest.TestCase):
    """Test persistence with various data types."""

    def setUp(self) -> None:
        self._temp_dir = tempfile.mkdtemp()
        self._db_path = os.path.join(self._temp_dir, "testdb")
        self._schema_manager = SchemaManager()
        self._tables: dict[str, Table] = {}
        self._indexes: dict[str, BTreeIndex] = {}

        columns = [
            ColumnDef("id", DataType.INT, True),
            ColumnDef("score", DataType.FLOAT),
            ColumnDef("name", DataType.TEXT),
            ColumnDef("active", DataType.BOOL),
        ]
        self._schema_manager.create_table("data", columns, ["id"])
        schema = self._schema_manager.get_schema("data")
        table = Table(schema)
        table.insert_values([1, 95.5, "Alice", True])
        table.insert_values([2, 87.3, "Bob", False])
        table.insert_values([3, None, "Charlie", None])
        self._tables["data"] = table

        self._persistence = PersistenceManager(
            self._schema_manager, self._tables, self._indexes
        )

    def tearDown(self) -> None:
        if os.path.exists(self._temp_dir):
            shutil.rmtree(self._temp_dir)

    def test_all_data_types(self) -> None:
        self._persistence.save(self._db_path)

        new_schema_manager = SchemaManager()
        new_tables: dict[str, Table] = {}
        new_indexes: dict[str, BTreeIndex] = {}
        new_persistence = PersistenceManager(
            new_schema_manager, new_tables, new_indexes
        )
        new_persistence.load(self._db_path)

        table = new_tables["data"]
        rows = table.scan()

        # Row 1
        self.assertEqual(rows[0][0], 1)
        self.assertEqual(rows[0][1], 95.5)
        self.assertEqual(rows[0][2], "Alice")
        self.assertEqual(rows[0][3], True)

        # Row 2
        self.assertEqual(rows[1][3], False)

        # Row 3 (NULL values)
        self.assertIsNone(rows[2][1])
        self.assertIsNone(rows[2][3])


if __name__ == "__main__":
    unittest.main()
