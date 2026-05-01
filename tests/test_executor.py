"""Unit tests for the Query Executor."""

import unittest
from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor
from minidb.storage.index import BTreeIndex


class TestExecutorCreateDrop(unittest.TestCase):
    """Test CREATE and DROP TABLE."""

    def _make_executor(self) -> Executor:
        return Executor(
            SchemaManager(),
            {},
            {},
        )

    def test_create_table(self) -> None:
        exe = self._make_executor()
        result = exe.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        self.assertIn("users", exe._schema_manager.get_all_table_names())
        self.assertIn("users", exe._tables)

    def test_drop_table(self) -> None:
        exe = self._make_executor()
        exe.execute("CREATE TABLE users (id INT, name TEXT)")
        exe.execute("DROP TABLE users")
        self.assertNotIn("users", exe._schema_manager.get_all_table_names())

    def test_create_table_with_all_types(self) -> None:
        exe = self._make_executor()
        result = exe.execute("CREATE TABLE t (a INT, b FLOAT, c TEXT, d BOOL)")
        schema = exe._schema_manager.get_schema("t")
        self.assertEqual(len(schema.columns), 4)


class TestExecutorInsert(unittest.TestCase):
    """Test INSERT execution."""

    def _make_executor(self) -> Executor:
        exe = Executor(SchemaManager(), {}, {})
        exe.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        return exe

    def test_simple_insert(self) -> None:
        exe = self._make_executor()
        result = exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        self.assertEqual(exe._tables["users"].row_count, 1)

    def test_multiple_inserts(self) -> None:
        exe = self._make_executor()
        exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (2, 'Bob', 25)")
        self.assertEqual(exe._tables["users"].row_count, 2)

    def test_insert_duplicate_primary_key(self) -> None:
        exe = self._make_executor()
        exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        with self.assertRaises(Exception):
            exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Bob', 25)")


class TestExecutorSelect(unittest.TestCase):
    """Test SELECT execution."""

    def _setup_executor(self) -> Executor:
        exe = Executor(SchemaManager(), {}, {})
        exe.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (2, 'Bob', 25)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (3, 'Charlie', 35)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (4, 'Diana', 28)")
        return exe

    def test_select_all(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 4)

    def test_select_columns(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT name, age FROM users")
        self.assertEqual(len(result.columns), 2)
        self.assertEqual(result.columns, ["name", "age"])

    def test_select_where_equal(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE id = 2")
        self.assertEqual(len(result.rows), 1)

    def test_select_where_greater(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE age > 28")
        self.assertEqual(len(result.rows), 2)

    def test_select_where_and(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE age > 25 AND age < 35")
        self.assertEqual(len(result.rows), 2)

    def test_select_where_or(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE id = 1 OR id = 3")
        self.assertEqual(len(result.rows), 2)

    def test_select_where_like(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE name LIKE 'A%'")
        self.assertEqual(len(result.rows), 1)

    def test_select_order_by(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users ORDER BY age ASC")
        ages = [row[2] for row in result.rows]
        self.assertEqual(ages, sorted(ages))

    def test_select_order_by_desc(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users ORDER BY age DESC")
        ages = [row[2] for row in result.rows]
        self.assertEqual(ages, sorted(ages, reverse=True))

    def test_select_limit(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users LIMIT 2")
        self.assertEqual(len(result.rows), 2)

    def test_select_limit_offset(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users ORDER BY id LIMIT 2 OFFSET 1")
        self.assertEqual(len(result.rows), 2)

    def test_select_where_string_equal(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT * FROM users WHERE name = 'Alice'")
        self.assertEqual(len(result.rows), 1)


class TestExecutorDeleteUpdate(unittest.TestCase):
    """Test DELETE and UPDATE execution."""

    def _setup_executor(self) -> Executor:
        exe = Executor(SchemaManager(), {}, {})
        exe.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (2, 'Bob', 25)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (3, 'Charlie', 35)")
        return exe

    def test_delete_with_where(self) -> None:
        exe = self._setup_executor()
        exe.execute("DELETE FROM users WHERE id = 2")
        self.assertEqual(exe._tables["users"].row_count, 2)

    def test_delete_all(self) -> None:
        exe = self._setup_executor()
        exe.execute("DELETE FROM users")
        self.assertEqual(exe._tables["users"].row_count, 0)

    def test_update_with_where(self) -> None:
        exe = self._setup_executor()
        exe.execute("UPDATE users SET age = 100 WHERE id = 1")
        result = exe.execute("SELECT age FROM users WHERE id = 1")
        self.assertEqual(result.rows[0][0], 100)

    def test_update_all(self) -> None:
        exe = self._setup_executor()
        exe.execute("UPDATE users SET age = 50")
        self.assertEqual(exe._tables["users"].row_count, 3)
        for row in exe._tables["users"].scan():
            self.assertEqual(row[2], 50)


class TestExecutorAggregates(unittest.TestCase):
    """Test aggregate functions."""

    def _setup_executor(self) -> Executor:
        exe = Executor(SchemaManager(), {}, {})
        exe.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (2, 'Bob', 25)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (3, 'Alice', 35)")
        exe.execute("INSERT INTO users (id, name, age) VALUES (4, 'Diana', 28)")
        return exe

    def test_count_star(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT COUNT(*) FROM users")
        self.assertEqual(result.rows[0][0], 4)

    def test_sum(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT SUM(age) FROM users")
        self.assertEqual(result.rows[0][0], 118)

    def test_avg(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT AVG(age) FROM users")
        self.assertEqual(result.rows[0][0], 29.5)

    def test_min(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT MIN(age) FROM users")
        self.assertEqual(result.rows[0][0], 25)

    def test_max(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT MAX(age) FROM users")
        self.assertEqual(result.rows[0][0], 35)

    def test_group_by(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT name, COUNT(*) FROM users GROUP BY name")
        self.assertEqual(len(result.rows), 3)  # Alice, Bob, Diana

    def test_group_by_having(self) -> None:
        exe = self._setup_executor()
        result = exe.execute("SELECT name, COUNT(*) FROM users GROUP BY name HAVING COUNT(*) > 1")
        self.assertEqual(len(result.rows), 1)  # Only Alice
        self.assertEqual(result.rows[0][0], "Alice")
        self.assertEqual(result.rows[0][1], 2)


class TestExecutorJoins(unittest.TestCase):
    """Test JOIN execution."""

    def _setup_executor(self) -> Executor:
        exe = Executor(SchemaManager(), {}, {})
        exe.execute("CREATE TABLE departments (id INT PRIMARY KEY, dept_name TEXT)")
        exe.execute("CREATE TABLE employees (id INT PRIMARY KEY, name TEXT, dept_id INT)")
        exe.execute("INSERT INTO departments (id, dept_name) VALUES (1, 'Engineering')")
        exe.execute("INSERT INTO departments (id, dept_name) VALUES (2, 'Marketing')")
        exe.execute("INSERT INTO employees (id, name, dept_id) VALUES (1, 'Alice', 1)")
        exe.execute("INSERT INTO employees (id, name, dept_id) VALUES (2, 'Bob', 2)")
        exe.execute("INSERT INTO employees (id, name, dept_id) VALUES (3, 'Charlie', 1)")
        return exe

    def test_inner_join(self) -> None:
        exe = self._setup_executor()
        result = exe.execute(
            "SELECT * FROM employees INNER JOIN departments ON employees.dept_id = departments.id"
        )
        self.assertEqual(len(result.rows), 3)

    def test_join_with_filter(self) -> None:
        exe = self._setup_executor()
        result = exe.execute(
            "SELECT * FROM employees INNER JOIN departments "
            "ON employees.dept_id = departments.id WHERE departments.dept_name = 'Engineering'"
        )
        self.assertEqual(len(result.rows), 2)


class TestExecutorErrors(unittest.TestCase):
    """Test error handling."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_select_from_nonexistent_table(self) -> None:
        exe = self._make_executor()
        with self.assertRaises(Exception):
            exe.execute("SELECT * FROM nonexistent")

    def test_drop_nonexistent_table(self) -> None:
        exe = self._make_executor()
        with self.assertRaises(Exception):
            exe.execute("DROP TABLE nonexistent")


if __name__ == "__main__":
    unittest.main()
