"""SQL Lexer (Tokenizer) - Breaks SQL strings into tokens."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterator


class TokenType(Enum):
    """All token types recognized by the lexer."""

    # Keywords
    SELECT = "SELECT"
    FROM = "FROM"
    WHERE = "WHERE"
    INSERT = "INSERT"
    INTO = "INTO"
    VALUES = "VALUES"
    CREATE = "CREATE"
    TABLE = "TABLE"
    DROP = "DROP"
    DELETE = "DELETE"
    UPDATE = "UPDATE"
    SET = "SET"
    AND = "AND"
    OR = "OR"
    NOT = "NOT"
    IN = "IN"
    LIKE = "LIKE"
    IS = "IS"
    NULL = "NULL"
    PRIMARY = "PRIMARY"
    KEY = "KEY"
    INTEGER = "INTEGER"
    INT = "INT"
    FLOAT = "FLOAT"
    TEXT = "TEXT"
    BOOL = "BOOL"
    BOOLEAN = "BOOLEAN"
    ORDER = "ORDER"
    BY = "BY"
    ASC = "ASC"
    DESC = "DESC"
    LIMIT = "LIMIT"
    OFFSET = "OFFSET"
    COUNT = "COUNT"
    SUM = "SUM"
    AVG = "AVG"
    MIN = "MIN"
    MAX = "MAX"
    AS = "AS"
    INNER = "INNER"
    JOIN = "JOIN"
    ON = "ON"
    USING = "USING"
    CROSS = "CROSS"
    GROUP = "GROUP"
    HAVING = "HAVING"
    INDEX = "INDEX"
    DISTINCT = "DISTINCT"
    EXISTS = "EXISTS"
    BETWEEN = "BETWEEN"
    ALL = "ALL"
    IF = "IF"
    LOAD = "LOAD"
    DATABASE = "DATABASE"

    # Literals
    INTEGER_LITERAL = "INTEGER_LITERAL"
    FLOAT_LITERAL = "FLOAT_LITERAL"
    STRING_LITERAL = "STRING_LITERAL"
    BOOLEAN_LITERAL = "BOOLEAN_LITERAL"
    IDENTIFIER = "IDENTIFIER"
    STAR = "STAR"

    # Operators
    PLUS = "PLUS"
    MINUS = "MINUS"
    STAR_OP = "STAR_OP"
    SLASH = "SLASH"
    EQUAL = "EQUAL"
    NOT_EQUAL = "NOT_EQUAL"
    LESS = "LESS"
    GREATER = "GREATER"
    LESS_EQUAL = "LESS_EQUAL"
    GREATER_EQUAL = "GREATER_EQUAL"

    # Symbols
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COMMA = "COMMA"
    SEMICOLON = "SEMICOLON"
    DOT = "DOT"

    # Special
    EOF = "EOF"


KEYWORDS: dict[str, TokenType] = {
    "SELECT": TokenType.SELECT,
    "FROM": TokenType.FROM,
    "WHERE": TokenType.WHERE,
    "INSERT": TokenType.INSERT,
    "INTO": TokenType.INTO,
    "VALUES": TokenType.VALUES,
    "CREATE": TokenType.CREATE,
    "TABLE": TokenType.TABLE,
    "DROP": TokenType.DROP,
    "DELETE": TokenType.DELETE,
    "UPDATE": TokenType.UPDATE,
    "SET": TokenType.SET,
    "AND": TokenType.AND,
    "OR": TokenType.OR,
    "NOT": TokenType.NOT,
    "IN": TokenType.IN,
    "LIKE": TokenType.LIKE,
    "IS": TokenType.IS,
    "NULL": TokenType.NULL,
    "PRIMARY": TokenType.PRIMARY,
    "KEY": TokenType.KEY,
    "INTEGER": TokenType.INTEGER,
    "INT": TokenType.INTEGER,
    "FLOAT": TokenType.FLOAT,
    "TEXT": TokenType.TEXT,
    "BOOL": TokenType.BOOL,
    "BOOLEAN": TokenType.BOOLEAN,
    "ORDER": TokenType.ORDER,
    "BY": TokenType.BY,
    "ASC": TokenType.ASC,
    "DESC": TokenType.DESC,
    "LIMIT": TokenType.LIMIT,
    "OFFSET": TokenType.OFFSET,
    "AS": TokenType.AS,
    "INNER": TokenType.INNER,
    "JOIN": TokenType.JOIN,
    "ON": TokenType.ON,
    "USING": TokenType.USING,
    "CROSS": TokenType.CROSS,
    "GROUP": TokenType.GROUP,
    "HAVING": TokenType.HAVING,
    "INDEX": TokenType.INDEX,
    "DISTINCT": TokenType.DISTINCT,
    "EXISTS": TokenType.EXISTS,
    "BETWEEN": TokenType.BETWEEN,
    "ALL": TokenType.ALL,
    "IF": TokenType.IF,
    "LOAD": TokenType.LOAD,
    "DATABASE": TokenType.DATABASE,
}


@dataclass
class Token:
    """Represents a single token from the lexer."""

    type: TokenType
    value: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, line={self.line}, col={self.column})"


class Lexer:
    """SQL Lexical Analyzer.

    Converts a SQL string into a stream of tokens.
    """

    def __init__(self, sql: str) -> None:
        self.sql = sql
        self.pos: int = 0
        self.line: int = 1
        self.column: int = 1
        self.length: int = len(sql)

    def _peek(self) -> str | None:
        if self.pos < self.length:
            return self.sql[self.pos]
        return None

    def _advance(self) -> str:
        ch = self.sql[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _skip_whitespace(self) -> None:
        while self.pos < self.length and self.sql[self.pos].isspace():
            self._advance()

    def _skip_comment(self) -> None:
        if self.sql[self.pos : self.pos + 2] == "--":
            while self.pos < self.length and self.sql[self.pos] != "\n":
                self._advance()
        elif self.sql[self.pos : self.pos + 2] == "/*":
            self._advance()
            self._advance()
            while self.pos < self.length - 1 and self.sql[self.pos : self.pos + 2] != "*/":
                self._advance()
            if self.pos < self.length:
                self._advance()
                self._advance()

    def _read_number(self) -> Token:
        start_line = self.line
        start_col = self.column
        result = ""
        has_dot = False
        has_exponent = False

        while self.pos < self.length:
            ch = self.sql[self.pos]
            if ch.isdigit():
                result += self._advance()
            elif ch == "." and not has_dot and not has_exponent:
                has_dot = True
                result += self._advance()
            elif ch in ("e", "E") and not has_exponent:
                has_exponent = True
                result += self._advance()
                # Handle optional sign in exponent
                if self.pos < self.length and self.sql[self.pos] in ("+", "-"):
                    result += self._advance()
            else:
                break

        if has_dot or has_exponent:
            return Token(TokenType.FLOAT_LITERAL, result, start_line, start_col)
        return Token(TokenType.INTEGER_LITERAL, result, start_line, start_col)

    def _read_string(self) -> Token:
        start_line = self.line
        start_col = self.column
        self._advance()
        result = ""

        while self.pos < self.length:
            ch = self.sql[self.pos]
            if ch == "'" and self.pos + 1 < self.length and self.sql[self.pos + 1] == "'":
                result += "'"
                self._advance()
                self._advance()
            elif ch == "'":
                self._advance()
                return Token(TokenType.STRING_LITERAL, result, start_line, start_col)
            else:
                result += self._advance()

        raise self._error(f"Unterminated string literal at line {start_line}")

    def _read_identifier(self) -> Token:
        start_line = self.line
        start_col = self.column
        result = ""

        while self.pos < self.length and (self.sql[self.pos].isalnum() or self.sql[self.pos] == "_"):
            result += self._advance()

        upper = result.upper()
        if upper in KEYWORDS:
            return Token(KEYWORDS[upper], result, start_line, start_col)
        return Token(TokenType.IDENTIFIER, result, start_line, start_col)

    def _error(self, message: str) -> Exception:
        from minidb.errors import LexerError

        return LexerError(f"{message} at line {self.line}, column {self.column}")

    def tokenize(self) -> list[Token]:
        """Tokenize the input SQL string and return a list of tokens."""
        tokens: list[Token] = []

        while self.pos < self.length:
            self._skip_whitespace()
            if self.pos >= self.length:
                break

            ch = self.sql[self.pos]

            if ch == "-" and self.pos + 1 < self.length and self.sql[self.pos + 1] == "-":
                self._skip_comment()
                continue
            if ch == "/" and self.pos + 1 < self.length and self.sql[self.pos + 1] == "*":
                self._skip_comment()
                continue

            start_line = self.line
            start_col = self.column

            if ch.isdigit():
                tokens.append(self._read_number())
            elif ch == "'":
                tokens.append(self._read_string())
            elif ch.isalpha() or ch == "_":
                tokens.append(self._read_identifier())
            elif ch == "(":
                tokens.append(Token(TokenType.LPAREN, "(", start_line, start_col))
                self._advance()
            elif ch == ")":
                tokens.append(Token(TokenType.RPAREN, ")", start_line, start_col))
                self._advance()
            elif ch == ",":
                tokens.append(Token(TokenType.COMMA, ",", start_line, start_col))
                self._advance()
            elif ch == ";":
                tokens.append(Token(TokenType.SEMICOLON, ";", start_line, start_col))
                self._advance()
            elif ch == ".":
                tokens.append(Token(TokenType.DOT, ".", start_line, start_col))
                self._advance()
            elif ch == "*":
                tokens.append(Token(TokenType.STAR, "*", start_line, start_col))
                self._advance()
            elif ch == "+":
                tokens.append(Token(TokenType.PLUS, "+", start_line, start_col))
                self._advance()
            elif ch == "-":
                tokens.append(Token(TokenType.MINUS, "-", start_line, start_col))
                self._advance()
            elif ch == "/":
                tokens.append(Token(TokenType.SLASH, "/", start_line, start_col))
                self._advance()
            elif ch == "=":
                tokens.append(Token(TokenType.EQUAL, "=", start_line, start_col))
                self._advance()
            elif ch == "!" and self.pos + 1 < self.length and self.sql[self.pos + 1] == "=":
                tokens.append(Token(TokenType.NOT_EQUAL, "!=", start_line, start_col))
                self._advance()
                self._advance()
            elif ch == "<" and self.pos + 1 < self.length and self.sql[self.pos + 1] == ">":
                tokens.append(Token(TokenType.NOT_EQUAL, "<>", start_line, start_col))
                self._advance()
                self._advance()
            elif ch == "<":
                if self.pos + 1 < self.length and self.sql[self.pos + 1] == "=":
                    tokens.append(Token(TokenType.LESS_EQUAL, "<=", start_line, start_col))
                    self._advance()
                    self._advance()
                else:
                    tokens.append(Token(TokenType.LESS, "<", start_line, start_col))
                    self._advance()
            elif ch == ">" and self.pos + 1 < self.length and self.sql[self.pos + 1] == "=":
                tokens.append(Token(TokenType.GREATER_EQUAL, ">=", start_line, start_col))
                self._advance()
                self._advance()
            elif ch == ">":
                tokens.append(Token(TokenType.GREATER, ">", start_line, start_col))
                self._advance()
            else:
                raise self._error(f"Unexpected character: {ch!r}")

        tokens.append(Token(TokenType.EOF, "", self.line, self.column))
        return tokens

    def __iter__(self) -> Iterator[Token]:
        return iter(self.tokenize())


def tokenize(sql: str) -> list[Token]:
    """Convenience function to tokenize a SQL string."""
    return Lexer(sql).tokenize()
