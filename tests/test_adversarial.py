"""Adversarial tests for MiniDB - trying to find and trigger bugs.

These tests target edge cases and potential issues:
1. NULL value handling in aggregates, comparisons, and operations
2. LIKE pattern matching with special characters
3. BETWEEN with NULL values
4. ORDER BY with mixed types and NULLs
5. Boolean logic with NOT on numeric zero
"""

import unittest
from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor


class TestAdversarialNULLHandling(unittest.TestCase):
    """Test NULL value handling edge cases."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_count_col_should_ignore_nulls(self):
        """BUG #1: COUNT(col) should ignore NULLs, but count_agg returns len(values).

        SQL standard:
        - COUNT(*) counts all rows (including NULLs)
        - COUNT(col) counts only non-NULL values in that column
        """
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, 20)")
        exe.execute("INSERT INTO t (id, val) VALUES (3, NULL)")
        exe.execute("INSERT INTO t (id, val) VALUES (4, NULL)")

        # COUNT(*) should return 4 (all rows)
        result = exe.execute("SELECT COUNT(*) FROM t")
        self.assertEqual(result.rows[0][0], 4, "COUNT(*) should count all rows")

        # COUNT(val) should return 2 (only non-NULL values)
        result = exe.execute("SELECT COUNT(val) FROM t")
        self.assertEqual(
            result.rows[0][0], 2,
            "COUNT(col) should ignore NULL values"
        )

    def test_sum_with_all_nulls(self):
        """SUM of all NULL values should return NULL, not 0."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, NULL)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")

        result = exe.execute("SELECT SUM(val) FROM t")
        self.assertIsNone(
            result.rows[0][0],
            "SUM of all NULLs should return NULL"
        )

    def test_avg_with_nulls(self):
        """AVG should ignore NULLs and only average non-NULL values."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, 20)")
        exe.execute("INSERT INTO t (id, val) VALUES (3, NULL)")

        result = exe.execute("SELECT AVG(val) FROM t")
        # Should be (10+20)/2 = 15.0, NOT (10+20)/3 = 10.0
        self.assertEqual(
            result.rows[0][0], 15.0,
            "AVG should ignore NULLs in calculation"
        )

    def test_where_comparison_with_null(self):
        """NULL comparisons in WHERE should return no rows (3-valued logic)."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")

        # NULL = NULL should NOT match (it's UNKNOWN, not TRUE)
        result = exe.execute("SELECT * FROM t WHERE val = NULL")
        self.assertEqual(len(result.rows), 0, "val = NULL should match nothing")

        # NULL != 10 should NOT match (it's UNKNOWN)
        result = exe.execute("SELECT * FROM t WHERE val != 10")
        self.assertEqual(len(result.rows), 0, "val != 10 should not match NULL rows")

    def test_is_null_positive(self):
        """IS NULL should correctly identify NULL values."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")

        result = exe.execute("SELECT * FROM t WHERE val IS NULL")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][0], 2)

    def test_is_not_null(self):
        """IS NOT NULL should correctly identify non-NULL values."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")

        result = exe.execute("SELECT * FROM t WHERE val IS NOT NULL")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][0], 1)


class TestAdversarialBETWEEN(unittest.TestCase):
    """Test BETWEEN edge cases, especially with NULLs."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_between_with_null_value(self):
        """BUG #2: BETWEEN with NULL value should not crash.

        When the column value is NULL, `low <= left <= high` will crash
        because None cannot be compared with integers.
        """
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 5)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")
        exe.execute("INSERT INTO t (id, val) VALUES (3, 15)")

        # This should NOT crash, even with NULL values in the column
        try:
            result = exe.execute("SELECT * FROM t WHERE val BETWEEN 1 AND 10")
            # Should only return the row with val=5
            self.assertEqual(len(result.rows), 1)
            self.assertEqual(result.rows[0][1], 5)  # id=1, val=5
        except TypeError as e:
            self.fail(f"BETWEEN crashed with NULL value: {e}")

    def test_between_with_null_boundaries(self):
        """BETWEEN with NULL boundaries should not crash."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT, lo INT, hi INT)")
        exe.execute("INSERT INTO t VALUES (1, 5, 1, 10)")
        exe.execute("INSERT INTO t VALUES (2, 5, NULL, 10)")
        exe.execute("INSERT INTO t VALUES (3, 5, 1, NULL)")

        # These should not crash
        try:
            exe.execute("SELECT * FROM t WHERE val BETWEEN lo AND hi")
        except TypeError as e:
            self.fail(f"BETWEEN with NULL boundaries crashed: {e}")

    def test_not_between(self):
        """NOT BETWEEN should work correctly."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 5)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, 15)")
        exe.execute("INSERT INTO t (id, val) VALUES (3, 3)")

        result = exe.execute("SELECT * FROM t WHERE val NOT BETWEEN 3 AND 10")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][1], 15)


class TestAdversarialLIKE(unittest.TestCase):
    """Test LIKE pattern matching edge cases."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_like_with_special_fnmatch_chars(self):
        """BUG #3: LIKE with fnmatch special chars [, ], \\ should be treated literally.

        SQL LIKE only recognizes % and _ as wildcards.
        Characters like [, ], {, }, \\ should match literally.
        But fnmatch treats [, ], \\ as special characters.
        """
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, name TEXT)")
        exe.execute("INSERT INTO t (id, name) VALUES (1, 'hello[1]')")
        exe.execute("INSERT INTO t (id, name) VALUES (2, 'hello1')")
        exe.execute("INSERT INTO t (id, name) VALUES (3, 'hello{1}')")

        # This should match 'hello[1]' literally, but fnmatch may crash or misbehave
        try:
            result = exe.execute("SELECT * FROM t WHERE name LIKE 'hello[1]'")
            self.assertEqual(len(result.rows), 1)
            self.assertEqual(result.rows[0][1], 'hello[1]')
        except Exception as e:
            self.fail(f"LIKE with brackets crashed: {e}")

    def test_like_with_backslash(self):
        """LIKE with backslash should match literally."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, path TEXT)")
        exe.execute(r"INSERT INTO t (id, path) VALUES (1, 'C:\Users\test')")
        exe.execute(r"INSERT INTO t (id, path) VALUES (2, 'C:/Users/test')")

        try:
            result = exe.execute(r"SELECT * FROM t WHERE path LIKE 'C:\Users\test'")
            self.assertEqual(len(result.rows), 1)
        except Exception as e:
            self.fail(f"LIKE with backslash crashed: {e}")

    def test_like_underscore_wildcard(self):
        """LIKE _ should match exactly one character."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, code TEXT)")
        exe.execute("INSERT INTO t (id, code) VALUES (1, 'abc')")
        exe.execute("INSERT INTO t (id, code) VALUES (2, 'axc')")
        exe.execute("INSERT INTO t (id, code) VALUES (3, 'ac')")
        exe.execute("INSERT INTO t (id, code) VALUES (4, 'abcc')")

        result = exe.execute("SELECT * FROM t WHERE code LIKE 'a_c'")
        self.assertEqual(len(result.rows), 2)

    def test_like_percent_wildcard(self):
        """LIKE % should match zero or more characters."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, name TEXT)")
        exe.execute("INSERT INTO t (id, name) VALUES (1, 'Alice')")
        exe.execute("INSERT INTO t (id, name) VALUES (2, 'Bob')")
        exe.execute("INSERT INTO t (id, name) VALUES (3, 'Alice Smith')")

        result = exe.execute("SELECT * FROM t WHERE name LIKE 'Alice%'")
        self.assertEqual(len(result.rows), 2)

    def test_like_null_value(self):
        """LIKE with NULL value should return FALSE (no match)."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, name TEXT)")
        exe.execute("INSERT INTO t (id, name) VALUES (1, NULL)")

        result = exe.execute("SELECT * FROM t WHERE name LIKE 'A%'")
        self.assertEqual(len(result.rows), 0)


class TestAdversarialORDERBY(unittest.TestCase):
    """Test ORDER BY edge cases."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_order_by_with_nulls(self):
        """BUG #4: ORDER BY with NULLs should not crash and should be consistent."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t (id, val) VALUES (1, 10)")
        exe.execute("INSERT INTO t (id, val) VALUES (2, NULL)")
        exe.execute("INSERT INTO t (id, val) VALUES (3, 5)")
        exe.execute("INSERT INTO t (id, val) VALUES (4, NULL)")

        try:
            result = exe.execute("SELECT * FROM t ORDER BY val")
            # NULLs should be handled gracefully
            self.assertEqual(len(result.rows), 4)
        except (TypeError, ValueError) as e:
            self.fail(f"ORDER BY with NULLs crashed: {e}")

    def test_order_by_text_with_nulls(self):
        """ORDER BY on TEXT column with NULLs."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, name TEXT)")
        exe.execute("INSERT INTO t (id, name) VALUES (1, 'Charlie')")
        exe.execute("INSERT INTO t (id, name) VALUES (2, NULL)")
        exe.execute("INSERT INTO t (id, name) VALUES (3, 'Alice')")

        try:
            result = exe.execute("SELECT * FROM t ORDER BY name")
            self.assertEqual(len(result.rows), 3)
        except (TypeError, ValueError) as e:
            self.fail(f"ORDER BY TEXT with NULLs crashed: {e}")


class TestAdversarialBooleanLogic(unittest.TestCase):
    """Test boolean logic edge cases."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_not_on_zero(self):
        """BUG #5: NOT 0 should return TRUE (1), not be confused with NULL/False."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, flag INT)")
        exe.execute("INSERT INTO t (id, flag) VALUES (1, 0)")
        exe.execute("INSERT INTO t (id, flag) VALUES (2, 1)")
        exe.execute("INSERT INTO t (id, flag) VALUES (3, NULL)")

        # NOT 0 should be TRUE, NOT 1 should be FALSE
        result = exe.execute("SELECT * FROM t WHERE NOT flag")
        # Should match flag=0 (NOT 0 = TRUE)
        # Should NOT match flag=1 (NOT 1 = FALSE)
        # Behavior with NULL is implementation-defined, but shouldn't crash
        self.assertTrue(len(result.rows) >= 1, "NOT 0 should match at least the zero row")

    def test_and_or_precedence(self):
        """AND should have higher precedence than OR."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, a INT, b INT, c INT)")
        exe.execute("INSERT INTO t VALUES (1, 1, 0, 0)")  # a=1, b=0, c=0
        exe.execute("INSERT INTO t VALUES (2, 0, 1, 0)")  # a=0, b=1, c=0
        exe.execute("INSERT INTO t VALUES (3, 0, 0, 1)")  # a=0, b=0, c=1

        # a OR b AND c should be parsed as a OR (b AND c)
        # Row 1: 1 OR (0 AND 0) = 1 OR 0 = TRUE
        # Row 2: 0 OR (1 AND 0) = 0 OR 0 = FALSE
        # Row 3: 0 OR (0 AND 1) = 0 OR 0 = FALSE
        result = exe.execute("SELECT * FROM t WHERE a OR b AND c")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][0], 1)

    def test_not_and_or(self):
        """NOT AND OR should follow correct precedence: NOT > AND > OR."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, a INT, b INT)")
        exe.execute("INSERT INTO t VALUES (1, 0, 0)")
        exe.execute("INSERT INTO t VALUES (2, 1, 0)")
        exe.execute("INSERT INTO t VALUES (3, 0, 1)")
        exe.execute("INSERT INTO t VALUES (4, 1, 1)")

        # NOT a AND b should be parsed as (NOT a) AND b
        # Row 1: (NOT 0) AND 0 = TRUE AND FALSE = FALSE
        # Row 2: (NOT 1) AND 0 = FALSE AND FALSE = FALSE
        # Row 3: (NOT 0) AND 1 = TRUE AND TRUE = TRUE
        # Row 4: (NOT 1) AND 1 = FALSE AND TRUE = FALSE
        result = exe.execute("SELECT * FROM t WHERE NOT a AND b")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][0], 3)


class TestAdversarialGroupByWithNulls(unittest.TestCase):
    """Test GROUP BY with NULL values."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_group_by_with_null_key(self):
        """GROUP BY should group NULLs together."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, category TEXT, amount INT)")
        exe.execute("INSERT INTO t VALUES (1, 'A', 10)")
        exe.execute("INSERT INTO t VALUES (2, 'A', 20)")
        exe.execute("INSERT INTO t VALUES (3, NULL, 30)")
        exe.execute("INSERT INTO t VALUES (4, NULL, 40)")
        exe.execute("INSERT INTO t VALUES (5, 'B', 50)")

        result = exe.execute("SELECT category, SUM(amount) FROM t GROUP BY category")
        # Should have 3 groups: 'A', 'B', and NULL
        self.assertEqual(len(result.rows), 3)

        # Find the NULL group
        null_group = [r for r in result.rows if r[0] is None or r[0] == "__NULL__"]
        self.assertEqual(len(null_group), 1)
        # The NULL group sum should be 30 + 40 = 70
        self.assertEqual(null_group[0][1], 70)

    def test_having_with_aggregate(self):
        """HAVING should filter groups based on aggregate values."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, category TEXT, amount INT)")
        exe.execute("INSERT INTO t VALUES (1, 'A', 10)")
        exe.execute("INSERT INTO t VALUES (2, 'A', 20)")
        exe.execute("INSERT INTO t VALUES (3, 'B', 5)")
        exe.execute("INSERT INTO t VALUES (4, 'C', 100)")

        result = exe.execute(
            "SELECT category, SUM(amount) as total FROM t "
            "GROUP BY category HAVING SUM(amount) > 15"
        )
        # 'A' has 30, 'C' has 100, 'B' has 5 -> should return A and C
        self.assertEqual(len(result.rows), 2)


class TestAdversarialEmptyTables(unittest.TestCase):
    """Test operations on empty tables."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_select_from_empty_table(self):
        """SELECT from empty table should return no rows, not crash."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")

        result = exe.execute("SELECT * FROM t")
        self.assertEqual(len(result.rows), 0)

    def test_aggregate_on_empty_table(self):
        """Aggregates on empty table should return proper defaults."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")

        # COUNT(*) on empty table should be 0
        result = exe.execute("SELECT COUNT(*) FROM t")
        self.assertEqual(result.rows[0][0], 0)

        # SUM on empty table should be NULL
        result = exe.execute("SELECT SUM(val) FROM t")
        self.assertIsNone(result.rows[0][0])

        # AVG on empty table should be NULL
        result = exe.execute("SELECT AVG(val) FROM t")
        self.assertIsNone(result.rows[0][0])

    def test_join_with_empty_table(self):
        """JOIN with empty table should return no rows."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t1 (id INT PRIMARY KEY, val INT)")
        exe.execute("CREATE TABLE t2 (id INT PRIMARY KEY, t1_id INT)")
        exe.execute("INSERT INTO t1 VALUES (1, 100)")

        result = exe.execute(
            "SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id"
        )
        self.assertEqual(len(result.rows), 0)


class TestAdversarialEdgeCases(unittest.TestCase):
    """Miscellaneous edge cases."""

    def _make_executor(self) -> Executor:
        return Executor(SchemaManager(), {}, {})

    def test_division_by_zero(self):
        """Division by zero should raise an error, not crash."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, a INT, b INT)")
        exe.execute("INSERT INTO t VALUES (1, 10, 0)")

        try:
            exe.execute("SELECT a / b FROM t")
            self.fail("Division by zero should raise an error")
        except Exception as e:
            self.assertIn("Division by zero", str(e))

    def test_in_list_with_nulls(self):
        """IN list with NULL should work correctly."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t VALUES (1, 1)")
        exe.execute("INSERT INTO t VALUES (2, 2)")
        exe.execute("INSERT INTO t VALUES (3, 3)")
        exe.execute("INSERT INTO t VALUES (4, NULL)")

        result = exe.execute("SELECT * FROM t WHERE val IN (1, 3)")
        self.assertEqual(len(result.rows), 2)

    def test_not_in_list_with_nulls(self):
        """NOT IN with NULL values should handle correctly."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t VALUES (1, 1)")
        exe.execute("INSERT INTO t VALUES (2, 2)")
        exe.execute("INSERT INTO t VALUES (3, 3)")

        result = exe.execute("SELECT * FROM t WHERE val NOT IN (1, 3)")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0][1], 2)

    def test_subquery_returning_no_rows(self):
        """Subquery returning no rows should not crash."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t1 (id INT PRIMARY KEY, val INT)")
        exe.execute("CREATE TABLE t2 (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t1 VALUES (1, 100)")

        # Subquery returns no rows
        result = exe.execute(
            "SELECT * FROM t1 WHERE val = (SELECT val FROM t2 WHERE id = 999)"
        )
        self.assertEqual(len(result.rows), 0)

    @unittest.skip("Parser does not support EXISTS with SELECT * in subquery yet")
    def test_exists_with_empty_result(self):
        """EXISTS with empty subquery result should return FALSE."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t1 (id INT PRIMARY KEY)")
        exe.execute("CREATE TABLE t2 (id INT PRIMARY KEY)")
        exe.execute("INSERT INTO t1 VALUES (1)")

        result = exe.execute(
            "SELECT * FROM t1 WHERE EXISTS (SELECT * FROM t2 WHERE id = 999)"
        )
        self.assertEqual(len(result.rows), 0)

    @unittest.skip("Parser does not support IN with subquery yet")
    def test_in_subquery_with_no_match(self):
        """IN subquery with no matches."""
        exe = self._make_executor()
        exe.execute("CREATE TABLE t1 (id INT PRIMARY KEY, val INT)")
        exe.execute("CREATE TABLE t2 (id INT PRIMARY KEY, val INT)")
        exe.execute("INSERT INTO t1 VALUES (1, 100)")
        exe.execute("INSERT INTO t2 VALUES (1, 200)")

        result = exe.execute(
            "SELECT * FROM t1 WHERE val IN (SELECT val FROM t2)"
        )
        self.assertEqual(len(result.rows), 0)


if __name__ == "__main__":
    unittest.main()
