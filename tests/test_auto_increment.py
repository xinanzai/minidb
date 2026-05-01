"""Tests for PRIMARY KEY auto-increment feature."""

import unittest
from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor, QueryResult


class TestPrimaryKeyAutoIncrement(unittest.TestCase):
    """Test auto-increment behavior for INT PRIMARY KEY columns."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_insert_without_pk_auto_increments(self) -> None:
        """When INSERT omits the PK column, it should auto-increment."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)"
        )

        exe.execute("INSERT INTO users (name, age) VALUES ('Alice', 30)")
        exe.execute("INSERT INTO users (name, age) VALUES ('Bob', 25)")
        exe.execute("INSERT INTO users (name, age) VALUES ('Charlie', 35)")

        result = exe.execute("SELECT * FROM users ORDER BY id")
        self.assertEqual(len(result.rows), 3)
        self.assertEqual(result.rows[0][0], 1)
        self.assertEqual(result.rows[0][1], "Alice")
        self.assertEqual(result.rows[1][0], 2)
        self.assertEqual(result.rows[1][1], "Bob")
        self.assertEqual(result.rows[2][0], 3)
        self.assertEqual(result.rows[2][1], "Charlie")

    def test_insert_with_explicit_pk_uses_given_value(self) -> None:
        """When INSERT specifies the PK column, it should use the given value."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)"
        )

        exe.execute("INSERT INTO users (id, name, age) VALUES (10, 'Alice', 30)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (20, 'Bob', 25)")

        result = exe.execute("SELECT * FROM users ORDER BY id")
        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.rows[0][0], 10)
        self.assertEqual(result.rows[1][0], 20)

    def test_mixed_explicit_and_auto_pk(self) -> None:
        """Mixing explicit PK and auto-increment should work correctly."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)"
        )

        exe.execute("INSERT INTO users (id, name, age) VALUES (5, 'Alice', 30)")
        exe.execute("INSERT INTO users (name, age) VALUES ('Bob', 25)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (100, 'Charlie', 35)")
        exe.execute("INSERT INTO users (name, age) VALUES ('Diana', 28)")

        result = exe.execute("SELECT * FROM users ORDER BY id")
        self.assertEqual(len(result.rows), 4)
        self.assertEqual(result.rows[0][0], 5)
        self.assertEqual(result.rows[0][1], "Alice")
        self.assertEqual(result.rows[1][0], 6)
        self.assertEqual(result.rows[1][1], "Bob")
        self.assertEqual(result.rows[2][0], 100)
        self.assertEqual(result.rows[2][1], "Charlie")
        self.assertEqual(result.rows[3][0], 101)
        self.assertEqual(result.rows[3][1], "Diana")

    def test_auto_pk_starts_from_1_on_empty_table(self) -> None:
        """Auto-increment should start from 1 when the table is empty."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT)"
        )

        exe.execute("INSERT INTO users (name) VALUES ('First')")

        result = exe.execute("SELECT id FROM users")
        self.assertEqual(result.rows[0][0], 1)

    def test_auto_pk_after_delete(self) -> None:
        """Auto-increment should continue after deletion, not reuse deleted IDs."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT)"
        )

        exe.execute("INSERT INTO users (name) VALUES ('A')")
        exe.execute("INSERT INTO users (name) VALUES ('B')")
        exe.execute("INSERT INTO users (name) VALUES ('C')")
        exe.execute("DELETE FROM users WHERE id = 2")

        exe.execute("INSERT INTO users (name) VALUES ('D')")

        result = exe.execute("SELECT id, name FROM users ORDER BY id")
        self.assertEqual(len(result.rows), 3)
        self.assertEqual(result.rows[0][0], 1)
        self.assertEqual(result.rows[0][1], "A")
        self.assertEqual(result.rows[1][0], 3)
        self.assertEqual(result.rows[1][1], "C")
        self.assertEqual(result.rows[2][0], 4)
        self.assertEqual(result.rows[2][1], "D")

    def test_no_auto_increment_for_non_pk_columns(self) -> None:
        """INT columns without PRIMARY KEY should NOT auto-increment."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE data (id INT PRIMARY KEY, seq INT, name TEXT)"
        )

        exe.execute("INSERT INTO data (name) VALUES ('test')")

        result = exe.execute("SELECT * FROM data")
        self.assertEqual(result.rows[0][0], 1)
        self.assertIsNone(result.rows[0][1])
        self.assertEqual(result.rows[0][2], "test")

    def test_all_columns_specified_no_auto_increment(self) -> None:
        """When all columns including PK are specified, use given values."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT)"
        )

        exe.execute("INSERT INTO users (id, name) VALUES (42, 'Alice')")

        result = exe.execute("SELECT * FROM users")
        self.assertEqual(result.rows[0][0], 42)

    def test_auto_pk_no_duplicate_values(self) -> None:
        """Auto-increment should never produce duplicate primary key values."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT)"
        )

        for i in range(50):
            exe.execute(f"INSERT INTO users (name) VALUES ('User{i}')")

        result = exe.execute("SELECT id FROM users")
        ids = [row[0] for row in result.rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, list(range(1, 51)))

    def test_auto_pk_with_multiple_rows_insert(self) -> None:
        """Auto-increment should work with multi-row INSERT."""
        exe = self._make_executor()
        exe.execute(
            "CREATE TABLE users (id INT PRIMARY KEY, name TEXT)"
        )

        exe.execute(
            "INSERT INTO users (name) VALUES ('A'), ('B'), ('C')"
        )

        result = exe.execute("SELECT * FROM users ORDER BY id")
        self.assertEqual(len(result.rows), 3)
        self.assertEqual(result.rows[0][0], 1)
        self.assertEqual(result.rows[1][0], 2)
        self.assertEqual(result.rows[2][0], 3)


if __name__ == "__main__":
    unittest.main()
