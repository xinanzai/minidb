"""SQL Parser (Recursive Descent) - Converts tokens into AST nodes."""

from __future__ import annotations

from minidb.errors import ParserError
from minidb.parser.ast_nodes import (
    AstNode,
    Between,
    BinaryOp,
    Case,
    Cast,
    ColumnDef,
    CreateIndex,
    CreateTable,
    DataType,
    Delete,
    Distinctiveness,
    DropTable,
    Exists,
    Expr,
    FunctionCall,
    InList,
    InSubquery,
    Insert,
    IsNull,
    Join,
    JoinRestricter,
    JoinType,
    Like,
    Literal,
    LoadDatabase,
    Select,
    SelectItem,
    SortOrder,
    Star,
    Subquery,
    TableRef,
    UnaryOp,
    Update,
    Identifier,
)
from minidb.parser.lexer import Token, TokenType


TYPE_MAP: dict[TokenType, DataType] = {
    TokenType.INT: DataType.INT,
    TokenType.INTEGER: DataType.INT,
    TokenType.FLOAT: DataType.FLOAT,
    TokenType.TEXT: DataType.TEXT,
    TokenType.BOOL: DataType.BOOL,
    TokenType.BOOLEAN: DataType.BOOL,
}


class Parser:
    """Recursive descent parser for SQL.

    Parses a list of tokens into an AST.
    """

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos: int = 0

    def _current(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def _peek(self) -> TokenType:
        return self._current().type

    def _advance(self) -> Token:
        token = self._current()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return token

    def _expect(self, token_type: TokenType) -> Token:
        token = self._current()
        if token.type != token_type:
            raise ParserError(
                f"Expected {token_type.name}, got {token.type.name} "
                f"at line {token.line}, column {token.column}"
            )
        return self._advance()

    def _match(self, *token_types: TokenType) -> Token | None:
        if self._peek() in token_types:
            return self._advance()
        return None

    def _match_one_of(self, token_types: set[TokenType]) -> Token | None:
        if self._peek() in token_types:
            return self._advance()
        return None

    def _parse(self) -> list[AstNode]:
        nodes: list[AstNode] = []
        while self._peek() != TokenType.EOF:
            node = self._parse_statement()
            nodes.append(node)
            self._match(TokenType.SEMICOLON)
        return nodes

    def _parse_statement(self) -> AstNode:
        if self._match(TokenType.CREATE):
            return self._parse_create()
        elif self._match(TokenType.DROP):
            return self._parse_drop()
        elif self._match(TokenType.INSERT):
            return self._parse_insert()
        elif self._match(TokenType.DELETE):
            return self._parse_delete()
        elif self._match(TokenType.UPDATE):
            return self._parse_update()
        elif self._match(TokenType.SELECT):
            return self._parse_select()
        elif self._match(TokenType.LOAD):
            return self._parse_load()
        elif self._peek() == TokenType.SELECT:
            return self._parse_select()
        else:
            token = self._current()
            raise ParserError(
                f"Unexpected token {token.type.name} ({token.value!r}) "
                f"at line {token.line}, column {token.column}"
            )

    # ─── CREATE ────────────────────────────────────────────────

    def _parse_create(self) -> AstNode:
        if self._match(TokenType.TABLE):
            return self._parse_create_table()
        elif self._match(TokenType.INDEX):
            return self._parse_create_index()
        else:
            token = self._current()
            raise ParserError(
                f"Expected TABLE or INDEX after CREATE at line {token.line}, column {token.column}"
            )

    def _parse_create_table(self) -> CreateTable:
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.LPAREN)

        columns: list[ColumnDef] = []
        primary_key_cols: list[str] = []

        while True:
            if self._peek() == TokenType.PRIMARY:
                self._advance()
                self._expect(TokenType.KEY)
                self._expect(TokenType.LPAREN)
                primary_key_cols.append(self._expect(TokenType.IDENTIFIER).value)
                while self._match(TokenType.COMMA):
                    primary_key_cols.append(self._expect(TokenType.IDENTIFIER).value)
                self._expect(TokenType.RPAREN)
            elif self._peek() == TokenType.IDENTIFIER:
                col_name = self._advance().value
                if self._peek() in TYPE_MAP:
                    col_type = TYPE_MAP[self._peek()]
                    self._advance()
                    is_pk = False
                    if self._match(TokenType.PRIMARY):
                        self._expect(TokenType.KEY)
                        is_pk = True
                        primary_key_cols.append(col_name)
                    columns.append(ColumnDef(col_name, col_type, is_pk))
                else:
                    raise ParserError(f"Expected data type after column name '{col_name}'")
            else:
                token = self._current()
                raise ParserError(
                    f"Expected column definition or PRIMARY KEY at line {token.line}"
                )

            if not self._match(TokenType.COMMA):
                break

        self._expect(TokenType.RPAREN)

        for col in columns:
            if col.name in primary_key_cols and not col.is_primary_key:
                col.is_primary_key = True

        return CreateTable(name, columns, primary_key_cols)

    def _parse_create_index(self) -> CreateIndex:
        if self._match(TokenType.IF):
            self._expect(TokenType.NOT)
            self._expect(TokenType.EXISTS)

        index_name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.ON)
        table_name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.LPAREN)
        column_name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.RPAREN)

        return CreateIndex(index_name, table_name, column_name)

    # ─── DROP ──────────────────────────────────────────────────

    def _parse_drop(self) -> DropTable:
        self._expect(TokenType.TABLE)
        if self._match(TokenType.IF):
            self._expect(TokenType.EXISTS)
        name = self._expect(TokenType.IDENTIFIER).value
        return DropTable(name)

    # ─── INSERT ────────────────────────────────────────────────

    def _parse_insert(self) -> Insert:
        self._expect(TokenType.INTO)
        table_name = self._expect(TokenType.IDENTIFIER).value

        columns: list[str] = []
        if self._match(TokenType.LPAREN):
            columns.append(self._expect(TokenType.IDENTIFIER).value)
            while self._match(TokenType.COMMA):
                columns.append(self._expect(TokenType.IDENTIFIER).value)
            self._expect(TokenType.RPAREN)

        self._expect(TokenType.VALUES)
        rows: list[list[Expr]] = []
        rows.append(self._parse_row_values())
        while self._match(TokenType.COMMA):
            rows.append(self._parse_row_values())

        return Insert(table_name, columns, rows)

    def _parse_row_values(self) -> list[Expr]:
        self._expect(TokenType.LPAREN)
        values: list[Expr] = [self._parse_expression()]
        while self._match(TokenType.COMMA):
            values.append(self._parse_expression())
        self._expect(TokenType.RPAREN)
        return values

    # ─── DELETE ────────────────────────────────────────────────

    def _parse_delete(self) -> Delete:
        self._expect(TokenType.FROM)
        table_name = self._expect(TokenType.IDENTIFIER).value
        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_expression()
        return Delete(table_name, where)

    # ─── UPDATE ────────────────────────────────────────────────

    def _parse_update(self) -> Update:
        table_name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.SET)

        assignments: list[tuple[str, Expr]] = []
        col = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.EQUAL)
        val = self._parse_expression()
        assignments.append((col, val))

        while self._match(TokenType.COMMA):
            col = self._expect(TokenType.IDENTIFIER).value
            self._expect(TokenType.EQUAL)
            val = self._parse_expression()
            assignments.append((col, val))

        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_expression()

        return Update(table_name, assignments, where)

    # ─── SELECT ────────────────────────────────────────────────

    def _parse_select(self) -> Select:
        distinct = False
        if self._match(TokenType.DISTINCT):
            distinct = True
        elif self._match(TokenType.ALL):
            distinct = False

        select_items = self._parse_select_items()
        from_table = None
        if self._match(TokenType.FROM):
            from_table = self._parse_table_ref()

        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_expression()

        group_by = None
        if self._match(TokenType.GROUP):
            self._expect(TokenType.BY)
            group_by = [self._parse_expression()]
            while self._match(TokenType.COMMA):
                group_by.append(self._parse_expression())

        having = None
        if self._match(TokenType.HAVING):
            having = self._parse_expression()

        order_by = None
        if self._match(TokenType.ORDER):
            self._expect(TokenType.BY)
            order_by = []
            expr = self._parse_expression()
            if self._match(TokenType.ASC):
                order_by.append((expr, SortOrder.ASC))
            elif self._match(TokenType.DESC):
                order_by.append((expr, SortOrder.DESC))
            else:
                order_by.append((expr, SortOrder.ASC))
            while self._match(TokenType.COMMA):
                expr = self._parse_expression()
                if self._match(TokenType.ASC):
                    order_by.append((expr, SortOrder.ASC))
                elif self._match(TokenType.DESC):
                    order_by.append((expr, SortOrder.DESC))
                else:
                    order_by.append((expr, SortOrder.ASC))

        limit = None
        if self._match(TokenType.LIMIT):
            token = self._expect(TokenType.INTEGER_LITERAL)
            limit = int(token.value)

        offset = None
        if self._match(TokenType.OFFSET):
            token = self._expect(TokenType.INTEGER_LITERAL)
            offset = int(token.value)

        return Select(
            select_items=select_items,
            from_table=from_table,
            where=where,
            group_by=group_by,
            having=having,
            order_by=order_by,
            limit=limit,
            offset=offset,
            distinct=distinct,
        )

    def _parse_select_items(self) -> list[SelectItem]:
        items: list[SelectItem] = []

        if self._match(TokenType.STAR):
            items.append(SelectItem(Star(), None))
            return items

        # First select item
        expr = self._parse_expression()
        alias = None
        if self._match(TokenType.AS):
            alias = self._expect(TokenType.IDENTIFIER).value
        elif self._peek() == TokenType.IDENTIFIER and not self._is_keyword():
            alias = self._advance().value
        items.append(SelectItem(expr, alias))

        # Remaining select items (comma-separated)
        while self._match(TokenType.COMMA):
            if self._match(TokenType.STAR):
                items.append(SelectItem(Star(), None))
            else:
                expr = self._parse_expression()
                alias = None
                if self._match(TokenType.AS):
                    alias = self._expect(TokenType.IDENTIFIER).value
                elif self._peek() == TokenType.IDENTIFIER and not self._is_keyword():
                    alias = self._advance().value
                items.append(SelectItem(expr, alias))

        return items

    def _is_keyword(self) -> bool:
        return self._peek() in {
            TokenType.WHERE,
            TokenType.FROM,
            TokenType.ORDER,
            TokenType.GROUP,
            TokenType.HAVING,
            TokenType.LIMIT,
            TokenType.OFFSET,
            TokenType.ON,
            TokenType.JOIN,
            TokenType.INNER,
            TokenType.AND,
            TokenType.OR,
            TokenType.NOT,
        }

    # ─── FROM / JOIN ───────────────────────────────────────────

    def _parse_table_ref(self) -> TableRef:
        name = self._expect(TokenType.IDENTIFIER).value
        alias = None
        if self._match(TokenType.AS):
            alias = self._expect(TokenType.IDENTIFIER).value
        elif self._peek() == TokenType.IDENTIFIER and not self._is_join_keyword():
            alias = self._advance().value

        table_ref = TableRef(name, alias)

        while self._peek() in (TokenType.JOIN, TokenType.INNER):
            join_type = JoinType.INNER
            if self._match(TokenType.INNER):
                join_type = JoinType.INNER
            self._expect(TokenType.JOIN)

            right_name = self._expect(TokenType.IDENTIFIER).value
            right_alias = None
            if self._match(TokenType.AS):
                right_alias = self._expect(TokenType.IDENTIFIER).value
            elif self._peek() == TokenType.IDENTIFIER and not self._is_join_keyword():
                right_alias = self._advance().value

            right_ref = TableRef(right_name, right_alias)

            if self._match(TokenType.ON):
                conditions = [self._parse_expression()]
                while self._match(TokenType.AND):
                    conditions.append(self._parse_expression())
                table_ref = TableRef(
                    table_ref.name,
                    table_ref.alias,
                    Join(
                        join_type,
                        table_ref,
                        right_ref,
                        JoinRestricter.ON,
                        conditions,
                    ),
                )
            elif self._match(TokenType.USING):
                self._expect(TokenType.LPAREN)
                using_cols = [self._expect(TokenType.IDENTIFIER).value]
                while self._match(TokenType.COMMA):
                    using_cols.append(self._expect(TokenType.IDENTIFIER).value)
                self._expect(TokenType.RPAREN)
                table_ref = TableRef(
                    table_ref.name,
                    table_ref.alias,
                    Join(
                        join_type,
                        table_ref,
                        right_ref,
                        JoinRestricter.USING,
                        using_columns=using_cols,
                    ),
                )
            else:
                table_ref = TableRef(
                    table_ref.name,
                    table_ref.alias,
                    Join(
                        JoinType.INNER,
                        table_ref,
                        right_ref,
                        JoinRestricter.CROSS,
                    ),
                )

        return table_ref

    def _is_join_keyword(self) -> bool:
        return self._peek() in {
            TokenType.JOIN,
            TokenType.INNER,
            TokenType.ON,
            TokenType.USING,
            TokenType.CROSS,
            TokenType.WHERE,
            TokenType.GROUP,
            TokenType.ORDER,
            TokenType.HAVING,
            TokenType.LIMIT,
        }

    # ─── LOAD / SAVE ───────────────────────────────────────────

    def _parse_load(self) -> LoadDatabase:
        self._expect(TokenType.DATABASE)
        if self._peek() == TokenType.STRING_LITERAL:
            path = self._advance().value
        else:
            path = self._expect(TokenType.IDENTIFIER).value
        return LoadDatabase(path)

    # ─── Expressions (precedence climbing) ─────────────────────

    def _parse_expression(self) -> Expr:
        return self._parse_or()

    def _parse_or(self) -> Expr:
        left = self._parse_and()
        while self._match(TokenType.OR):
            right = self._parse_and()
            left = BinaryOp(left, "OR", right)
        return left

    def _parse_and(self) -> Expr:
        left = self._parse_not()
        while self._match(TokenType.AND):
            right = self._parse_not()
            left = BinaryOp(left, "AND", right)
        return left

    def _parse_not(self) -> Expr:
        if self._match(TokenType.NOT):
            operand = self._parse_not()
            return UnaryOp("NOT", operand)
        return self._parse_comparison()

    def _parse_comparison(self) -> Expr:
        left = self._parse_addition()

        if self._match(TokenType.LIKE):
            pattern = self._parse_addition()
            return Like(left, pattern, False)
        elif self._match(TokenType.NOT):
            if self._match(TokenType.LIKE):
                pattern = self._parse_addition()
                return Like(left, pattern, True)
            elif self._match(TokenType.BETWEEN):
                low = self._parse_addition()
                self._expect(TokenType.AND)
                high = self._parse_addition()
                return Between(left, low, high, True)
            elif self._match(TokenType.IN):
                if self._match(TokenType.LPAREN):
                    if self._match(TokenType.SELECT):
                        subquery = self._parse_select()
                        self._expect(TokenType.RPAREN)
                        return InSubquery(left, subquery, True)
                    # Must be back at start of value list - parse it
                    values = [self._parse_expression()]
                    while self._match(TokenType.COMMA):
                        values.append(self._parse_expression())
                    self._expect(TokenType.RPAREN)
                    return InList(left, values, True)
            elif self._match(TokenType.IS):
                self._expect(TokenType.NOT)
                self._expect(TokenType.NULL)
                return IsNull(left, True)
            else:
                token = self._current()
                raise ParserError(f"Unexpected token after NOT at line {token.line}")
        elif self._match(TokenType.BETWEEN):
            low = self._parse_addition()
            self._expect(TokenType.AND)
            high = self._parse_addition()
            return Between(left, low, high, False)
        elif self._match(TokenType.NOT):
            if self._match(TokenType.BETWEEN):
                low = self._parse_addition()
                self._expect(TokenType.AND)
                high = self._parse_addition()
                return Between(left, low, high, True)
        elif self._match(TokenType.IS):
            negated = False
            if self._match(TokenType.NOT):
                negated = True
            self._expect(TokenType.NULL)
            return IsNull(left, negated)
        elif self._match(TokenType.IN):
            if self._match(TokenType.LPAREN):
                if self._match(TokenType.SELECT):
                    subquery = self._parse_select()
                    self._expect(TokenType.RPAREN)
                    return InSubquery(left, subquery, False)
                # Regular value list
                values = [self._parse_expression()]
                while self._match(TokenType.COMMA):
                    values.append(self._parse_expression())
                self._expect(TokenType.RPAREN)
                return InList(left, values, False)
        elif self._match(TokenType.EQUAL):
            right = self._parse_addition()
            return BinaryOp(left, "=", right)
        elif self._match(TokenType.NOT_EQUAL):
            right = self._parse_addition()
            return BinaryOp(left, "!=", right)
        elif self._match(TokenType.LESS):
            right = self._parse_addition()
            return BinaryOp(left, "<", right)
        elif self._match(TokenType.LESS_EQUAL):
            right = self._parse_addition()
            return BinaryOp(left, "<=", right)
        elif self._match(TokenType.GREATER):
            right = self._parse_addition()
            return BinaryOp(left, ">", right)
        elif self._match(TokenType.GREATER_EQUAL):
            right = self._parse_addition()
            return BinaryOp(left, ">=", right)

        return left

    def _parse_addition(self) -> Expr:
        left = self._parse_multiplication()
        while self._peek() in (TokenType.PLUS, TokenType.MINUS):
            op = self._advance().value
            right = self._parse_multiplication()
            left = BinaryOp(left, op, right)
        return left

    def _parse_multiplication(self) -> Expr:
        left = self._parse_primary()
        while self._peek() in (TokenType.STAR, TokenType.SLASH):
            op = self._advance().value
            right = self._parse_primary()
            left = BinaryOp(left, op, right)
        return left

    def _parse_primary(self) -> Expr:
        token = self._current()

        # Handle unary minus
        if token.type == TokenType.MINUS:
            self._advance()
            operand = self._parse_primary()
            return UnaryOp("-", operand)

        if token.type == TokenType.INTEGER_LITERAL:
            self._advance()
            return Literal(int(token.value))

        if token.type == TokenType.FLOAT_LITERAL:
            self._advance()
            return Literal(float(token.value))

        if token.type == TokenType.STRING_LITERAL:
            self._advance()
            return Literal(token.value)

        if token.type == TokenType.BOOLEAN_LITERAL:
            self._advance()
            return Literal(token.value.upper() == "TRUE")

        if token.type == TokenType.NULL:
            self._advance()
            return Literal(None)

        if token.type == TokenType.STAR:
            self._advance()
            return Star()

        if token.type == TokenType.LPAREN:
            self._advance()
            if self._match(TokenType.SELECT):
                query = self._parse_select()
                self._expect(TokenType.RPAREN)
                return Subquery(query)
            expr = self._parse_expression()
            self._expect(TokenType.RPAREN)
            return expr

        if token.type == TokenType.EXISTS:
            self._advance()
            negated = False
            if self._match(TokenType.NOT):
                negated = True
            self._expect(TokenType.LPAREN)
            self._expect(TokenType.SELECT)
            subquery = self._parse_select()
            self._expect(TokenType.RPAREN)
            return Exists(subquery, negated)

        if token.type == TokenType.IDENTIFIER:
            name = self._advance().value

            if self._match(TokenType.LPAREN):
                if self._match(TokenType.STAR) and not self._match(TokenType.COMMA):
                    self._expect(TokenType.RPAREN)
                    return FunctionCall(name, [Star()])

                distinct = False
                if self._match(TokenType.DISTINCT):
                    distinct = True

                args = [self._parse_expression()]
                while self._match(TokenType.COMMA):
                    args.append(self._parse_expression())
                self._expect(TokenType.RPAREN)
                return FunctionCall(name, args, distinct)

            if self._match(TokenType.DOT):
                col = self._expect(TokenType.IDENTIFIER).value
                return Identifier(col, name)

            return Identifier(name)

        raise ParserError(
            f"Unexpected token {token.type.name} ({token.value!r}) "
            f"at line {token.line}, column {token.column}"
        )


def parse(tokens: list[Token]) -> list[AstNode]:
    """Convenience function to parse tokens into AST nodes."""
    return Parser(tokens)._parse()
