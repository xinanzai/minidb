"""Unit tests for the SQL Lexer."""

import unittest
from minidb.parser.lexer import Lexer, tokenize, TokenType


class TestLexerBasic(unittest.TestCase):
    """Test basic tokenization."""

    def test_simple_select(self) -> None:
        tokens = tokenize("SELECT * FROM t")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.SELECT, TokenType.STAR, TokenType.FROM,
            TokenType.IDENTIFIER, TokenType.EOF,
        ])

    def test_integer_literal(self) -> None:
        tokens = tokenize("42")
        self.assertEqual(tokens[0].type, TokenType.INTEGER_LITERAL)
        self.assertEqual(tokens[0].value, "42")

    def test_float_literal(self) -> None:
        tokens = tokenize("3.14")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "3.14")

    def test_string_literal(self) -> None:
        tokens = tokenize("'hello world'")
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(tokens[0].value, "hello world")

    def test_string_with_escaped_quote(self) -> None:
        tokens = tokenize("'it''s'")
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(tokens[0].value, "it's")

    def test_identifier(self) -> None:
        tokens = tokenize("my_table")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "my_table")

    def test_keyword_uppercase(self) -> None:
        tokens = tokenize("SELECT")
        self.assertEqual(tokens[0].type, TokenType.SELECT)

    def test_keyword_lowercase(self) -> None:
        tokens = tokenize("select")
        self.assertEqual(tokens[0].type, TokenType.SELECT)

    def test_keyword_mixedcase(self) -> None:
        tokens = tokenize("Select")
        self.assertEqual(tokens[0].type, TokenType.SELECT)


class TestLexerOperators(unittest.TestCase):
    """Test operator tokenization."""

    def test_equality(self) -> None:
        tokens = tokenize("=")
        self.assertEqual(tokens[0].type, TokenType.EQUAL)

    def test_not_equal_bang(self) -> None:
        tokens = tokenize("!=")
        self.assertEqual(tokens[0].type, TokenType.NOT_EQUAL)

    def test_not_equal_ltgt(self) -> None:
        tokens = tokenize("<>")
        self.assertEqual(tokens[0].type, TokenType.NOT_EQUAL)

    def test_less_than(self) -> None:
        tokens = tokenize("<")
        self.assertEqual(tokens[0].type, TokenType.LESS)

    def test_greater_than(self) -> None:
        tokens = tokenize(">")
        self.assertEqual(tokens[0].type, TokenType.GREATER)

    def test_less_equal(self) -> None:
        tokens = tokenize("<=")
        self.assertEqual(tokens[0].type, TokenType.LESS_EQUAL)

    def test_greater_equal(self) -> None:
        tokens = tokenize(">=")
        self.assertEqual(tokens[0].type, TokenType.GREATER_EQUAL)

    def test_arithmetic_ops(self) -> None:
        tokens = tokenize("+ - * /")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.PLUS, TokenType.MINUS,
            TokenType.STAR, TokenType.SLASH, TokenType.EOF,
        ])


class TestLexerSymbols(unittest.TestCase):
    """Test symbol tokenization."""

    def test_parens(self) -> None:
        tokens = tokenize("()")
        types = [t.type for t in tokens]
        self.assertEqual(types, [TokenType.LPAREN, TokenType.RPAREN, TokenType.EOF])

    def test_comma(self) -> None:
        tokens = tokenize(",")
        self.assertEqual(tokens[0].type, TokenType.COMMA)

    def test_semicolon(self) -> None:
        tokens = tokenize(";")
        self.assertEqual(tokens[0].type, TokenType.SEMICOLON)

    def test_dot(self) -> None:
        tokens = tokenize(".")
        self.assertEqual(tokens[0].type, TokenType.DOT)


class TestLexerComments(unittest.TestCase):
    """Test comment handling."""

    def test_line_comment(self) -> None:
        tokens = tokenize("SELECT * FROM t -- comment")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.SELECT, TokenType.STAR, TokenType.FROM,
            TokenType.IDENTIFIER, TokenType.EOF,
        ])

    def test_block_comment(self) -> None:
        tokens = tokenize("SELECT * /* comment */ FROM t")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.SELECT, TokenType.STAR, TokenType.FROM,
            TokenType.IDENTIFIER, TokenType.EOF,
        ])


class TestLexerWhitespace(unittest.TestCase):
    """Test whitespace handling."""

    def test_spaces(self) -> None:
        tokens = tokenize("SELECT  *  FROM  t")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.SELECT, TokenType.STAR, TokenType.FROM,
            TokenType.IDENTIFIER, TokenType.EOF,
        ])

    def test_tabs_and_newlines(self) -> None:
        tokens = tokenize("SELECT\n\t*\nFROM\t\nt")
        types = [t.type for t in tokens]
        self.assertEqual(types, [
            TokenType.SELECT, TokenType.STAR, TokenType.FROM,
            TokenType.IDENTIFIER, TokenType.EOF,
        ])


class TestLexerLineColumns(unittest.TestCase):
    """Test line and column tracking."""

    def test_line_and_column_simple(self) -> None:
        tokens = tokenize("SELECT * FROM t")
        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[0].column, 1)
        self.assertEqual(tokens[1].line, 1)
        self.assertEqual(tokens[1].column, 8)

    def test_line_across_newline(self) -> None:
        tokens = tokenize("SELECT\n*")
        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[1].line, 2)


class TestLexerComplexSQL(unittest.TestCase):
    """Test complex SQL statements."""

    def test_create_table(self) -> None:
        sql = "CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT)"
        tokens = tokenize(sql)
        types = [t.type for t in tokens]
        self.assertIn(TokenType.CREATE, types)
        self.assertIn(TokenType.TABLE, types)
        self.assertIn(TokenType.IDENTIFIER, types)

    def test_select_with_where(self) -> None:
        sql = "SELECT id, name FROM users WHERE age > 18 AND name = 'Alice'"
        tokens = tokenize(sql)
        types = [t.type for t in tokens]
        self.assertIn(TokenType.WHERE, types)
        self.assertIn(TokenType.GREATER, types)
        self.assertIn(TokenType.AND, types)

    def test_insert(self) -> None:
        sql = "INSERT INTO users (id, name) VALUES (1, 'Alice')"
        tokens = tokenize(sql)
        types = [t.type for t in tokens]
        self.assertIn(TokenType.INSERT, types)
        self.assertIn(TokenType.INTO, types)
        self.assertIn(TokenType.VALUES, types)

    def test_select_with_join(self) -> None:
        sql = "SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id"
        tokens = tokenize(sql)
        types = [t.type for t in tokens]
        self.assertIn(TokenType.INNER, types)
        self.assertIn(TokenType.JOIN, types)
        self.assertIn(TokenType.ON, types)

    def test_select_with_group_by(self) -> None:
        sql = "SELECT col1, COUNT(*) FROM t GROUP BY col1 HAVING COUNT(*) > 1"
        tokens = tokenize(sql)
        types = [t.type for t in tokens]
        self.assertIn(TokenType.GROUP, types)
        self.assertIn(TokenType.HAVING, types)
        # COUNT is parsed as IDENTIFIER (not a keyword) so it can be used as function name
        count_identifiers = [t for t in tokens if t.type == TokenType.IDENTIFIER and t.value == "COUNT"]
        self.assertTrue(len(count_identifiers) >= 1)


class TestLexerErrors(unittest.TestCase):
    """Test lexer error handling."""

    def test_unterminated_string(self) -> None:
        with self.assertRaises(Exception):
            tokenize("'unterminated string")

    def test_invalid_character(self) -> None:
        with self.assertRaises(Exception):
            tokenize("SELECT @ FROM t")


class TestLexerEdgeCases(unittest.TestCase):
    """Test edge cases and potential bugs found during review."""

    # --- Issue 1: Scientific notation not supported ---

    def test_scientific_notation_with_e(self) -> None:
        """Bug: 1e5 should be tokenized as a single FLOAT_LITERAL."""
        tokens = tokenize("1e5")
        # Currently this fails - it tokenizes as: INTEGER_LITERAL(1), IDENTIFIER(e), INTEGER_LITERAL(5)
        self.assertEqual(len([t for t in tokens if t.type != TokenType.EOF]), 1)
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1e5")

    def test_scientific_notation_with_capital_e(self) -> None:
        """Bug: 1E5 should be tokenized as a single FLOAT_LITERAL."""
        tokens = tokenize("1E5")
        self.assertEqual(len([t for t in tokens if t.type != TokenType.EOF]), 1)
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1E5")

    def test_scientific_notation_with_exponent_sign(self) -> None:
        """Bug: 1.5e-10 should be tokenized as a single FLOAT_LITERAL."""
        tokens = tokenize("1.5e-10")
        # This should be ONE token, not multiple tokens
        non_eof_tokens = [t for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(len(non_eof_tokens), 1)
        self.assertEqual(non_eof_tokens[0].type, TokenType.FLOAT_LITERAL)

    def test_scientific_notation_positive_exponent(self) -> None:
        """Bug: 1.5e+10 should be tokenized as a single FLOAT_LITERAL."""
        tokens = tokenize("1.5e+10")
        non_eof_tokens = [t for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(len(non_eof_tokens), 1)
        self.assertEqual(non_eof_tokens[0].type, TokenType.FLOAT_LITERAL)

    def test_scientific_notation_in_expression(self) -> None:
        """Scientific notation in a WHERE clause should work."""
        tokens = tokenize("SELECT * FROM t WHERE x > 1e5")
        float_tokens = [t for t in tokens if t.type == TokenType.FLOAT_LITERAL]
        self.assertEqual(len(float_tokens), 1)
        self.assertEqual(float_tokens[0].value, "1e5")

    # --- Issue 2: INT and INTEGER produce different token types ---

    def test_int_and_integer_same_type(self) -> None:
        """Bug: INT and INTEGER should produce the same token type."""
        tokens_int = tokenize("INT")
        tokens_integer = tokenize("INTEGER")
        # Currently these are different: TokenType.INT vs TokenType.INTEGER
        self.assertEqual(tokens_int[0].type, tokens_integer[0].type)

    def test_int_in_create_table(self) -> None:
        """INT and INTEGER should be treated the same in CREATE TABLE."""
        tokens1 = tokenize("CREATE TABLE t (id INT)")
        tokens2 = tokenize("CREATE TABLE t (id INTEGER)")
        # Find the type tokens
        type_tokens1 = [t for t in tokens1 if t.type in (TokenType.INT, TokenType.INTEGER)]
        type_tokens2 = [t for t in tokens2 if t.type in (TokenType.INT, TokenType.INTEGER)]
        self.assertEqual(type_tokens1[0].type, type_tokens2[0].type)

    # --- Note: Aggregate function names are already IDENTIFIERS (not keywords) ---
    # This is a good design choice that allows them to be used as column names.

    def test_count_as_column_name_is_identifier(self) -> None:
        """COUNT should be parsed as IDENTIFIER when used as column name."""
        tokens = tokenize("SELECT count FROM items")
        count_token = [t for t in tokens if t.value == "count"][0]
        # This works correctly - count is an IDENTIFIER
        self.assertEqual(count_token.type, TokenType.IDENTIFIER)

    def test_count_in_function_context_is_identifier(self) -> None:
        """COUNT in COUNT(*) is also IDENTIFIER (parser determines it's a function)."""
        tokens = tokenize("COUNT(*)")
        count_token = [t for t in tokens if t.value == "COUNT"][0]
        # COUNT is IDENTIFIER - parser will recognize it as function when followed by (
        self.assertEqual(count_token.type, TokenType.IDENTIFIER)


if __name__ == "__main__":
    unittest.main()
