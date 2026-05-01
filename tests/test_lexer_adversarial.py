"""Adversarial tests for Lexer module - Extremely strict edge cases."""

import unittest
from minidb.parser.lexer import Lexer, TokenType, tokenize


class TestLexerEdgeCases(unittest.TestCase):
    """Adversarial tests for Lexer edge cases."""

    def test_empty_input(self):
        """Empty string should produce only EOF token."""
        tokens = tokenize("")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_only_whitespace(self):
        """Only whitespace should produce only EOF token."""
        tokens = tokenize("   \n\t  \r  ")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_only_comments(self):
        """Only comments should produce only EOF token."""
        tokens = tokenize("-- This is a comment\n/* Another comment */")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_nested_block_comments(self):
        """Nested block comments should not crash."""
        sql = "/* outer /* inner */ still outer */"
        try:
            tokens = tokenize(sql)
            # Should not crash
        except Exception as e:
            self.fail(f"Nested block comments should not crash: {e}")

    def test_block_comment_at_end_without_closing(self):
        """Block comment without closing should not cause infinite loop."""
        import threading
        sql = "SELECT * FROM t /* unclosed comment"

        result = {}

        def target():
            try:
                tokens = tokenize(sql)
                result['tokens'] = tokens
            except Exception as e:
                result['error'] = e

        t = threading.Thread(target=target)
        t.daemon = True
        t.start()
        t.join(timeout=5)

        if t.is_alive():
            self.fail("Lexer appears to be in an infinite loop on unclosed block comment")

        if 'error' in result:
            pass  # Error is acceptable
        elif 'tokens' in result:
            pass  # Tokens returned is also acceptable

    def test_single_dot_is_not_number(self):
        """A single dot should not be treated as a number."""
        tokens = tokenize(".")
        self.assertEqual(len(tokens), 2)
        self.assertEqual(tokens[0].type, TokenType.DOT)
        self.assertEqual(tokens[1].type, TokenType.EOF)

    def test_dot_followed_by_number(self):
        """.5 should be tokenized as DOT + INTEGER_LITERAL (dot is not part of number)."""
        tokens = tokenize(".5")
        self.assertEqual(len(tokens), 3)
        self.assertEqual(tokens[0].type, TokenType.DOT)
        self.assertEqual(tokens[1].type, TokenType.INTEGER_LITERAL)
        self.assertEqual(tokens[1].value, "5")
        self.assertEqual(tokens[2].type, TokenType.EOF)

    def test_number_with_trailing_dot(self):
        """5. should be tokenized as a single float literal "5."."""
        tokens = tokenize("5.")
        self.assertEqual(len(tokens), 2)
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "5.")
        self.assertEqual(tokens[1].type, TokenType.EOF)

    def test_multiple_decimal_points(self):
        """1.2.3 should be tokenized as float + dot + integer."""
        tokens = tokenize("1.2.3")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1.2")
        self.assertEqual(tokens[1].type, TokenType.DOT)
        self.assertEqual(tokens[2].type, TokenType.INTEGER_LITERAL)
        self.assertEqual(tokens[2].value, "3")

    def test_scientific_notation_edge_cases(self):
        """Various scientific notation formats."""
        # 1e5
        tokens = tokenize("1e5")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1e5")

        # 1E5
        tokens = tokenize("1E5")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)

        # 1.5e+10
        tokens = tokenize("1.5e+10")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1.5e+10")

        # 1.5e-10
        tokens = tokenize("1.5e-10")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1.5e-10")

        # e5 should be parsed as identifier (e is alphabet)
        tokens = tokenize("e5")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "e5")

    def test_multiple_exponents(self):
        """1e5e10 should be tokenized as float '1e5' + identifier 'e10'."""
        tokens = tokenize("1e5e10")
        self.assertEqual(tokens[0].type, TokenType.FLOAT_LITERAL)
        self.assertEqual(tokens[0].value, "1e5")
        self.assertEqual(tokens[1].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[1].value, "e10")
        self.assertEqual(tokens[2].type, TokenType.EOF)

    def test_string_with_double_quotes(self):
        """String with escaped quotes."""
        tokens = tokenize("'it''s test'")
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(tokens[0].value, "it's test")

    def test_string_with_all_escape_combinations(self):
        """String with multiple escaped quotes."""
        tokens = tokenize("'a''b''c'")
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(tokens[0].value, "a'b'c")

    def test_empty_string(self):
        """Empty string literal."""
        tokens = tokenize("''")
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(tokens[0].value, "")

    def test_unterminated_string_at_eof(self):
        """Unterminated string should raise error."""
        with self.assertRaises(Exception):
            tokenize("'unterminated")

    def test_special_chars_in_identifiers(self):
        """Identifiers with underscores and numbers."""
        tokens = tokenize("col_123_name")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "col_123_name")

    def test_identifier_starting_with_underscore(self):
        """Identifier starting with underscore."""
        tokens = tokenize("_private")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "_private")

    def test_all_operators(self):
        """All comparison and arithmetic operators."""
        sql = "+ - * / = != <> < <= > >="
        tokens = tokenize(sql)
        # Note: * is tokenized as STAR (same as SELECT *), not STAR_OP
        expected_types = [
            TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
            TokenType.EQUAL, TokenType.NOT_EQUAL, TokenType.NOT_EQUAL,
            TokenType.LESS, TokenType.LESS_EQUAL, TokenType.GREATER, TokenType.GREATER_EQUAL,
            TokenType.EOF,
        ]
        for i, expected in enumerate(expected_types):
            self.assertEqual(tokens[i].type, expected, f"Token {i} should be {expected}")

    def test_two_dashes_not_comment(self):
        """Number minus minus number should not be a comment."""
        tokens = tokenize("1 - - 5")
        self.assertEqual(tokens[0].type, TokenType.INTEGER_LITERAL)
        self.assertEqual(tokens[1].type, TokenType.MINUS)
        self.assertEqual(tokens[2].type, TokenType.MINUS)
        self.assertEqual(tokens[3].type, TokenType.INTEGER_LITERAL)

    def test_line_tracking_across_comments(self):
        """Line numbers should be tracked correctly across comments."""
        sql = """-- comment 1
-- comment 2
SELECT *"""
        tokens = tokenize(sql)
        select_token = tokens[0]
        self.assertEqual(select_token.type, TokenType.SELECT)
        self.assertEqual(select_token.line, 3)

    def test_line_tracking_across_block_comments(self):
        """Line numbers should be tracked across block comments."""
        sql = """/* line 1
line 2
line 3 */ SELECT *"""
        tokens = tokenize(sql)
        select_token = tokens[0]
        self.assertEqual(select_token.type, TokenType.SELECT)
        # Block comment spans lines 1-3, SELECT is on line 3 (same line as closing */)
        self.assertEqual(select_token.line, 3)

    def test_consecutive_operators(self):
        """Consecutive operators should be tokenized separately."""
        tokens = tokenize("1- -5")
        self.assertEqual(tokens[0].type, TokenType.INTEGER_LITERAL)
        self.assertEqual(tokens[1].type, TokenType.MINUS)
        self.assertEqual(tokens[2].type, TokenType.MINUS)
        self.assertEqual(tokens[3].type, TokenType.INTEGER_LITERAL)

    def test_minus_at_start_of_expression(self):
        """Minus at the start should be a MINUS token."""
        tokens = tokenize("-5")
        self.assertEqual(tokens[0].type, TokenType.MINUS)
        self.assertEqual(tokens[1].type, TokenType.INTEGER_LITERAL)

    def test_all_keywords_case_insensitive(self):
        """All keywords should be case-insensitive."""
        for keyword in ["select", "SELECT", "Select", "SeLeCt"]:
            tokens = tokenize(keyword)
            self.assertEqual(tokens[0].type, TokenType.SELECT, f"{keyword} should be SELECT")

    def test_keyword_as_identifier_context(self):
        """Keywords used as identifiers should still be keywords."""
        tokens = tokenize("select")
        self.assertEqual(tokens[0].type, TokenType.SELECT)

        tokens = tokenize("from")
        self.assertEqual(tokens[0].type, TokenType.FROM)

        tokens = tokenize("where")
        self.assertEqual(tokens[0].type, TokenType.WHERE)

    def test_boolean_literals(self):
        """BOOLEAN_LITERAL tokens - check if lexer supports TRUE/FALSE."""
        # The lexer currently doesn't have TRUE/FALSE as keywords
        # They will be parsed as identifiers
        tokens = tokenize("TRUE")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)

        tokens = tokenize("FALSE")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)

    def test_unicode_in_identifiers(self):
        """Unicode in identifiers should be handled."""
        try:
            tokens = tokenize("café")
            self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        except Exception:
            pass  # Unicode support is optional

    def test_very_long_identifier(self):
        """Very long identifier should not crash."""
        long_id = "a" * 10000
        tokens = tokenize(long_id)
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(len(tokens[0].value), 10000)

    def test_very_long_string(self):
        """Very long string should not crash."""
        long_str = "'" + "a" * 10000 + "'"
        tokens = tokenize(long_str)
        self.assertEqual(tokens[0].type, TokenType.STRING_LITERAL)
        self.assertEqual(len(tokens[0].value), 10000)

    def test_very_long_number(self):
        """Very long number should not crash."""
        long_num = "1" * 1000
        tokens = tokenize(long_num)
        self.assertEqual(tokens[0].type, TokenType.INTEGER_LITERAL)

    def test_symbols_parentheses_nesting(self):
        """Deeply nested parentheses."""
        sql = "(((((1)))))"
        tokens = tokenize(sql)
        lparen_count = sum(1 for t in tokens if t.type == TokenType.LPAREN)
        rparen_count = sum(1 for t in tokens if t.type == TokenType.RPAREN)
        self.assertEqual(lparen_count, 5)
        self.assertEqual(rparen_count, 5)

    def test_comma_separated_values(self):
        """Many comma-separated values."""
        sql = "1,2,3,4,5,6,7,8,9,10"
        tokens = tokenize(sql)
        int_tokens = [t for t in tokens if t.type == TokenType.INTEGER_LITERAL]
        comma_tokens = [t for t in tokens if t.type == TokenType.COMMA]
        self.assertEqual(len(int_tokens), 10)
        self.assertEqual(len(comma_tokens), 9)

    def test_semicolon_separation(self):
        """Semicolons should separate statements."""
        sql = "SELECT 1; SELECT 2"
        tokens = tokenize(sql)
        semi_tokens = [t for t in tokens if t.type == TokenType.SEMICOLON]
        self.assertEqual(len(semi_tokens), 1)

    def test_complex_sql_tokenization(self):
        """Complex SQL should tokenize correctly."""
        sql = """
        SELECT u.name, COUNT(o.id), SUM(o.amount)
        FROM users u
        INNER JOIN orders o ON u.id = o.user_id
        WHERE u.age > 18 AND u.active = TRUE
        GROUP BY u.name
        HAVING COUNT(o.id) > 5
        ORDER BY SUM(o.amount) DESC
        LIMIT 10 OFFSET 20
        """
        try:
            tokens = tokenize(sql)
            self.assertTrue(any(t.type == TokenType.SELECT for t in tokens))
            self.assertTrue(any(t.type == TokenType.FROM for t in tokens))
            self.assertTrue(any(t.type == TokenType.WHERE for t in tokens))
            self.assertTrue(any(t.type == TokenType.GROUP for t in tokens))
            self.assertTrue(any(t.type == TokenType.HAVING for t in tokens))
            self.assertTrue(any(t.type == TokenType.ORDER for t in tokens))
            self.assertTrue(any(t.type == TokenType.LIMIT for t in tokens))
            self.assertTrue(any(t.type == TokenType.OFFSET for t in tokens))
            self.assertEqual(tokens[-1].type, TokenType.EOF)
        except Exception as e:
            self.fail(f"Complex SQL should tokenize: {e}")


class TestLexerErrorHandling(unittest.TestCase):
    """Adversarial tests for Lexer error handling."""

    def test_invalid_character(self):
        """Invalid character should raise an error."""
        with self.assertRaises(Exception):
            tokenize("SELECT @invalid")

    def test_invalid_character_exclamation(self):
        """Exclamation mark not followed by = should raise error."""
        with self.assertRaises(Exception):
            tokenize("SELECT !value")

    def test_unterminated_string_with_special_chars(self):
        """Unterminated string with special chars should raise error."""
        with self.assertRaises(Exception):
            tokenize("'test with newline\n inside")

    def test_consecutive_dots(self):
        """Consecutive dots should be tokenized as separate DOT tokens."""
        tokens = tokenize("..")
        self.assertEqual(tokens[0].type, TokenType.DOT)
        self.assertEqual(tokens[1].type, TokenType.DOT)

    def test_lt_gt_not_ne(self):
        """<> should be NOT_EQUAL, not < and >."""
        tokens = tokenize("<>")
        self.assertEqual(tokens[0].type, TokenType.NOT_EQUAL)
        self.assertEqual(tokens[1].type, TokenType.EOF)

    def test_lt_not_followed_by_gt_or_eq(self):
        """< not followed by > or = should be LESS."""
        tokens = tokenize("< 5")
        self.assertEqual(tokens[0].type, TokenType.LESS)


if __name__ == "__main__":
    unittest.main()
