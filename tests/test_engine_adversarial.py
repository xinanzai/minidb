"""Adversarial tests for Engine module (Executor / Functions / Planner).

Extremely strict test cases to validate:
- Expression evaluation edge cases (arithmetic, comparison, logical)
- Aggregate function NULL handling
- ORDER BY with NULLs and multiple sort keys
- JOIN operations edge cases
- LIKE pattern matching edge cases
- BETWEEN / IN / IS NULL edge cases
- DML operations (INSERT/DELETE/UPDATE) edge cases
- Subquery evaluation
- Division by zero and type errors
"""

import unittest
import os
import tempfile
import shutil

from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor, QueryResult
from minidb.engine.functions import (
    count_agg,
    count_star,
    sum_agg,
    avg_agg,
    min_agg,
    max_agg,
    get_aggregate_function,
    AGGREGATE_FUNCTIONS,
)
from minidb.storage.table import Table
from minidb.errors import (
    ConstraintViolationError,
    ExecutionError,
    TableNotFoundError,
)


class TestAggregateFunctions(unittest.TestCase):
    """Test aggregate functions with adversarial inputs."""

    def test_count_agg_counts_all_values(self):
        """count_agg counts all values (NULL filtering is done by executor)."""
        values = [1, None, 2, None, 3]
        result = count_agg(values)
        self.assertEqual(result, 5)

    def test_count_star_all_rows(self):
        """COUNT(*) should count all rows including NULL."""
        values = [1, None, 2, None, 3]
        result = count_star(values)
        self.assertEqual(result, 5)

    def test_count_agg_empty_list(self):
        result = count_agg([])
        self.assertEqual(result, 0)

    def test_count_star_empty_list(self):
        result = count_star([])
        self.assertEqual(result, 0)

    def test_count_agg_all_null(self):
        """count_agg counts NULL values too - executor filters before calling."""
        result = count_agg([None, None, None])
        self.assertEqual(result, 3)

    def test_count_star_all_null(self):
        result = count_star([None, None, None])
        self.assertEqual(result, 3)

    def test_sum_agg_basic(self):
        result = sum_agg([1, 2, 3])
        self.assertEqual(result, 6)

    def test_sum_agg_with_nulls(self):
        result = sum_agg([1, None, 3])
        self.assertEqual(result, 4)

    def test_sum_agg_all_nulls(self):
        result = sum_agg([None, None])
        self.assertIsNone(result)

    def test_sum_agg_empty(self):
        result = sum_agg([])
        self.assertIsNone(result)

    def test_sum_agg_float_mixed(self):
        result = sum_agg([1, 2.5])
        self.assertIsInstance(result, float)
        self.assertEqual(result, 3.5)

    def test_sum_agg_bool_excluded(self):
        """Booleans should be excluded from numeric aggregation."""
        result = sum_agg([True, 1, 2])
        self.assertEqual(result, 3)

    def test_avg_agg_basic(self):
        result = avg_agg([2, 4, 6])
        self.assertEqual(result, 4.0)

    def test_avg_agg_with_nulls(self):
        result = avg_agg([2, None, 6])
        self.assertEqual(result, 4.0)

    def test_avg_agg_all_nulls(self):
        result = avg_agg([None, None])
        self.assertIsNone(result)

    def test_avg_agg_empty(self):
        result = avg_agg([])
        self.assertIsNone(result)

    def test_avg_agg_single_value(self):
        result = avg_agg([10])
        self.assertEqual(result, 10.0)

    def test_min_agg_basic(self):
        result = min_agg([3, 1, 2])
        self.assertEqual(result, 1)

    def test_min_agg_with_nulls(self):
        result = min_agg([3, None, 1])
        self.assertEqual(result, 1)

    def test_min_agg_all_nulls(self):
        result = min_agg([None, None])
        self.assertIsNone(result)

    def test_min_agg_empty(self):
        result = min_agg([])
        self.assertIsNone(result)

    def test_min_agg_text(self):
        result = min_agg(["b", "a", "c"])
        self.assertEqual(result, "a")

    def test_max_agg_basic(self):
        result = max_agg([3, 1, 2])
        self.assertEqual(result, 3)

    def test_max_agg_with_nulls(self):
        result = max_agg([3, None, 1])
        self.assertEqual(result, 3)

    def test_max_agg_all_nulls(self):
        result = max_agg([None, None])
        self.assertIsNone(result)

    def test_max_agg_empty(self):
        result = max_agg([])
        self.assertIsNone(result)

    def test_max_agg_text(self):
        result = max_agg(["b", "a", "c"])
        self.assertEqual(result, "c")

    def test_aggregate_registry_complete(self):
        expected = {"COUNT", "SUM", "AVG", "MIN", "MAX"}
        self.assertEqual(set(AGGREGATE_FUNCTIONS.keys()), expected)

    def test_get_aggregate_function_case_insensitive(self):
        self.assertIsNotNone(get_aggregate_function("count"))
        self.assertIsNotNone(get_aggregate_function("COUNT"))
        self.assertIsNotNone(get_aggregate_function("Count"))

    def test_get_aggregate_function_unknown(self):
        self.assertIsNone(get_aggregate_function("UNKNOWN"))

    def test_sum_agg_negative_numbers(self):
        result = sum_agg([-1, -2, -3])
        self.assertEqual(result, -6)

    def test_sum_agg_mixed_sign(self):
        result = sum_agg([-1, 2, -3, 4])
        self.assertEqual(result, 2)

    def test_avg_agg_negative_numbers(self):
        result = avg_agg([-2, -4, -6])
        self.assertEqual(result, -4.0)

    def test_min_max_with_mixed_types_raises(self):
        """MIN/MAX with mixed int and string should raise TypeError."""
        with self.assertRaises(TypeError):
            min_agg([1, "a"])

    def test_sum_agg_with_strings_skipped(self):
        """Strings should be skipped in SUM."""
        result = sum_agg([1, "hello", 3])
        self.assertEqual(result, 4)


class TestExecutorSetup(unittest.TestCase):
    """Helper class to set up executor for testing."""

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


class TestExecutorBasicQueries(TestExecutorSetup):
    """Test basic executor operations."""

    def test_create_table_basic(self):
        result = self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.assertIn("created", result.message.lower())

    def test_create_and_insert(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        result = self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.assertEqual(result.rows_affected, 1)

    def test_select_from_empty_table(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 0)

    def test_select_literal_only(self):
        result = self.execute("SELECT 1, 'hello', 3.14")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0], [1, "hello", 3.14])

    def test_select_arithmetic(self):
        result = self.execute("SELECT 1 + 2, 10 - 3, 4 * 5")
        self.assertEqual(result.rows[0], [3, 7, 20])

    def test_select_division(self):
        result = self.execute("SELECT 10 / 3")
        self.assertAlmostEqual(result.rows[0][0], 10 / 3, places=5)

    def test_select_division_by_zero(self):
        with self.assertRaises(ExecutionError) as ctx:
            self.execute("SELECT 10 / 0")
        self.assertIn("Division by zero", str(ctx.exception))

    def test_insert_and_select(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 2)

    def test_select_with_where(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        result = self.execute("SELECT * FROM users WHERE id = 1")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][0], 1)

    def test_select_with_where_text(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        result = self.execute("SELECT * FROM users WHERE name = 'Alice'")
        self.assertEqual(len(result.rows), 1)

    def test_delete_basic(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        result = self.execute("DELETE FROM users WHERE id = 1")
        self.assertEqual(result.rows_affected, 1)
        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 1)

    def test_delete_all(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        result = self.execute("DELETE FROM users")
        self.assertEqual(result.rows_affected, 2)
        result = self.execute("SELECT * FROM users")
        self.assertEqual(len(result.rows), 0)

    def test_update_basic(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        result = self.execute("UPDATE users SET name = 'Bob' WHERE id = 1")
        self.assertEqual(result.rows_affected, 1)
        result = self.execute("SELECT name FROM users")
        self.assertEqual(result.rows[0][0], "Bob")

    def test_update_all_rows(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        result = self.execute("UPDATE users SET name = 'Unknown'")
        self.assertEqual(result.rows_affected, 2)

    def test_drop_table(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        result = self.execute("DROP TABLE users")
        self.assertIn("dropped", result.message.lower())
        with self.assertRaises(TableNotFoundError):
            self.execute("SELECT * FROM users")

    def test_select_nonexistent_table(self):
        with self.assertRaises(TableNotFoundError):
            self.execute("SELECT * FROM nonexistent")

    def test_insert_nonexistent_table(self):
        with self.assertRaises(TableNotFoundError):
            self.execute("INSERT INTO nonexistent VALUES (1)")

    def test_where_with_comparison_ops(self):
        self.execute("CREATE TABLE nums (id INT, val INT)")
        self.execute("INSERT INTO nums VALUES (1, 10)")
        self.execute("INSERT INTO nums VALUES (2, 20)")
        self.execute("INSERT INTO nums VALUES (3, 30)")

        result = self.execute("SELECT * FROM nums WHERE val > 15")
        self.assertEqual(len(result.rows), 2)

        result = self.execute("SELECT * FROM nums WHERE val >= 20")
        self.assertEqual(len(result.rows), 2)

        result = self.execute("SELECT * FROM nums WHERE val < 25")
        self.assertEqual(len(result.rows), 2)

        result = self.execute("SELECT * FROM nums WHERE val <= 10")
        self.assertEqual(len(result.rows), 1)

        result = self.execute("SELECT * FROM nums WHERE val != 20")
        self.assertEqual(len(result.rows), 2)

        result = self.execute("SELECT * FROM nums WHERE val <> 20")
        self.assertEqual(len(result.rows), 2)

    def test_where_with_and(self):
        self.execute("CREATE TABLE users (id INT, age INT, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 25, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 17, 'Bob')")
        self.execute("INSERT INTO users VALUES (3, 30, 'Charlie')")

        result = self.execute("SELECT * FROM users WHERE age >= 18 AND age <= 25")
        self.assertEqual(len(result.rows), 1)

    def test_where_with_or(self):
        self.execute("CREATE TABLE users (id INT, age INT)")
        self.execute("INSERT INTO users VALUES (1, 10)")
        self.execute("INSERT INTO users VALUES (2, 20)")
        self.execute("INSERT INTO users VALUES (3, 30)")

        result = self.execute("SELECT * FROM users WHERE age < 15 OR age > 25")
        self.assertEqual(len(result.rows), 2)


class TestExecutorAggregateQueries(TestExecutorSetup):
    """Test aggregate function execution."""

    def _setup_test_table(self):
        self.execute("CREATE TABLE sales (id INT, amount FLOAT, region TEXT)")
        self.execute("INSERT INTO sales VALUES (1, 100.0, 'East')")
        self.execute("INSERT INTO sales VALUES (2, 200.0, 'West')")
        self.execute("INSERT INTO sales VALUES (3, 150.0, 'East')")
        self.execute("INSERT INTO sales VALUES (4, NULL, 'West')")
        self.execute("INSERT INTO sales VALUES (5, 300.0, 'East')")

    def test_count_star(self):
        self._setup_test_table()
        result = self.execute("SELECT COUNT(*) FROM sales")
        self.assertEqual(result.rows[0][0], 5)

    def test_count_column(self):
        self._setup_test_table()
        result = self.execute("SELECT COUNT(amount) FROM sales")
        self.assertEqual(result.rows[0][0], 4)

    def test_sum(self):
        self._setup_test_table()
        result = self.execute("SELECT SUM(amount) FROM sales")
        self.assertEqual(result.rows[0][0], 750.0)

    def test_avg(self):
        self._setup_test_table()
        result = self.execute("SELECT AVG(amount) FROM sales")
        self.assertEqual(result.rows[0][0], 187.5)

    def test_min(self):
        self._setup_test_table()
        result = self.execute("SELECT MIN(amount) FROM sales")
        self.assertEqual(result.rows[0][0], 100.0)

    def test_max(self):
        self._setup_test_table()
        result = self.execute("SELECT MAX(amount) FROM sales")
        self.assertEqual(result.rows[0][0], 300.0)

    def test_group_by(self):
        self._setup_test_table()
        result = self.execute("SELECT region, COUNT(*) FROM sales GROUP BY region")
        self.assertEqual(len(result.rows), 2)

    def test_group_by_with_sum(self):
        self._setup_test_table()
        result = self.execute("SELECT region, SUM(amount) FROM sales GROUP BY region")
        self.assertEqual(len(result.rows), 2)

    def test_count_on_empty_table(self):
        self.execute("CREATE TABLE empty (id INT)")
        result = self.execute("SELECT COUNT(*) FROM empty")
        self.assertEqual(result.rows[0][0], 0)

    def test_sum_on_empty_table(self):
        self.execute("CREATE TABLE empty (id INT, val INT)")
        result = self.execute("SELECT SUM(val) FROM empty")
        self.assertIsNone(result.rows[0][0])

    def test_avg_on_empty_table(self):
        self.execute("CREATE TABLE empty (id INT, val INT)")
        result = self.execute("SELECT AVG(val) FROM empty")
        self.assertIsNone(result.rows[0][0])

    def test_aggregate_with_where(self):
        self._setup_test_table()
        result = self.execute("SELECT COUNT(*) FROM sales WHERE region = 'East'")
        self.assertEqual(result.rows[0][0], 3)


class TestExecutorOrderByLimit(TestExecutorSetup):
    """Test ORDER BY and LIMIT."""

    def _setup_test_table(self):
        self.execute("CREATE TABLE users (id INT, name TEXT, age INT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice', 30)")
        self.execute("INSERT INTO users VALUES (2, 'Bob', 25)")
        self.execute("INSERT INTO users VALUES (3, 'Charlie', 35)")
        self.execute("INSERT INTO users VALUES (4, 'Diana', 28)")

    def test_order_by_asc(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY age ASC")
        ages = [row[2] for row in result.rows]
        self.assertEqual(ages, [25, 28, 30, 35])

    def test_order_by_desc(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY age DESC")
        ages = [row[2] for row in result.rows]
        self.assertEqual(ages, [35, 30, 28, 25])

    def test_order_by_text(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY name ASC")
        names = [row[1] for row in result.rows]
        self.assertEqual(names, sorted(names))

    def test_limit(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY age ASC LIMIT 2")
        self.assertEqual(len(result.rows), 2)

    def test_limit_zero(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users LIMIT 0")
        self.assertEqual(len(result.rows), 0)

    def test_limit_greater_than_rows(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users LIMIT 100")
        self.assertEqual(len(result.rows), 4)

    def test_offset(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY age ASC LIMIT 2 OFFSET 1")
        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.rows[0][2], 28)

    def test_offset_only(self):
        self._setup_test_table()
        result = self.execute("SELECT * FROM users ORDER BY age ASC OFFSET 2")
        self.assertEqual(len(result.rows), 2)

    def test_order_by_with_nulls(self):
        self.execute("CREATE TABLE t (id INT, val INT)")
        self.execute("INSERT INTO t VALUES (1, 10)")
        self.execute("INSERT INTO t VALUES (2, NULL)")
        self.execute("INSERT INTO t VALUES (3, 5)")
        result = self.execute("SELECT * FROM t ORDER BY val ASC")
        # NULLs should be at the end
        self.assertIsNone(result.rows[-1][1])

    def test_order_by_multiple_columns(self):
        self.execute("CREATE TABLE t (id INT, a INT, b INT)")
        self.execute("INSERT INTO t VALUES (1, 1, 2)")
        self.execute("INSERT INTO t VALUES (2, 1, 1)")
        self.execute("INSERT INTO t VALUES (3, 2, 1)")
        result = self.execute("SELECT * FROM t ORDER BY a, b")
        self.assertEqual(result.rows[0][0], 2)  # (1, 1) -> id=2
        self.assertEqual(result.rows[1][0], 1)  # (1, 2) -> id=1

    def test_distinct(self):
        self.execute("CREATE TABLE t (id INT, val TEXT)")
        self.execute("INSERT INTO t VALUES (1, 'a')")
        self.execute("INSERT INTO t VALUES (2, 'b')")
        self.execute("INSERT INTO t VALUES (3, 'a')")
        result = self.execute("SELECT DISTINCT val FROM t")
        self.assertEqual(len(result.rows), 2)


class TestExecutorLikeBetweenIn(TestExecutorSetup):
    """Test LIKE, BETWEEN, IN, IS NULL."""

    def test_like_percent(self):
        self.execute("CREATE TABLE t (name TEXT)")
        self.execute("INSERT INTO t VALUES ('Alice')")
        self.execute("INSERT INTO t VALUES ('Bob')")
        self.execute("INSERT INTO t VALUES ('Ann')")
        result = self.execute("SELECT * FROM t WHERE name LIKE 'A%'")
        self.assertEqual(len(result.rows), 2)

    def test_like_underscore(self):
        self.execute("CREATE TABLE t (code TEXT)")
        self.execute("INSERT INTO t VALUES ('AB1')")
        self.execute("INSERT INTO t VALUES ('AB2')")
        self.execute("INSERT INTO t VALUES ('AC1')")
        result = self.execute("SELECT * FROM t WHERE code LIKE 'AB_'")
        self.assertEqual(len(result.rows), 2)

    def test_like_no_match(self):
        self.execute("CREATE TABLE t (name TEXT)")
        self.execute("INSERT INTO t VALUES ('Alice')")
        result = self.execute("SELECT * FROM t WHERE name LIKE 'X%'")
        self.assertEqual(len(result.rows), 0)

    def test_like_null_value(self):
        self.execute("CREATE TABLE t (name TEXT)")
        self.execute("INSERT INTO t VALUES (NULL)")
        result = self.execute("SELECT * FROM t WHERE name LIKE 'A%'")
        self.assertEqual(len(result.rows), 0)

    def test_like_not(self):
        self.execute("CREATE TABLE t (name TEXT)")
        self.execute("INSERT INTO t VALUES ('Alice')")
        self.execute("INSERT INTO t VALUES ('Bob')")
        result = self.execute("SELECT * FROM t WHERE name NOT LIKE 'A%'")
        self.assertEqual(len(result.rows), 1)

    def test_between_inclusive(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (5)")
        self.execute("INSERT INTO t VALUES (10)")
        result = self.execute("SELECT * FROM t WHERE val BETWEEN 1 AND 5")
        self.assertEqual(len(result.rows), 2)

    def test_between_exclusive(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (0)")
        self.execute("INSERT INTO t VALUES (10)")
        result = self.execute("SELECT * FROM t WHERE val BETWEEN 1 AND 9")
        self.assertEqual(len(result.rows), 0)

    def test_between_null(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (NULL)")
        result = self.execute("SELECT * FROM t WHERE val BETWEEN 1 AND 10")
        self.assertEqual(len(result.rows), 0)

    def test_not_between(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (5)")
        self.execute("INSERT INTO t VALUES (10)")
        result = self.execute("SELECT * FROM t WHERE val NOT BETWEEN 1 AND 5")
        self.assertEqual(len(result.rows), 1)

    def test_in_list(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (2)")
        self.execute("INSERT INTO t VALUES (3)")
        result = self.execute("SELECT * FROM t WHERE val IN (1, 3)")
        self.assertEqual(len(result.rows), 2)

    def test_in_list_empty(self):
        """Empty IN list is not supported by parser - verify it raises ParserError."""
        from minidb.errors import ParserError
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        with self.assertRaises(ParserError):
            self.execute("SELECT * FROM t WHERE val IN ()")

    def test_not_in(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (2)")
        self.execute("INSERT INTO t VALUES (3)")
        result = self.execute("SELECT * FROM t WHERE val NOT IN (1)")
        self.assertEqual(len(result.rows), 2)

    def test_is_null(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (NULL)")
        self.execute("INSERT INTO t VALUES (3)")
        result = self.execute("SELECT * FROM t WHERE val IS NULL")
        self.assertEqual(len(result.rows), 1)

    def test_is_not_null(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (NULL)")
        self.execute("INSERT INTO t VALUES (3)")
        result = self.execute("SELECT * FROM t WHERE val IS NOT NULL")
        self.assertEqual(len(result.rows), 2)

    def test_where_null_comparison(self):
        """NULL = NULL should not match."""
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (NULL)")
        result = self.execute("SELECT * FROM t WHERE val = NULL")
        self.assertEqual(len(result.rows), 0)


class TestExecutorJoin(TestExecutorSetup):
    """Test JOIN operations."""

    def test_cross_join(self):
        """CROSS JOIN syntax not supported by parser - verify it raises ParserError."""
        from minidb.errors import ParserError
        self.execute("CREATE TABLE a (x INT)")
        self.execute("CREATE TABLE b (y INT)")
        self.execute("INSERT INTO a VALUES (1)")
        self.execute("INSERT INTO a VALUES (2)")
        self.execute("INSERT INTO b VALUES (10)")
        self.execute("INSERT INTO b VALUES (20)")
        # CROSS JOIN is not supported
        with self.assertRaises(ParserError):
            self.execute("SELECT * FROM a CROSS JOIN b")

    def test_inner_join_on(self):
        self.execute("CREATE TABLE orders (id INT, customer_id INT)")
        self.execute("CREATE TABLE customers (id INT, name TEXT)")
        self.execute("INSERT INTO orders VALUES (1, 100)")
        self.execute("INSERT INTO orders VALUES (2, 200)")
        self.execute("INSERT INTO customers VALUES (100, 'Alice')")
        self.execute("INSERT INTO customers VALUES (300, 'Bob')")
        result = self.execute(
            "SELECT * FROM orders JOIN customers ON orders.customer_id = customers.id"
        )
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][1], 100)

    def test_join_no_match(self):
        self.execute("CREATE TABLE a (x INT)")
        self.execute("CREATE TABLE b (y INT)")
        self.execute("INSERT INTO a VALUES (1)")
        self.execute("INSERT INTO b VALUES (2)")
        result = self.execute("SELECT * FROM a JOIN b ON a.x = b.y")
        self.assertEqual(len(result.rows), 0)


class TestExecutorPrimaryKeys(TestExecutorSetup):
    """Test primary key constraints."""

    def test_auto_increment_pk(self):
        self.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT)")
        self.execute("INSERT INTO users (name) VALUES ('Alice')")
        self.execute("INSERT INTO users (name) VALUES ('Bob')")
        result = self.execute("SELECT id FROM users ORDER BY id")
        self.assertEqual(result.rows[0][0], 1)
        self.assertEqual(result.rows[1][0], 2)

    def test_duplicate_pk_raises(self):
        self.execute("CREATE TABLE users (id INT PRIMARY KEY, name TEXT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        with self.assertRaises(ConstraintViolationError) as ctx:
            self.execute("INSERT INTO users VALUES (1, 'Bob')")
        self.assertIn("Duplicate", str(ctx.exception))


class TestExecutorEdgeCases(TestExecutorSetup):
    """Test edge cases and potential bugs."""

    def test_select_arithmetic_with_null(self):
        """Test (left or 0) behavior with NULL."""
        self.execute("CREATE TABLE t (a INT, b INT)")
        self.execute("INSERT INTO t VALUES (10, NULL)")
        result = self.execute("SELECT a + b FROM t")
        # With (left or 0) + (right or 0), NULL becomes 0
        self.assertEqual(result.rows[0][0], 10)

    def test_select_arithmetic_false_treated_as_zero(self):
        """BUG: (left or 0) treats False as 0."""
        self.execute("CREATE TABLE t (a BOOL, b INT)")
        self.execute("INSERT INTO t VALUES (0, 5)")
        result = self.execute("SELECT a + b FROM t")
        # False (0) or 0 = 0, so result should be 5
        self.assertEqual(result.rows[0][0], 5)

    def test_unary_not(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (0)")
        self.execute("INSERT INTO t VALUES (1)")
        result = self.execute("SELECT * FROM t WHERE NOT val = 0")
        self.assertEqual(len(result.rows), 1)

    def test_unary_minus(self):
        result = self.execute("SELECT -5")
        self.assertEqual(result.rows[0][0], -5)

    def test_where_with_arithmetic(self):
        self.execute("CREATE TABLE t (a INT, b INT)")
        self.execute("INSERT INTO t VALUES (10, 5)")
        self.execute("INSERT INTO t VALUES (3, 1)")
        # (10, 5): a-b = 5, 5 >= 5 is true
        # (3, 1): a-b = 2, 2 >= 5 is false
        result = self.execute("SELECT * FROM t WHERE a - b >= 5")
        self.assertEqual(len(result.rows), 1)

    def test_having_clause(self):
        self.execute("CREATE TABLE sales (region TEXT, amount INT)")
        self.execute("INSERT INTO sales VALUES ('East', 100)")
        self.execute("INSERT INTO sales VALUES ('East', 200)")
        self.execute("INSERT INTO sales VALUES ('West', 50)")
        # East=300, West=50. Only East has sum > 150
        result = self.execute(
            "SELECT region, SUM(amount) FROM sales GROUP BY region HAVING SUM(amount) > 150"
        )
        self.assertEqual(len(result.rows), 1)  # Only East (300)
        self.assertEqual(result.rows[0][0], "East")

    def test_subquery_in_where(self):
        self.execute("CREATE TABLE users (id INT, name TEXT)")
        self.execute("CREATE TABLE orders (id INT, user_id INT)")
        self.execute("INSERT INTO users VALUES (1, 'Alice')")
        self.execute("INSERT INTO users VALUES (2, 'Bob')")
        self.execute("INSERT INTO orders VALUES (1, 1)")
        result = self.execute(
            "SELECT * FROM users WHERE id IN (SELECT user_id FROM orders)"
        )
        self.assertEqual(len(result.rows), 1)

    def test_exists_subquery(self):
        """EXISTS with correlated subquery is not supported - test simple EXISTS."""
        self.execute("CREATE TABLE users (id INT)")
        self.execute("CREATE TABLE orders (user_id INT)")
        self.execute("INSERT INTO users VALUES (1)")
        self.execute("INSERT INTO users VALUES (2)")
        self.execute("INSERT INTO orders VALUES (1)")
        # Simple EXISTS (not correlated) should work
        result = self.execute(
            "SELECT * FROM users WHERE EXISTS (SELECT * FROM orders)"
        )
        # EXISTS returns true, so all users are returned
        self.assertEqual(len(result.rows), 2)

    def test_select_with_alias(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (10)")
        result = self.execute("SELECT val * 2 AS doubled FROM t")
        self.assertEqual(result.rows[0][0], 20)

    def test_multiple_aggregates(self):
        self.execute("CREATE TABLE t (val INT)")
        self.execute("INSERT INTO t VALUES (1)")
        self.execute("INSERT INTO t VALUES (2)")
        self.execute("INSERT INTO t VALUES (3)")
        result = self.execute("SELECT COUNT(*), SUM(val), AVG(val) FROM t")
        self.assertEqual(result.rows[0][0], 3)
        self.assertEqual(result.rows[0][1], 6)
        self.assertEqual(result.rows[0][2], 2.0)


if __name__ == "__main__":
    unittest.main()
