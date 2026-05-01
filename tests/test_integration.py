"""Integration tests for MiniDB end-to-end functionality.

Tests complete workflows across multiple modules:
- Full CRUD operations
- Persistence (save/load)
- Complex queries with multiple tables
- Index operations
- Transaction-like scenarios
- Edge cases across module boundaries
"""

import unittest
import os
import tempfile
import shutil

from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor, QueryResult
from minidb.storage.table import Table
from minidb.storage.index import BTreeIndex
from minidb.errors import (
    ConstraintViolationError,
    TableNotFoundError,
    SchemaError,
)


class TestIntegrationCRUD(unittest.TestCase):
    """Test complete CRUD workflows."""

    def setUp(self):
        self.schema_manager = SchemaManager()
        self.tables = {}
        self.indexes = {}
        self.executor = Executor(self.schema_manager, self.tables, self.indexes)
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def execute(self, sql: str) -> QueryResult:
        return self.executor.execute(sql)

    def test_full_crud_workflow(self):
        """Create -> Insert -> Read -> Update -> Delete -> Drop."""
        # Create
        self.execute("CREATE TABLE products (id INT PRIMARY KEY, name TEXT, price FLOAT, quantity INT)")

        # Insert
        self.execute("INSERT INTO products (name, price, quantity) VALUES ('Widget', 9.99, 100)")
        self.execute("INSERT INTO products (name, price, quantity) VALUES ('Gadget', 19.99, 50)")
        self.execute("INSERT INTO products (name, price, quantity) VALUES ('Doohickey', 4.99, 200)")

        # Read - select all
        result = self.execute("SELECT * FROM products")
        self.assertEqual(len(result.rows), 3)

        # Read - with filter
        result = self.execute("SELECT * FROM products WHERE price > 10")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][1], "Gadget")

        # Read - aggregation
        result = self.execute("SELECT COUNT(*), SUM(price), AVG(price) FROM products")
        self.assertEqual(result.rows[0][0], 3)

        # Update
        result = self.execute("UPDATE products SET price = price * 1.1 WHERE id = 1")
        self.assertEqual(result.rows_affected, 1)

        # Delete
        result = self.execute("DELETE FROM products WHERE id = 3")
        self.assertEqual(result.rows_affected, 1)

        # Verify delete
        result = self.execute("SELECT * FROM products")
        self.assertEqual(len(result.rows), 2)

        # Drop
        self.execute("DROP TABLE products")
        with self.assertRaises(TableNotFoundError):
            self.execute("SELECT * FROM products")

    def test_multiple_tables_workflow(self):
        """Test operations across multiple related tables."""
        # Create related tables
        self.execute("CREATE TABLE customers (id INT PRIMARY KEY, name TEXT, email TEXT)")
        self.execute("CREATE TABLE orders (id INT PRIMARY KEY, customer_id INT, total FLOAT)")
        self.execute("CREATE TABLE order_items (order_id INT, product TEXT, quantity INT, price FLOAT)")

        # Insert customers
        self.execute("INSERT INTO customers VALUES (1, 'Alice', 'alice@example.com')")
        self.execute("INSERT INTO customers VALUES (2, 'Bob', 'bob@example.com')")
        self.execute("INSERT INTO customers VALUES (3, 'Charlie', 'charlie@example.com')")

        # Insert orders
        self.execute("INSERT INTO orders VALUES (1, 1, 100.0)")
        self.execute("INSERT INTO orders VALUES (2, 1, 250.0)")
        self.execute("INSERT INTO orders VALUES (3, 2, 75.0)")

        # Insert order items
        self.execute("INSERT INTO order_items VALUES (1, 'Widget', 2, 50.0)")
        self.execute("INSERT INTO order_items VALUES (2, 'Gadget', 5, 50.0)")
        self.execute("INSERT INTO order_items VALUES (3, 'Doohickey', 3, 25.0)")

        # Query customers with their order count
        result = self.execute("SELECT customers.name, COUNT(orders.id) FROM customers JOIN orders ON customers.id = orders.customer_id GROUP BY customers.name")
        self.assertEqual(len(result.rows), 2)  # Alice and Bob have orders

    def test_primary_key_constraints(self):
        """Test primary key auto-increment and uniqueness."""
        self.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT)")

        # Insert without PK - should auto-increment
        self.execute("INSERT INTO users (name) VALUES ('Alice')")
        self.execute("INSERT INTO users (name) VALUES ('Bob')")
        self.execute("INSERT INTO users (name) VALUES ('Charlie')")

        # Verify auto-incremented IDs
        result = self.execute("SELECT id, name FROM users ORDER BY id")
        self.assertEqual(result.rows[0], [1, "Alice"])
        self.assertEqual(result.rows[1], [2, "Bob"])
        self.assertEqual(result.rows[2], [3, "Charlie"])

        # Insert with explicit PK
        self.execute("INSERT INTO users VALUES (10, 'Dave')")

        # Verify duplicate PK raises error
        with self.assertRaises(ConstraintViolationError):
            self.execute("INSERT INTO users VALUES (1, 'Eve')")

        # Next auto-increment should be 11 (max + 1)
        self.execute("INSERT INTO users (name) VALUES ('Frank')")
        result = self.execute("SELECT id FROM users WHERE name = 'Frank'")
        self.assertEqual(result.rows[0][0], 11)

    def test_text_and_special_characters(self):
        """Test text handling with special characters."""
        self.execute("CREATE TABLE messages (id INT, msg TEXT)")

        # Special characters
        self.execute("INSERT INTO messages VALUES (1, 'Hello, World!')")
        self.execute("INSERT INTO messages VALUES (2, 'Line1\nLine2')")
        self.execute("INSERT INTO messages VALUES (3, 'Tab\there')")
        self.execute("INSERT INTO messages VALUES (4, 'Quote\"here')")
        self.execute("INSERT INTO messages VALUES (5, 'Unicode: \\u4f60\\u597d')")

        result = self.execute("SELECT * FROM messages")
        self.assertEqual(len(result.rows), 5)

    def test_empty_and_null_values(self):
        """Test handling of empty and NULL values."""
        self.execute("CREATE TABLE sparse (id INT, val INT, msg TEXT)")

        self.execute("INSERT INTO sparse VALUES (1, NULL, NULL)")
        self.execute("INSERT INTO sparse VALUES (2, 0, '')")
        self.execute("INSERT INTO sparse VALUES (3, 42, 'data')")

        # COUNT with NULL
        result = self.execute("SELECT COUNT(val) FROM sparse")
        self.assertEqual(result.rows[0][0], 2)

        # SUM with NULL
        result = self.execute("SELECT SUM(val) FROM sparse")
        self.assertEqual(result.rows[0][0], 42)

        # WHERE IS NULL
        result = self.execute("SELECT * FROM sparse WHERE val IS NULL")
        self.assertEqual(len(result.rows), 1)


class TestIntegrationPersistence(unittest.TestCase):
    """Test database persistence."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_save_and_load(self):
        """Save database to disk and reload."""
        from minidb.storage.persistence import PersistenceManager

        schema_manager = SchemaManager()
        tables = {}
        indexes = {}
        executor = Executor(schema_manager, tables, indexes)

        # Create and populate
        executor.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        executor.execute("INSERT INTO users VALUES (1, 'Alice', 30)")
        executor.execute("INSERT INTO users VALUES (2, 'Bob', 25)")

        # Save
        persistence = PersistenceManager(schema_manager, tables, indexes)
        persistence.save(self.temp_dir)

        # Create new executor and load
        schema_manager2 = SchemaManager()
        tables2 = {}
        indexes2 = {}
        executor2 = Executor(schema_manager2, tables2, indexes2)

        persistence2 = PersistenceManager(schema_manager2, tables2, indexes2)
        persistence2.load(self.temp_dir)

        # Verify data
        result = executor2.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.rows[0][0], 1)
        self.assertEqual(result.rows[0][1], "Alice")

    def test_load_nonexistent_directory(self):
        """Loading from non-existent directory should raise PersistenceError."""
        from minidb.storage.persistence import PersistenceManager
        from minidb.errors import PersistenceError

        schema_manager = SchemaManager()
        tables = {}
        indexes = {}
        persistence = PersistenceManager(schema_manager, tables, indexes)

        with self.assertRaises(PersistenceError):
            persistence.load("/nonexistent/path/that/does/not/exist")


class TestIntegrationIndexes(unittest.TestCase):
    """Test index operations."""

    def setUp(self):
        self.schema_manager = SchemaManager()
        self.tables = {}
        self.indexes = {}
        self.executor = Executor(self.schema_manager, self.tables, self.indexes)

    def execute(self, sql: str) -> QueryResult:
        return self.executor.execute(sql)

    def test_create_index(self):
        """Create index on a column."""
        self.execute("CREATE TABLE users (id INT, name TEXT, email TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice', 'alice@example.com')")
        self.execute("INSERT INTO users VALUES (2, 'Bob', 'bob@example.com')")
        self.execute("INSERT INTO users VALUES (3, 'Charlie', 'charlie@example.com')")

        result = self.execute("CREATE INDEX idx_email ON users(email)")
        self.assertIn("created", result.message.lower())

    def test_drop_table_removes_indexes(self):
        """Dropping a table should remove its indexes."""
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("CREATE INDEX idx_name ON users(name)")

        # Verify index exists
        self.assertIn("idx_name", self.indexes)

        # Drop table
        self.execute("DROP TABLE users")

        # Verify index is removed
        self.assertNotIn("idx_name", self.indexes)

    def test_update_rebuilds_indexes(self):
        """UPDATE should rebuild indexes."""
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("CREATE INDEX idx_name ON users(name)")

        # Update
        self.execute("UPDATE users SET name = 'Bob' WHERE id = 1")

        # Verify update worked
        result = self.execute("SELECT name FROM users WHERE id = 1")
        self.assertEqual(result.rows[0][0], "Bob")

    def test_delete_rebuilds_indexes(self):
        """DELETE should rebuild indexes."""
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        self.execute("CREATE INDEX idx_name ON users(name)")

        # Delete
        self.execute("DELETE FROM users WHERE id = 1")

        # Verify delete worked
        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 1)


class TestIntegrationComplexQueries(unittest.TestCase):
    """Test complex query scenarios."""

    def setUp(self):
        self.schema_manager = SchemaManager()
        self.tables = {}
        self.indexes = {}
        self.executor = Executor(self.schema_manager, self.tables, self.indexes)

    def execute(self, sql: str) -> QueryResult:
        return self.executor.execute(sql)

    def _setup_employees(self):
        """Set up employee database for testing."""
        self.execute("CREATE TABLE departments (id INT PRIMARY KEY, name TEXT, budget FLOAT)")
        self.execute("CREATE TABLE employees (id INT PRIMARY KEY, name TEXT, dept_id INT, salary FLOAT, manager_id INT)")

        # Departments
        self.execute("INSERT INTO departments VALUES (1, 'Engineering', 1000000)")
        self.execute("INSERT INTO departments VALUES (2, 'Marketing', 500000)")
        self.execute("INSERT INTO departments VALUES (3, 'Sales', 750000)")

        # Employees
        self.execute("INSERT INTO employees VALUES (1, 'Alice', 1, 100000, NULL)")
        self.execute("INSERT INTO employees VALUES (2, 'Bob', 1, 80000, 1)")
        self.execute("INSERT INTO employees VALUES (3, 'Charlie', 2, 70000, NULL)")
        self.execute("INSERT INTO employees VALUES (4, 'Diana', 3, 90000, NULL)")
        self.execute("INSERT INTO employees VALUES (5, 'Eve', 1, 75000, 1)")

    def test_employee_department_stats(self):
        """Test GROUP BY with JOIN."""
        self._setup_employees()

        result = self.execute(
            "SELECT departments.name, COUNT(employees.id), SUM(employees.salary) "
            "FROM departments JOIN employees ON departments.id = employees.dept_id "
            "GROUP BY departments.name"
        )
        self.assertEqual(len(result.rows), 3)

    def test_self_join(self):
        """Test self-join to find managers and their direct reports."""
        self._setup_employees()

        result = self.execute(
            "SELECT m.name, c.name "
            "FROM employees m JOIN employees c ON m.id = c.manager_id"
        )
        # Alice manages Bob and Eve
        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.rows[0][0], "Alice")
        self.assertIn(result.rows[0][1], ["Bob", "Eve"])

    def test_multiple_aggregates_in_group_by(self):
        """Test multiple aggregate functions in GROUP BY."""
        self._setup_employees()

        result = self.execute(
            "SELECT dept_id, COUNT(*), SUM(salary), AVG(salary), MIN(salary), MAX(salary) "
            "FROM employees GROUP BY dept_id"
        )
        self.assertEqual(len(result.rows), 3)

    def test_having_with_aggregates(self):
        """Test HAVING with aggregate functions."""
        self._setup_employees()

        # Departments with more than 1 employee
        result = self.execute(
            "SELECT departments.name, COUNT(employees.id) as cnt "
            "FROM departments JOIN employees ON departments.id = employees.dept_id "
            "GROUP BY departments.name HAVING COUNT(employees.id) > 1"
        )
        self.assertEqual(len(result.rows), 1)  # Only Engineering has > 1 employee

    def test_subquery_in_select(self):
        """Test subquery in SELECT clause."""
        self._setup_employees()

        # Find employees whose salary is above the average
        result = self.execute(
            "SELECT * FROM employees WHERE salary > (SELECT AVG(salary) FROM employees)"
        )
        avg_salary = 83000  # (100000+80000+70000+90000+75000)/5
        for row in result.rows:
            self.assertGreater(row[3], avg_salary)

    def test_limit_and_offset_pagination(self):
        """Test LIMIT and OFFSET for pagination."""
        self._setup_employees()

        # Page 1: first 2
        result = self.execute("SELECT * FROM employees ORDER BY id LIMIT 2 OFFSET 0")
        self.assertEqual(len(result.rows), 2)

        # Page 2: next 2
        result = self.execute("SELECT * FROM employees ORDER BY id LIMIT 2 OFFSET 2")
        self.assertEqual(len(result.rows), 2)

        # Page 3: last 1
        result = self.execute("SELECT * FROM employees ORDER BY id LIMIT 2 OFFSET 4")
        self.assertEqual(len(result.rows), 1)

    def test_distinct_with_aggregates(self):
        """Test DISTINCT with aggregate functions."""
        self._setup_employees()

        result = self.execute("SELECT DISTINCT dept_id FROM employees")
        self.assertEqual(len(result.rows), 3)


class TestIntegrationEdgeCases(unittest.TestCase):
    """Test edge cases and potential bugs."""

    def setUp(self):
        self.schema_manager = SchemaManager()
        self.tables = {}
        self.indexes = {}
        self.executor = Executor(self.schema_manager, self.tables, self.indexes)

    def execute(self, sql: str) -> QueryResult:
        return self.executor.execute(sql)

    def test_many_rows(self):
        """Test with large number of rows."""
        self.execute("CREATE TABLE numbers (id INT PRIMARY KEY, val INT)")

        for i in range(100):
            self.execute(f"INSERT INTO numbers VALUES ({i}, {i * 2})")

        result = self.execute("SELECT COUNT(*) FROM numbers")
        self.assertEqual(result.rows[0][0], 100)

        result = self.execute("SELECT SUM(val) FROM numbers")
        expected = sum(i * 2 for i in range(100))
        self.assertEqual(result.rows[0][0], expected)

    def test_many_columns(self):
        """Test table with many columns."""
        cols = ", ".join([f"col{i} INT" for i in range(50)])
        self.execute(f"CREATE TABLE wide ({cols})")

        result = self.execute("SELECT * FROM wide")
        self.assertEqual(len(result.columns), 50)

    def test_unicode_table_and_column_names(self):
        """Test unicode in table and column names."""
        self.execute("CREATE TABLE \u7528\u6237 (id INT, \u59d3\u540d TEXT)")
        self.execute("INSERT INTO \u7528\u6237 VALUES (1, '\u5f20\u4e09')")

        result = self.execute("SELECT * FROM \u7528\u6237")
        self.assertEqual(len(result.rows), 1)

    def test_case_sensitive_identifiers(self):
        """Test case sensitivity of identifiers."""
        self.execute("CREATE TABLE MyTable (id INT)")
        self.execute("INSERT INTO MyTable VALUES (1)")

        # Should work with exact case
        result = self.execute("SELECT * FROM MyTable")
        self.assertEqual(len(result.rows), 1)

        # Different case should fail (case-sensitive)
        with self.assertRaises(TableNotFoundError):
            self.execute("SELECT * FROM mytable")

    def test_insert_then_delete_all_then_insert_again(self):
        """Test insert -> delete all -> insert again."""
        self.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT)")

        self.execute("INSERT INTO users (name) VALUES ('Alice')")
        self.execute("DELETE FROM users")

        # After delete all, auto-increment should still work
        self.execute("INSERT INTO users (name) VALUES ('Bob')")

        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 1)


if __name__ == "__main__":
    unittest.main()
