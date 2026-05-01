"""Adversarial tests for Catalog and Errors modules.

Extremely strict test cases to validate:
- SchemaManager edge cases (empty inputs, unicode, duplicates, etc.)
- TableSchema column lookup edge cases
- Error hierarchy correctness
- Primary key handling in various scenarios
- Case sensitivity and naming collision issues
"""

import unittest
from minidb.catalog.schema import SchemaManager, TableSchema, ColumnInfo
from minidb.parser.ast_nodes import ColumnDef, DataType
from minidb.errors import (
    MiniDBError,
    ParserError,
    LexerError,
    CatalogError,
    TableNotFoundError,
    ColumnNotFoundError,
    SchemaError,
    StorageError,
    MiniDBIndexError,
    ExecutionError,
    TypeMismatchError,
    ConstraintViolationError,
    PersistenceError,
)


class TestErrorHierarchy(unittest.TestCase):
    """Test that all custom exceptions follow the correct hierarchy."""

    def test_minidb_error_is_exception(self):
        self.assertTrue(issubclass(MiniDBError, Exception))

    def test_parser_error_inherits_minidb(self):
        self.assertTrue(issubclass(ParserError, MiniDBError))

    def test_lexer_error_inherits_minidb(self):
        self.assertTrue(issubclass(LexerError, MiniDBError))

    def test_catalog_error_inherits_minidb(self):
        self.assertTrue(issubclass(CatalogError, MiniDBError))

    def test_table_not_found_inherits_catalog(self):
        self.assertTrue(issubclass(TableNotFoundError, CatalogError))

    def test_column_not_found_inherits_catalog(self):
        self.assertTrue(issubclass(ColumnNotFoundError, CatalogError))

    def test_schema_error_inherits_catalog(self):
        self.assertTrue(issubclass(SchemaError, CatalogError))

    def test_storage_error_inherits_minidb(self):
        self.assertTrue(issubclass(StorageError, MiniDBError))

    def test_minidb_index_error_inherits_minidb(self):
        self.assertTrue(issubclass(MiniDBIndexError, MiniDBError))

    def test_minidb_index_error_not_builtin(self):
        """MiniDBIndexError must NOT shadow Python's built-in IndexError."""
        self.assertNotEqual(MiniDBIndexError, IndexError)

    def test_execution_error_inherits_minidb(self):
        self.assertTrue(issubclass(ExecutionError, MiniDBError))

    def test_type_mismatch_inherits_execution(self):
        self.assertTrue(issubclass(TypeMismatchError, ExecutionError))

    def test_constraint_violation_inherits_execution(self):
        self.assertTrue(issubclass(ConstraintViolationError, ExecutionError))

    def test_persistence_error_inherits_storage(self):
        self.assertTrue(issubclass(PersistenceError, StorageError))

    def test_all_errors_are_minidb_errors(self):
        """All custom errors should be catchable as MiniDBError."""
        errors = [
            ParserError,
            LexerError,
            CatalogError,
            TableNotFoundError,
            ColumnNotFoundError,
            SchemaError,
            StorageError,
            MiniDBIndexError,
            ExecutionError,
            TypeMismatchError,
            ConstraintViolationError,
            PersistenceError,
        ]
        for err_class in errors:
            with self.subTest(error=err_class.__name__):
                self.assertTrue(issubclass(err_class, MiniDBError))

    def test_catch_subclass_as_base(self):
        """TableNotFoundError should be catchable as CatalogError."""
        with self.assertRaises(CatalogError):
            raise TableNotFoundError("test")

    def test_catch_all_as_minidb(self):
        """All errors should be catchable as MiniDBError."""
        errors = [
            ParserError("parser"),
            LexerError("lexer"),
            TableNotFoundError("table"),
            ColumnNotFoundError("column"),
            SchemaError("schema"),
            StorageError("storage"),
            MiniDBIndexError("index"),
            ExecutionError("execution"),
            TypeMismatchError("type"),
            ConstraintViolationError("constraint"),
            PersistenceError("persistence"),
        ]
        for err in errors:
            with self.subTest(error=type(err).__name__):
                try:
                    raise err
                except MiniDBError:
                    pass
                else:
                    self.fail(f"{type(err).__name__} not caught by MiniDBError")

    def test_error_messages_preserved(self):
        msg = "custom error message"
        errors = [
            ParserError(msg),
            LexerError(msg),
            CatalogError(msg),
            TableNotFoundError(msg),
            ColumnNotFoundError(msg),
            SchemaError(msg),
            StorageError(msg),
            MiniDBIndexError(msg),
            ExecutionError(msg),
            TypeMismatchError(msg),
            ConstraintViolationError(msg),
            PersistenceError(msg),
        ]
        for err in errors:
            with self.subTest(error=type(err).__name__):
                self.assertEqual(str(err), msg)

    def test_minidb_index_error_distinguishable(self):
        """Python's IndexError and MiniDBIndexError must be distinct."""
        caught_by_index_error = False
        try:
            raise MiniDBIndexError("custom")
        except IndexError:
            caught_by_index_error = True
        except MiniDBError:
            pass  # MiniDBIndexError should be caught by MiniDBError
        
        self.assertFalse(caught_by_index_error, "MiniDBIndexError was caught by built-in IndexError!")
        
        # Verify MiniDBIndexError can be caught by its own type
        try:
            raise MiniDBIndexError("custom")
        except MiniDBIndexError:
            pass


class TestTableSchemaAdversarial(unittest.TestCase):
    """Test TableSchema with adversarial inputs."""

    def _create_schema(self, name, columns, primary_key=None):
        col_infos = [ColumnInfo(c[0], c[1]) for c in columns]
        return TableSchema(name, col_infos, primary_key or [])

    def test_empty_column_list(self):
        schema = self._create_schema("empty_table", [])
        self.assertEqual(schema.name, "empty_table")
        self.assertEqual(len(schema.columns), 0)

    def test_single_column(self):
        schema = self._create_schema("single", [("id", DataType.INT)])
        self.assertEqual(len(schema.columns), 1)
        self.assertEqual(schema.get_column_index("id"), 0)

    def test_duplicate_column_names(self):
        """Schema with duplicate column names - returns first match."""
        columns = [("id", DataType.INT), ("id", DataType.TEXT)]
        schema = self._create_schema("dup", columns)
        self.assertEqual(schema.get_column_index("id"), 0)

    def test_unicode_column_names(self):
        columns = [("列名", DataType.TEXT), ("id", DataType.INT)]
        schema = self._create_schema("unicode_table", columns)
        self.assertEqual(schema.get_column_index("列名"), 0)

    def test_emoji_column_names(self):
        columns = [("👍", DataType.TEXT), ("id", DataType.INT)]
        schema = self._create_schema("emoji_table", columns)
        self.assertEqual(schema.get_column_index("👍"), 0)

    def test_very_long_column_name(self):
        long_name = "a" * 10000
        columns = [(long_name, DataType.TEXT)]
        schema = self._create_schema("long_name_table", columns)
        self.assertEqual(schema.get_column_index(long_name), 0)

    def test_empty_string_column_name(self):
        columns = [("", DataType.TEXT), ("id", DataType.INT)]
        schema = self._create_schema("empty_col_table", columns)
        self.assertEqual(schema.get_column_index(""), 0)

    def test_whitespace_column_name(self):
        columns = [("   ", DataType.TEXT), ("id", DataType.INT)]
        schema = self._create_schema("ws_col_table", columns)
        self.assertEqual(schema.get_column_index("   "), 0)

    def test_case_sensitive_column_lookup(self):
        columns = [("ID", DataType.INT), ("id", DataType.TEXT)]
        schema = self._create_schema("case_table", columns)
        self.assertEqual(schema.get_column_index("ID"), 0)
        self.assertEqual(schema.get_column_index("id"), 1)

    def test_column_not_found_raises(self):
        schema = self._create_schema("test", [("id", DataType.INT)])
        with self.assertRaises(ColumnNotFoundError) as ctx:
            schema.get_column_index("nonexistent")
        self.assertIn("nonexistent", str(ctx.exception))
        self.assertIn("test", str(ctx.exception))

    def test_get_column_info(self):
        schema = self._create_schema("test", [("id", DataType.INT), ("name", DataType.TEXT)])
        col_info = schema.get_column_info("name")
        self.assertEqual(col_info.name, "name")
        self.assertEqual(col_info.data_type, DataType.TEXT)

    def test_get_column_info_not_found(self):
        schema = self._create_schema("test", [("id", DataType.INT)])
        with self.assertRaises(ColumnNotFoundError):
            schema.get_column_info("missing")

    def test_get_primary_key_from_list(self):
        schema = self._create_schema("test", [("id", DataType.INT), ("name", DataType.TEXT)], ["id"])
        self.assertEqual(schema.get_primary_key_column(), "id")

    def test_get_primary_key_from_column_flag(self):
        cols = [ColumnInfo("id", DataType.INT, is_primary_key=True), ColumnInfo("name", DataType.TEXT)]
        schema = TableSchema("test", cols, [])
        self.assertEqual(schema.get_primary_key_column(), "id")

    def test_get_primary_key_list_takes_precedence(self):
        """When both list and flag exist, list takes precedence."""
        cols = [ColumnInfo("id", DataType.INT, is_primary_key=False), ColumnInfo("name", DataType.TEXT, is_primary_key=True)]
        schema = TableSchema("test", cols, ["id"])
        self.assertEqual(schema.get_primary_key_column(), "id")

    def test_get_primary_key_none(self):
        schema = self._create_schema("test", [("id", DataType.INT)])
        self.assertIsNone(schema.get_primary_key_column())

    def test_get_primary_key_empty_list(self):
        schema = TableSchema("test", [], [])
        self.assertIsNone(schema.get_primary_key_column())

    def test_many_columns(self):
        """Test with a large number of columns."""
        columns = [(f"col_{i}", DataType.INT) for i in range(1000)]
        schema = self._create_schema("wide_table", columns)
        self.assertEqual(len(schema.columns), 1000)
        for i in range(1000):
            self.assertEqual(schema.get_column_index(f"col_{i}"), i)

    def test_schema_name_case_sensitivity(self):
        """TableSchema name is case-sensitive."""
        s1 = self._create_schema("Users", [("id", DataType.INT)])
        s2 = self._create_schema("users", [("id", DataType.INT)])
        self.assertEqual(s1.name, "Users")
        self.assertEqual(s2.name, "users")
        self.assertNotEqual(s1.name, s2.name)

    def test_primary_key_multiple_columns(self):
        """Composite primary key - only first column returned."""
        schema = self._create_schema("composite", [("a", DataType.INT), ("b", DataType.INT)], ["a", "b"])
        self.assertEqual(schema.get_primary_key_column(), "a")

    def test_column_data_types(self):
        """All DataType enum values."""
        columns = [
            ("int_col", DataType.INT),
            ("float_col", DataType.FLOAT),
            ("text_col", DataType.TEXT),
            ("bool_col", DataType.BOOL),
        ]
        schema = self._create_schema("types", columns)
        self.assertEqual(schema.get_column_info("int_col").data_type, DataType.INT)
        self.assertEqual(schema.get_column_info("float_col").data_type, DataType.FLOAT)
        self.assertEqual(schema.get_column_info("text_col").data_type, DataType.TEXT)
        self.assertEqual(schema.get_column_info("bool_col").data_type, DataType.BOOL)

    def test_special_characters_in_table_name(self):
        special_names = ["table-with-dash", "table.with.dots", "table_with_underscore"]
        for name in special_names:
            with self.subTest(name=name):
                schema = self._create_schema(name, [("id", DataType.INT)])
                self.assertEqual(schema.name, name)


class TestSchemaManagerAdversarial(unittest.TestCase):
    """Test SchemaManager with adversarial inputs."""

    def setUp(self):
        self.sm = SchemaManager()

    def _create_columns(self, definitions):
        return [ColumnDef(name, dtype, pk) for name, dtype, pk in definitions]

    def test_create_and_get_table(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("users", cols)
        schema = self.sm.get_schema("users")
        self.assertEqual(schema.name, "users")

    def test_create_duplicate_table_raises(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("users", cols)
        with self.assertRaises(SchemaError) as ctx:
            self.sm.create_table("users", cols)
        self.assertIn("already exists", str(ctx.exception))

    def test_drop_nonexistent_table_raises(self):
        with self.assertRaises(TableNotFoundError):
            self.sm.drop_table("nonexistent")

    def test_get_schema_nonexistent_raises(self):
        with self.assertRaises(TableNotFoundError):
            self.sm.get_schema("nonexistent")

    def test_drop_and_recreate(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("users", cols)
        self.sm.drop_table("users")
        self.assertFalse(self.sm.table_exists("users"))
        self.sm.create_table("users", cols)
        self.assertTrue(self.sm.table_exists("users"))

    def test_table_exists_case_sensitive(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("Users", cols)
        self.assertTrue(self.sm.table_exists("Users"))
        self.assertFalse(self.sm.table_exists("users"))

    def test_empty_table_name(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("", cols)
        self.assertTrue(self.sm.table_exists(""))
        schema = self.sm.get_schema("")
        self.assertEqual(schema.name, "")

    def test_unicode_table_name(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("用户表", cols)
        self.assertTrue(self.sm.table_exists("用户表"))
        schema = self.sm.get_schema("用户表")
        self.assertEqual(schema.name, "用户表")

    def test_very_long_table_name(self):
        name = "t" * 10000
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table(name, cols)
        self.assertTrue(self.sm.table_exists(name))

    def test_empty_columns_list(self):
        self.sm.create_table("empty", [])
        schema = self.sm.get_schema("empty")
        self.assertEqual(len(schema.columns), 0)

    def test_create_table_with_primary_key_list(self):
        cols = self._create_columns([("id", DataType.INT, False), ("name", DataType.TEXT, False)])
        self.sm.create_table("users", cols, primary_key=["id"])
        schema = self.sm.get_schema("users")
        self.assertEqual(schema.primary_key, ["id"])
        self.assertTrue(schema.columns[0].is_primary_key)
        self.assertFalse(schema.columns[1].is_primary_key)

    def test_create_table_with_inline_primary_key(self):
        cols = self._create_columns([("id", DataType.INT, True), ("name", DataType.TEXT, False)])
        self.sm.create_table("users", cols)
        schema = self.sm.get_schema("users")
        self.assertTrue(schema.columns[0].is_primary_key)

    def test_primary_key_list_overrides_inline(self):
        """When both inline PK and PK list specified, list takes precedence."""
        cols = self._create_columns([("id", DataType.INT, False), ("name", DataType.TEXT, True)])
        self.sm.create_table("users", cols, primary_key=["id"])
        schema = self.sm.get_schema("users")
        self.assertTrue(schema.columns[0].is_primary_key)
        self.assertFalse(schema.columns[1].is_primary_key)

    def test_get_all_table_names(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        self.sm.create_table("b", cols)
        self.sm.create_table("c", cols)
        names = self.sm.get_all_table_names()
        self.assertEqual(sorted(names), ["a", "b", "c"])

    def test_get_all_schemas(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        schemas = self.sm.get_all_schemas()
        self.assertIn("a", schemas)

    def test_clear_removes_all(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        self.sm.create_table("b", cols)
        self.sm.clear()
        self.assertEqual(len(self.sm.get_all_table_names()), 0)

    def test_schemas_after_clear(self):
        """get_all_schemas returns empty dict after clear."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        self.sm.clear()
        self.assertEqual(self.sm.get_all_schemas(), {})

    def test_get_all_schemas_is_copy(self):
        """Modifications to returned dict don't affect internal state."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        schemas = self.sm.get_all_schemas()
        schemas["fake"] = None
        self.assertNotIn("fake", self.sm.get_all_table_names())

    def test_get_all_table_names_is_copy(self):
        """Modifications to returned list don't affect internal state."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("a", cols)
        names = self.sm.get_all_table_names()
        names.append("fake")
        self.assertNotIn("fake", self.sm.get_all_table_names())

    def test_many_tables(self):
        """Create a large number of tables."""
        cols = self._create_columns([("id", DataType.INT, False)])
        for i in range(1000):
            self.sm.create_table(f"table_{i}", cols)
        self.assertEqual(len(self.sm.get_all_table_names()), 1000)

    def test_whitespace_table_name(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("   ", cols)
        self.assertTrue(self.sm.table_exists("   "))

    def test_null_like_table_name(self):
        """Table name containing 'None' string."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("None", cols)
        self.assertTrue(self.sm.table_exists("None"))

    def test_create_table_with_multiple_primary_keys(self):
        cols = self._create_columns([("a", DataType.INT, False), ("b", DataType.INT, False), ("c", DataType.TEXT, False)])
        self.sm.create_table("composite", cols, primary_key=["a", "b"])
        schema = self.sm.get_schema("composite")
        self.assertEqual(schema.primary_key, ["a", "b"])
        self.assertTrue(schema.columns[0].is_primary_key)
        self.assertTrue(schema.columns[1].is_primary_key)
        self.assertFalse(schema.columns[2].is_primary_key)

    def test_primary_key_with_nonexistent_column(self):
        """Primary key list references non-existent column - still accepted."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("bad_pk", cols, primary_key=["nonexistent"])
        schema = self.sm.get_schema("bad_pk")
        self.assertFalse(schema.columns[0].is_primary_key)

    def test_table_names_are_case_sensitive(self):
        """Table names are case-sensitive, so 'Users' and 'users' are different tables."""
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("Users", cols)
        self.sm.create_table("users", cols)  # Should succeed - different table
        self.assertTrue(self.sm.table_exists("Users"))
        self.assertTrue(self.sm.table_exists("users"))

    def test_drop_table_message(self):
        with self.assertRaises(TableNotFoundError) as ctx:
            self.sm.drop_table("missing_table")
        self.assertIn("missing_table", str(ctx.exception))
        self.assertIn("does not exist", str(ctx.exception))

    def test_get_schema_message(self):
        with self.assertRaises(TableNotFoundError) as ctx:
            self.sm.get_schema("missing_table")
        self.assertIn("missing_table", str(ctx.exception))

    def test_duplicate_schema_error_message(self):
        cols = self._create_columns([("id", DataType.INT, False)])
        self.sm.create_table("test", cols)
        with self.assertRaises(SchemaError) as ctx:
            self.sm.create_table("test", cols)
        self.assertIn("test", str(ctx.exception))


class TestColumnInfoAdversarial(unittest.TestCase):
    """Test ColumnInfo edge cases."""

    def test_basic_column_info(self):
        col = ColumnInfo("id", DataType.INT, False)
        self.assertEqual(col.name, "id")
        self.assertEqual(col.data_type, DataType.INT)
        self.assertFalse(col.is_primary_key)

    def test_primary_key_column(self):
        col = ColumnInfo("id", DataType.INT, True)
        self.assertTrue(col.is_primary_key)

    def test_all_data_types(self):
        for dtype in DataType:
            with self.subTest(dtype=dtype):
                col = ColumnInfo(f"col_{dtype}", dtype)
                self.assertEqual(col.data_type, dtype)

    def test_empty_name(self):
        col = ColumnInfo("", DataType.TEXT)
        self.assertEqual(col.name, "")

    def test_unicode_name(self):
        col = ColumnInfo("列名", DataType.TEXT)
        self.assertEqual(col.name, "列名")

    def test_dataclass_equality(self):
        col1 = ColumnInfo("id", DataType.INT, False)
        col2 = ColumnInfo("id", DataType.INT, False)
        col3 = ColumnInfo("id", DataType.INT, True)
        self.assertEqual(col1, col2)
        self.assertNotEqual(col1, col3)


if __name__ == "__main__":
    unittest.main()
