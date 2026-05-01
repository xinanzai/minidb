"""Unit tests for the SQL Parser."""

import unittest
from minidb.parser.lexer import tokenize
from minidb.parser.parser import Parser
from minidb.parser.ast_nodes import (
    CreateTable,
    DropTable,
    CreateIndex,
    Insert,
    Delete,
    Update,
    Select,
    SelectItem,
    TableRef,
    Join,
    JoinType,
    JoinRestricter,
    Literal,
    Identifier,
    BinaryOp,
    FunctionCall,
    Star,
    SortOrder,
    Like,
    Between,
    InList,
    IsNull,
    UnaryOp,
    DataType,
    ColumnDef,
)


class TestParserCreateTable(unittest.TestCase):
    """Test CREATE TABLE parsing."""

    def test_simple_create_table(self) -> None:
        tokens = tokenize("CREATE TABLE users (id INT, name TEXT, age INT)")
        result = Parser(tokens)._parse()
        self.assertEqual(len(result), 1)
        node = result[0]
        self.assertIsInstance(node, CreateTable)
        self.assertEqual(node.table_name, "users")
        self.assertEqual(len(node.columns), 3)
        self.assertEqual(node.columns[0].name, "id")
        self.assertEqual(node.columns[0].data_type, DataType.INT)
        self.assertEqual(node.columns[1].name, "name")
        self.assertEqual(node.columns[1].data_type, DataType.TEXT)

    def test_create_table_with_primary_key(self) -> None:
        tokens = tokenize("CREATE TABLE users (id INT PRIMARY KEY, name TEXT)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, CreateTable)
        self.assertTrue(node.columns[0].is_primary_key)
        self.assertIn("id", node.primary_key)

    def test_create_table_with_inline_pk(self) -> None:
        tokens = tokenize("CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertTrue(node.columns[0].is_primary_key)

    def test_create_table_all_types(self) -> None:
        tokens = tokenize("CREATE TABLE t (a INT, b FLOAT, c TEXT, d BOOL)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertEqual(node.columns[0].data_type, DataType.INT)
        self.assertEqual(node.columns[1].data_type, DataType.FLOAT)
        self.assertEqual(node.columns[2].data_type, DataType.TEXT)
        self.assertEqual(node.columns[3].data_type, DataType.BOOL)


class TestParserDropTable(unittest.TestCase):
    """Test DROP TABLE parsing."""

    def test_drop_table(self) -> None:
        tokens = tokenize("DROP TABLE users")
        result = Parser(tokens)._parse()
        self.assertEqual(len(result), 1)
        node = result[0]
        self.assertIsInstance(node, DropTable)
        self.assertEqual(node.table_name, "users")


class TestParserCreateIndex(unittest.TestCase):
    """Test CREATE INDEX parsing."""

    def test_create_index(self) -> None:
        tokens = tokenize("CREATE INDEX idx_name ON users (email)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, CreateIndex)
        self.assertEqual(node.index_name, "idx_name")
        self.assertEqual(node.table_name, "users")
        self.assertEqual(node.column_name, "email")


class TestParserInsert(unittest.TestCase):
    """Test INSERT parsing."""

    def test_simple_insert(self) -> None:
        tokens = tokenize("INSERT INTO users (id, name) VALUES (1, 'Alice')")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Insert)
        self.assertEqual(node.table_name, "users")
        self.assertEqual(node.columns, ["id", "name"])
        self.assertEqual(len(node.rows), 1)
        self.assertEqual(len(node.rows[0]), 2)

    def test_multi_row_insert(self) -> None:
        sql = "INSERT INTO users (id, name) VALUES (1, 'Alice'), (2, 'Bob')"
        tokens = tokenize(sql)
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertEqual(len(node.rows), 2)


class TestParserDelete(unittest.TestCase):
    """Test DELETE parsing."""

    def test_delete_without_where(self) -> None:
        tokens = tokenize("DELETE FROM users")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Delete)
        self.assertEqual(node.table_name, "users")
        self.assertIsNone(node.where)

    def test_delete_with_where(self) -> None:
        tokens = tokenize("DELETE FROM users WHERE id = 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Delete)
        self.assertIsNotNone(node.where)


class TestParserUpdate(unittest.TestCase):
    """Test UPDATE parsing."""

    def test_simple_update(self) -> None:
        tokens = tokenize("UPDATE users SET name = 'Bob' WHERE id = 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Update)
        self.assertEqual(node.table_name, "users")
        self.assertEqual(len(node.assignments), 1)
        self.assertEqual(node.assignments[0][0], "name")

    def test_update_multiple_columns(self) -> None:
        tokens = tokenize("UPDATE users SET name = 'Bob', age = 30 WHERE id = 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertEqual(len(node.assignments), 2)


class TestParserSelect(unittest.TestCase):
    """Test SELECT parsing."""

    def test_simple_select_star(self) -> None:
        tokens = tokenize("SELECT * FROM users")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Select)
        self.assertEqual(len(node.select_items), 1)
        self.assertIsInstance(node.select_items[0].expr, Star)

    def test_select_columns(self) -> None:
        tokens = tokenize("SELECT id, name FROM users")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertEqual(len(node.select_items), 2)

    def test_select_with_where(self) -> None:
        tokens = tokenize("SELECT * FROM users WHERE age > 18")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)

    def test_select_with_order_by_limit(self) -> None:
        tokens = tokenize("SELECT * FROM users ORDER BY name DESC LIMIT 10")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.order_by)
        self.assertEqual(len(node.order_by), 1)
        self.assertEqual(node.order_by[0][1], SortOrder.DESC)
        self.assertEqual(node.limit, 10)

    def test_select_with_group_by(self) -> None:
        tokens = tokenize("SELECT col1, COUNT(*) FROM t GROUP BY col1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.group_by)
        self.assertEqual(len(node.group_by), 1)

    def test_select_with_having(self) -> None:
        tokens = tokenize("SELECT col1, COUNT(*) FROM t GROUP BY col1 HAVING COUNT(*) > 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.having)

    def test_select_with_aggregate_functions(self) -> None:
        tokens = tokenize("SELECT COUNT(*), SUM(age), AVG(age), MIN(age), MAX(age) FROM users")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertEqual(len(node.select_items), 5)
        self.assertIsInstance(node.select_items[0].expr, FunctionCall)


class TestParserJoin(unittest.TestCase):
    """Test JOIN parsing."""

    def test_inner_join(self) -> None:
        tokens = tokenize("SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Select)
        self.assertIsNotNone(node.from_table)
        self.assertIsNotNone(node.from_table.join)
        self.assertEqual(node.from_table.join.join_type, JoinType.INNER)
        self.assertEqual(node.from_table.join.restrictor, JoinRestricter.ON)


class TestParserExpressions(unittest.TestCase):
    """Test expression parsing."""

    def test_integer_literal(self) -> None:
        tokens = tokenize("SELECT 42 FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, Literal)
        self.assertEqual(node.select_items[0].expr.value, 42)

    def test_string_literal(self) -> None:
        tokens = tokenize("SELECT 'hello' FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, Literal)
        self.assertEqual(node.select_items[0].expr.value, "hello")

    def test_float_literal(self) -> None:
        tokens = tokenize("SELECT 3.14 FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, Literal)
        self.assertEqual(node.select_items[0].expr.value, 3.14)

    def test_comparison_equal(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x = 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "=")

    def test_comparison_not_equal(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x != 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "!=")

    def test_comparison_less_than(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x < 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "<")

    def test_comparison_greater_than(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x > 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, ">")

    def test_comparison_less_equal(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x <= 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "<=")

    def test_comparison_greater_equal(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x >= 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, ">=")

    def test_and_condition(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x > 1 AND y < 2")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "AND")

    def test_or_condition(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x > 1 OR y < 2")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "OR")

    def test_not_condition(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE NOT x > 1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, UnaryOp)
        self.assertEqual(node.where.op, "NOT")

    def test_like_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE name LIKE 'A%'")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, Like)

    def test_not_like_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE name NOT LIKE 'A%'")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, Like)
        self.assertTrue(node.where.negated)

    def test_between_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x BETWEEN 1 AND 10")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, Between)

    def test_not_between_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x NOT BETWEEN 1 AND 10")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, Between)
        self.assertTrue(node.where.negated)

    def test_in_list_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x IN (1, 2, 3)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, InList)
        self.assertEqual(len(node.where.values), 3)

    def test_not_in_list_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x NOT IN (1, 2, 3)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, InList)
        self.assertTrue(node.where.negated)

    def test_is_null_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x IS NULL")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, IsNull)
        self.assertFalse(node.where.negated)

    def test_is_not_null_expression(self) -> None:
        tokens = tokenize("SELECT * FROM t WHERE x IS NOT NULL")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, IsNull)
        self.assertTrue(node.where.negated)

    def test_arithmetic_addition(self) -> None:
        tokens = tokenize("SELECT x + y FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, BinaryOp)
        self.assertEqual(node.select_items[0].expr.op, "+")

    def test_arithmetic_multiplication(self) -> None:
        tokens = tokenize("SELECT x * y FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, BinaryOp)
        self.assertEqual(node.select_items[0].expr.op, "*")

    def test_function_call(self) -> None:
        tokens = tokenize("SELECT COUNT(*) FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, FunctionCall)
        self.assertEqual(node.select_items[0].expr.name, "COUNT")

    def test_table_qualified_column(self) -> None:
        tokens = tokenize("SELECT t.x FROM t")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.select_items[0].expr, Identifier)
        self.assertEqual(node.select_items[0].expr.table, "t")
        self.assertEqual(node.select_items[0].expr.name, "x")


class TestParserComplex(unittest.TestCase):
    """Test complex SQL statements."""

    def test_full_select_statement(self) -> None:
        sql = (
            "SELECT DISTINCT t1.id, t1.name, COUNT(*), SUM(t2.amount) "
            "FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id "
            "WHERE t1.age > 18 AND t1.name LIKE 'A%' "
            "GROUP BY t1.id, t1.name "
            "HAVING COUNT(*) > 1 "
            "ORDER BY t1.name ASC, COUNT(*) DESC "
            "LIMIT 10 OFFSET 5"
        )
        tokens = tokenize(sql)
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node, Select)
        self.assertTrue(node.distinct)
        self.assertIsNotNone(node.from_table)
        self.assertIsNotNone(node.from_table.join)
        self.assertIsNotNone(node.where)
        self.assertIsNotNone(node.group_by)
        self.assertIsNotNone(node.having)
        self.assertIsNotNone(node.order_by)
        self.assertEqual(node.limit, 10)
        self.assertEqual(node.offset, 5)

    def test_multiple_statements(self) -> None:
        sql = "CREATE TABLE t (id INT); INSERT INTO t (id) VALUES (1); SELECT * FROM t"
        tokens = tokenize(sql)
        result = Parser(tokens)._parse()
        self.assertEqual(len(result), 3)
        self.assertIsInstance(result[0], CreateTable)
        self.assertIsInstance(result[1], Insert)
        self.assertIsInstance(result[2], Select)


class TestParserEdgeCases(unittest.TestCase):
    """Test edge cases and potential bugs found during review."""

    # --- Issue 1: _parse_not() MINUS branch falls through ---
    # When parsing `-x`, the MINUS branch creates UnaryOp("-", x) but does not return.
    # This causes the code to fall through to _parse_comparison(), which may
    # incorrectly consume more tokens.

    def test_unary_minus_should_not_fallthrough(self) -> None:
        """Bug: -x in WHERE clause should parse as UnaryOp("-", x), not fall through."""
        tokens = tokenize("SELECT * FROM t WHERE x = -5")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)
        # The right side should be a UnaryOp("-", Literal(5))
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "=")
        self.assertIsInstance(node.where.right, UnaryOp)
        self.assertEqual(node.where.right.op, "-")

    def test_unary_minus_in_expression(self) -> None:
        """Bug: -x + y should parse correctly."""
        tokens = tokenize("SELECT * FROM t WHERE x = -1 + 2")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)
        # x = (-1) + 2
        self.assertIsInstance(node.where, BinaryOp)
        self.assertEqual(node.where.op, "=")

    def test_nested_unary_minus(self) -> None:
        """Edge case: -(-5) should parse as nested UnaryOp."""
        # Using parentheses to avoid lexer interpreting -- as comment
        tokens = tokenize("SELECT * FROM t WHERE x = -(-5)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)
        self.assertIsInstance(node.where, BinaryOp)
        # x = -(-5)
        self.assertIsInstance(node.where.right, UnaryOp)
        self.assertIsInstance(node.where.right.operand, UnaryOp)

    # --- Issue 2: _parse_not() has two NOT branches (duplicate code) ---
    # Lines 487-508 and 544-549 both handle NOT. The second one is unreachable
    # because the first one already matches TokenType.NOT.

    def test_not_in_should_work(self) -> None:
        """NOT IN should parse correctly."""
        tokens = tokenize("SELECT * FROM t WHERE x NOT IN (1, 2, 3)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, InList)
        self.assertTrue(node.where.negated)

    def test_not_between_should_work(self) -> None:
        """NOT BETWEEN should parse correctly."""
        tokens = tokenize("SELECT * FROM t WHERE x NOT BETWEEN 1 AND 10")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, Between)
        self.assertTrue(node.where.negated)

    def test_not_is_null_should_work(self) -> None:
        """NOT IS NULL should parse correctly as IS NOT NULL."""
        tokens = tokenize("SELECT * FROM t WHERE x IS NOT NULL")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsInstance(node.where, IsNull)
        self.assertTrue(node.where.negated)

    # --- Issue 3: _is_keyword() may cause alias inference issues ---
    # If a table alias is a keyword, it might not be inferred correctly.

    def test_table_alias_with_as(self) -> None:
        """Table alias with AS should work."""
        tokens = tokenize("SELECT t1.id FROM users AS t1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.from_table)
        self.assertEqual(node.from_table.alias, "t1")

    def test_table_alias_without_as(self) -> None:
        """Table alias without AS should work (implicit alias)."""
        tokens = tokenize("SELECT t1.id FROM users t1")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.from_table)
        self.assertEqual(node.from_table.alias, "t1")

    # --- Issue 4: Subquery parsing edge cases ---

    def test_subquery_in_where(self) -> None:
        """Subquery in WHERE clause should parse as InSubquery."""
        from minidb.parser.ast_nodes import InSubquery
        tokens = tokenize("SELECT * FROM t1 WHERE id IN (SELECT id FROM t2)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)
        self.assertIsInstance(node.where, InSubquery)

    def test_exists_subquery(self) -> None:
        """EXISTS subquery should parse."""
        from minidb.parser.ast_nodes import Exists
        tokens = tokenize("SELECT * FROM t1 WHERE EXISTS (SELECT 1 FROM t2)")
        result = Parser(tokens)._parse()
        node = result[0]
        self.assertIsNotNone(node.where)
        self.assertIsInstance(node.where, Exists)


if __name__ == "__main__":
    unittest.main()
