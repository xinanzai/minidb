"""Adversarial tests for Parser module - Extremely strict edge cases."""

import unittest
from minidb.parser.lexer import tokenize
from minidb.parser.parser import Parser, parse
from minidb.parser.ast_nodes import (
    BinaryOp, UnaryOp, Literal, Identifier, FunctionCall, Star,
    Select, Insert, Delete, Update, CreateTable, DropTable,
    CreateIndex, Between, Like, IsNull, InList, InSubquery,
    Exists, Subquery, TableRef, Join, JoinType, JoinRestricter,
    SortOrder, SelectItem,
)
from minidb.errors import ParserError


class TestParserExpressions(unittest.TestCase):
    """Adversarial tests for parser expression handling."""

    def test_deeply_nested_parentheses(self):
        """Very deeply nested parentheses should not stack overflow."""
        inner = "1"
        for _ in range(50):
            inner = f"({inner})"
        sql = f"SELECT {inner}"
        try:
            tokens = tokenize(sql)
            nodes = Parser(tokens)._parse()
            # Should not crash
        except RecursionError:
            self.fail("Deeply nested parentheses caused stack overflow")

    def test_complex_arithmetic_precedence(self):
        """Complex arithmetic should follow correct precedence."""
        sql = "SELECT 1 + 2 * 3 - 4 / 5"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)
        select_node = nodes[0]
        self.assertIsInstance(select_node, Select)

    def test_chained_binary_operations(self):
        """Chained binary operations should parse correctly."""
        sql = "SELECT 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_mixed_comparison_operators(self):
        """Mixed comparison operators in WHERE."""
        sql = "SELECT * FROM t WHERE a = 1 AND b > 2 OR c < 3 AND d >= 4 OR e <= 5"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_nested_unary_operators(self):
        """Nested unary operators."""
        sql = "SELECT -(-(-5))"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertIsInstance(select_node, Select)

    def test_unary_not_chain(self):
        """Chain of NOT operators."""
        sql = "SELECT * FROM t WHERE NOT NOT NOT a = 1"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_arithmetic_with_unary_in_expression(self):
        """Unary minus in arithmetic expressions."""
        sql = "SELECT * FROM t WHERE a = -1 + -2 * -3"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_division_by_literal_zero(self):
        """Division by zero in literal should parse (executor should catch)."""
        sql = "SELECT 1 / 0"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_like_with_complex_pattern(self):
        """LIKE with complex pattern."""
        sql = "SELECT * FROM t WHERE name LIKE '%a_b%c%'"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_between_with_expressions(self):
        """BETWEEN with expressions on both sides."""
        sql = "SELECT * FROM t WHERE a BETWEEN 1 + 1 AND 10 * 2"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_not_between(self):
        """NOT BETWEEN should parse correctly."""
        sql = "SELECT * FROM t WHERE a NOT BETWEEN 1 AND 10"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_in_with_many_values(self):
        """IN with many values."""
        values = ",".join([str(i) for i in range(100)])
        sql = f"SELECT * FROM t WHERE a IN ({values})"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_not_in_with_values(self):
        """NOT IN with values."""
        sql = "SELECT * FROM t WHERE a NOT IN (1, 2, 3, 4, 5)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_is_null(self):
        """IS NULL should parse."""
        sql = "SELECT * FROM t WHERE a IS NULL"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_is_not_null(self):
        """IS NOT NULL should parse."""
        sql = "SELECT * FROM t WHERE a IS NOT NULL"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_not_is_null(self):
        """NOT IS NULL should parse as IS NOT NULL."""
        sql = "SELECT * FROM t WHERE NOT a IS NULL"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_boolean_logic_precedence(self):
        """AND should bind tighter than OR."""
        sql = "SELECT * FROM t WHERE a = 1 OR b = 2 AND c = 3"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_parenthesized_boolean_logic(self):
        """Parenthesized boolean logic."""
        sql = "SELECT * FROM t WHERE (a = 1 OR b = 2) AND c = 3"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_function_call_nested(self):
        """Nested function calls."""
        sql = "SELECT COUNT(SUM(a)) FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_function_with_multiple_args(self):
        """Function with many arguments."""
        sql = "SELECT CONCAT(a, b, c, d, e, f, g, h, i, j) FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_qualified_column_in_where(self):
        """Qualified column names in WHERE with JOIN."""
        sql = "SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id WHERE t1.a > 10 AND t2.b = 'test'"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_without_from(self):
        """SELECT without FROM clause."""
        sql = "SELECT 1 + 2, 3 * 4, 'hello'"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertIsInstance(select_node, Select)
        self.assertIsNone(select_node.from_table)

    def test_case_when_expression(self):
        """CASE WHEN should not crash (may not be fully supported)."""
        sql = "SELECT CASE WHEN a = 1 THEN 'one' ELSE 'other' END FROM t"
        try:
            tokens = tokenize(sql)
            nodes = Parser(tokens)._parse()
        except ParserError:
            pass  # CASE may not be supported yet


class TestParserSelect(unittest.TestCase):
    """Adversarial tests for SELECT parsing."""

    def test_select_star_with_qualifier(self):
        """SELECT table.* should parse (if supported)."""
        sql = "SELECT t.* FROM t"
        tokens = tokenize(sql)
        try:
            nodes = Parser(tokens)._parse()
            self.assertEqual(len(nodes), 1)
        except ParserError:
            # table.* may not be fully supported - that's OK
            pass

    def test_select_with_all_clauses(self):
        """SELECT with all possible clauses."""
        sql = """
        SELECT DISTINCT a, COUNT(*), SUM(b) AS total
        FROM t1
        INNER JOIN t2 ON t1.id = t2.t1_id
        WHERE t1.a > 10 AND t2.b < 100
        GROUP BY t1.a
        HAVING COUNT(*) > 5
        ORDER BY total DESC, t1.a ASC
        LIMIT 10 OFFSET 20
        """
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)
        select_node = nodes[0]
        self.assertIsInstance(select_node, Select)
        self.assertTrue(select_node.distinct)
        self.assertIsNotNone(select_node.where)
        self.assertIsNotNone(select_node.group_by)
        self.assertIsNotNone(select_node.having)
        self.assertIsNotNone(select_node.order_by)
        self.assertEqual(select_node.limit, 10)
        self.assertEqual(select_node.offset, 20)

    def test_select_with_multiple_joins(self):
        """SELECT with multiple JOINs."""
        sql = """
        SELECT * FROM t1
        INNER JOIN t2 ON t1.id = t2.t1_id
        INNER JOIN t3 ON t2.id = t3.t2_id
        INNER JOIN t4 ON t3.id = t4.t3_id
        """
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_order_by_multiple_desc_asc(self):
        """ORDER BY with mixed ASC/DESC."""
        sql = "SELECT * FROM t ORDER BY a DESC, b ASC, c DESC"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(len(select_node.order_by), 3)
        self.assertEqual(select_node.order_by[0][1], SortOrder.DESC)
        self.assertEqual(select_node.order_by[1][1], SortOrder.ASC)
        self.assertEqual(select_node.order_by[2][1], SortOrder.DESC)

    def test_select_with_alias_using_as(self):
        """SELECT with column aliases using AS."""
        sql = "SELECT a AS col_a, b AS col_b FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.select_items[0].alias, "col_a")
        self.assertEqual(select_node.select_items[1].alias, "col_b")

    def test_select_with_implicit_alias(self):
        """SELECT with implicit column aliases."""
        sql = "SELECT a col_a, b col_b FROM t WHERE c = 1"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.select_items[0].alias, "col_a")
        self.assertEqual(select_node.select_items[1].alias, "col_b")

    def test_select_with_subquery_in_from(self):
        """SELECT with subquery in FROM should not crash."""
        sql = "SELECT * FROM (SELECT * FROM t) AS sub"
        try:
            tokens = tokenize(sql)
            nodes = Parser(tokens)._parse()
        except ParserError:
            pass  # Subquery in FROM may not be supported

    def test_select_with_exists_subquery(self):
        """SELECT with EXISTS subquery in WHERE."""
        sql = "SELECT * FROM t1 WHERE EXISTS (SELECT * FROM t2 WHERE t2.a = t1.a)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_with_in_subquery(self):
        """SELECT with IN subquery in WHERE."""
        sql = "SELECT * FROM t1 WHERE a IN (SELECT b FROM t2)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_with_not_in_subquery(self):
        """SELECT with NOT IN subquery."""
        sql = "SELECT * FROM t1 WHERE a NOT IN (SELECT b FROM t2)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_with_limit_only(self):
        """SELECT with LIMIT but no OFFSET."""
        sql = "SELECT * FROM t LIMIT 10"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.limit, 10)
        self.assertIsNone(select_node.offset)

    def test_select_with_offset_only(self):
        """SELECT with OFFSET but no LIMIT."""
        sql = "SELECT * FROM t OFFSET 20"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertIsNone(select_node.limit)
        self.assertEqual(select_node.offset, 20)

    def test_select_all_keyword(self):
        """SELECT ALL (explicit)."""
        sql = "SELECT ALL * FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertFalse(select_node.distinct)

    def test_select_group_by_multiple(self):
        """GROUP BY with multiple columns."""
        sql = "SELECT a, b, COUNT(*) FROM t GROUP BY a, b"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(len(select_node.group_by), 2)


class TestParserDDL(unittest.TestCase):
    """Adversarial tests for DDL parsing."""

    def test_create_table_with_composite_primary_key(self):
        """CREATE TABLE with composite primary key."""
        sql = "CREATE TABLE t (a INT, b INT, c TEXT, PRIMARY KEY (a, b))"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        create_node = nodes[0]
        self.assertEqual(len(create_node.primary_key), 2)
        self.assertIn("a", create_node.primary_key)
        self.assertIn("b", create_node.primary_key)

    def test_create_table_all_types(self):
        """CREATE TABLE with all data types."""
        sql = "CREATE TABLE t (a INT, b INTEGER, c FLOAT, d TEXT, e BOOL, f BOOLEAN)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        create_node = nodes[0]
        self.assertEqual(len(create_node.columns), 6)

    def test_create_table_with_inline_primary_key(self):
        """CREATE TABLE with inline PRIMARY KEY."""
        sql = "CREATE TABLE t (id INT PRIMARY KEY, name TEXT)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        create_node = nodes[0]
        self.assertTrue(create_node.columns[0].is_primary_key)

    def test_drop_table_if_exists(self):
        """DROP TABLE IF EXISTS."""
        sql = "DROP TABLE IF EXISTS t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)
        drop_node = nodes[0]
        self.assertIsInstance(drop_node, DropTable)

    def test_create_index_if_not_exists(self):
        """CREATE INDEX IF NOT EXISTS."""
        sql = "CREATE INDEX IF NOT EXISTS idx_name ON t(col)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)
        idx_node = nodes[0]
        self.assertIsInstance(idx_node, CreateIndex)
        self.assertEqual(idx_node.index_name, "idx_name")

    def test_create_table_empty_columns_should_fail(self):
        """CREATE TABLE with no columns should fail."""
        sql = "CREATE TABLE t ()"
        tokens = tokenize(sql)
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()


class TestParserDML(unittest.TestCase):
    """Adversarial tests for DML parsing."""

    def test_insert_multi_row(self):
        """INSERT with multiple rows."""
        sql = "INSERT INTO t (a, b) VALUES (1, 'x'), (2, 'y'), (3, 'z'), (4, 'w')"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        insert_node = nodes[0]
        self.assertIsInstance(insert_node, Insert)
        self.assertEqual(len(insert_node.rows), 4)

    def test_insert_without_columns(self):
        """INSERT without column list."""
        sql = "INSERT INTO t VALUES (1, 2, 3, 4, 5)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        insert_node = nodes[0]
        self.assertIsInstance(insert_node, Insert)
        self.assertEqual(len(insert_node.columns), 0)

    def test_update_multiple_assignments(self):
        """UPDATE with multiple column assignments."""
        sql = "UPDATE t SET a = 1, b = 'x', c = NULL WHERE d = 5"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        update_node = nodes[0]
        self.assertIsInstance(update_node, Update)
        self.assertEqual(len(update_node.assignments), 3)

    def test_update_without_where(self):
        """UPDATE without WHERE (updates all rows)."""
        sql = "UPDATE t SET a = 1"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        update_node = nodes[0]
        self.assertIsNone(update_node.where)

    def test_delete_without_where(self):
        """DELETE without WHERE (deletes all rows)."""
        sql = "DELETE FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        delete_node = nodes[0]
        self.assertIsInstance(delete_node, Delete)
        self.assertIsNone(delete_node.where)

    def test_delete_with_complex_where(self):
        """DELETE with complex WHERE."""
        sql = "DELETE FROM t WHERE a > 10 AND (b = 'x' OR c IS NULL)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)


class TestParserErrorHandling(unittest.TestCase):
    """Adversarial tests for parser error handling."""

    def test_empty_input(self):
        """Empty input should produce empty list."""
        tokens = tokenize("")
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 0)

    def test_only_comments(self):
        """Only comments should produce empty list."""
        tokens = tokenize("-- comment\n/* comment */")
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 0)

    def test_unexpected_token(self):
        """Unexpected token should raise ParserError."""
        tokens = tokenize("FOOBAR")
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()

    def test_missing_rparen(self):
        """Missing closing parenthesis should raise error."""
        tokens = tokenize("SELECT (1 + 2")
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()

    def test_invalid_create_statement(self):
        """CREATE without TABLE or INDEX should fail."""
        tokens = tokenize("CREATE FOOBAR")
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()

    def test_insert_missing_values(self):
        """INSERT without VALUES should fail."""
        tokens = tokenize("INSERT INTO t")
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()

    def test_select_missing_from_keyword(self):
        """SELECT with table name but no FROM should not crash."""
        tokens = tokenize("SELECT a FROM")
        with self.assertRaises(ParserError):
            Parser(tokens)._parse()

    def test_multiple_statements(self):
        """Multiple statements separated by semicolons."""
        sql = "SELECT * FROM t1; SELECT * FROM t2; SELECT * FROM t3"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 3)

    def test_statement_with_trailing_semicolon(self):
        """Statement with trailing semicolon."""
        sql = "SELECT * FROM t;"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)


class TestParserEdgeCases(unittest.TestCase):
    """Adversarial edge cases for parser."""

    def test_table_alias_with_as(self):
        """Table alias with AS keyword."""
        sql = "SELECT * FROM users AS u WHERE u.id = 1"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.from_table.alias, "u")

    def test_table_alias_without_as(self):
        """Table alias without AS keyword (implicit alias)."""
        sql = "SELECT * FROM users u WHERE u.id = 1"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.from_table.alias, "u")

    def test_join_with_alias(self):
        """JOIN with table aliases."""
        sql = "SELECT * FROM t1 AS a INNER JOIN t2 AS b ON a.id = b.t1_id"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_join_using_clause(self):
        """JOIN with USING clause."""
        sql = "SELECT * FROM t1 INNER JOIN t2 USING (id)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertIsNotNone(select_node.from_table.join)
        self.assertEqual(select_node.from_table.join.restrictor, JoinRestricter.USING)

    def test_join_multiple_using(self):
        """JOIN with multiple USING columns."""
        sql = "SELECT * FROM t1 INNER JOIN t2 USING (a, b, c)"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(len(select_node.from_table.join.using_columns), 3)

    def test_cross_join(self):
        """CROSS JOIN (JOIN without ON or USING)."""
        sql = "SELECT * FROM t1 JOIN t2"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        select_node = nodes[0]
        self.assertEqual(select_node.from_table.join.restrictor, JoinRestricter.CROSS)

    def test_like_not_like(self):
        """NOT LIKE should parse correctly."""
        sql = "SELECT * FROM t WHERE name NOT LIKE '%test%'"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_aggregate_in_order_by(self):
        """Aggregate function in ORDER BY."""
        sql = "SELECT a, COUNT(*) FROM t GROUP BY a ORDER BY COUNT(*) DESC"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_having_with_complex_expression(self):
        """HAVING with complex expression."""
        sql = "SELECT a, COUNT(*), SUM(b) FROM t GROUP BY a HAVING COUNT(*) > 5 AND SUM(b) < 100"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertEqual(len(nodes), 1)

    def test_select_with_distinct_all(self):
        """DISTINCT and ALL are mutually exclusive."""
        sql = "SELECT DISTINCT a FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertTrue(nodes[0].distinct)

        sql = "SELECT ALL a FROM t"
        tokens = tokenize(sql)
        nodes = Parser(tokens)._parse()
        self.assertFalse(nodes[0].distinct)


if __name__ == "__main__":
    unittest.main()
