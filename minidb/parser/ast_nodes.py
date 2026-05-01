"""AST Node Definitions for SQL statements."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class DataType(Enum):
    """Supported data types."""

    INT = "INT"
    FLOAT = "FLOAT"
    TEXT = "TEXT"
    BOOL = "BOOL"


class SetQuantifier(Enum):
    """Quantifiers for SET operations."""

    UNION = "UNION"
    INTERSECT = "INTERSECT"
    EXCEPT = "EXCEPT"


class Distinctiveness(Enum):
    """DISTINCT or ALL for SELECT and set operations."""

    DISTINCT = "DISTINCT"
    ALL = "ALL"


class SortOrder(Enum):
    """Sort order for ORDER BY."""

    ASC = "ASC"
    DESC = "DESC"


class JoinType(Enum):
    """Type of JOIN."""

    INNER = "INNER"


class JoinRestricter(Enum):
    """Restrictor for JOIN (ON, USING, CROSS)."""

    ON = "ON"
    USING = "USING"
    CROSS = "CROSS"


@dataclass
class ColumnDef:
    """Column definition in CREATE TABLE."""

    name: str
    data_type: DataType
    is_primary_key: bool = False


@dataclass
class AstNode:
    """Base class for all AST nodes."""

    pass


@dataclass
class CreateTable(AstNode):
    """CREATE TABLE statement."""

    table_name: str
    columns: list[ColumnDef]
    primary_key: list[str] = field(default_factory=list)


@dataclass
class DropTable(AstNode):
    """DROP TABLE statement."""

    table_name: str


@dataclass
class CreateIndex(AstNode):
    """CREATE INDEX statement."""

    index_name: str
    table_name: str
    column_name: str


@dataclass
class Insert(AstNode):
    """INSERT INTO statement."""

    table_name: str
    columns: list[str]
    rows: list[list[Expr]]


@dataclass
class Delete(AstNode):
    """DELETE FROM statement."""

    table_name: str
    where: Expr | None = None


@dataclass
class Update(AstNode):
    """UPDATE statement."""

    table_name: str
    assignments: list[tuple[str, Expr]]
    where: Expr | None = None


@dataclass
class SelectItem:
    """A single item in the SELECT clause."""

    expr: Expr
    alias: str | None = None


@dataclass
class Select(AstNode):
    """SELECT statement."""

    select_items: list[SelectItem]
    from_table: TableRef | None = None
    where: Expr | None = None
    group_by: list[Expr] | None = None
    having: Expr | None = None
    order_by: list[tuple[Expr, SortOrder]] | None = None
    limit: int | None = None
    offset: int | None = None
    distinct: bool = False


@dataclass
class TableRef:
    """Reference to a table, possibly with joins."""

    name: str
    alias: str | None = None
    join: Join | None = None


@dataclass
class Join:
    """JOIN clause."""

    join_type: JoinType
    left: TableRef
    right: TableRef
    restrictor: JoinRestricter
    conditions: list[Expr] = field(default_factory=list)
    using_columns: list[str] = field(default_factory=list)


@dataclass
class LoadDatabase(AstNode):
    """LOAD DATABASE statement."""

    path: str


@dataclass
class SaveDatabase(AstNode):
    """SAVE DATABASE statement."""

    path: str


# Expression types
class Expr(AstNode):
    """Base class for all expressions."""

    pass


@dataclass
class Literal(Expr):
    """Literal value."""

    value: object


@dataclass
class Identifier(Expr):
    """Column or table identifier."""

    name: str
    table: str | None = None


@dataclass
class BinaryOp(Expr):
    """Binary operator expression."""

    left: Expr
    op: str
    right: Expr


@dataclass
class UnaryOp(Expr):
    """Unary operator expression."""

    op: str
    operand: Expr


@dataclass
class FunctionCall(Expr):
    """Function call expression."""

    name: str
    args: list[Expr]
    distinct: bool = False


@dataclass
class Star(Expr):
    """Star (*) expression for SELECT * or COUNT(*)."""

    pass


@dataclass
class InList(Expr):
    """IN (value1, value2, ...) expression."""

    left: Expr
    values: list[Expr]
    negated: bool = False


@dataclass
class InSubquery(Expr):
    """IN (SELECT ...) expression."""

    left: Expr
    subquery: Select
    negated: bool = False


@dataclass
class Between(Expr):
    """BETWEEN value1 AND value2 expression."""

    left: Expr
    low: Expr
    high: Expr
    negated: bool = False


@dataclass
class Like(Expr):
    """LIKE pattern expression."""

    left: Expr
    pattern: Expr
    negated: bool = False


@dataclass
class IsNull(Expr):
    """IS [NOT] NULL expression."""

    left: Expr
    negated: bool = False


@dataclass
class Exists(Expr):
    """EXISTS (SELECT ...) expression."""

    subquery: Select
    negated: bool = False


@dataclass
class Subquery(Expr):
    """Subquery expression."""

    query: Select


@dataclass
class Case(Expr):
    """CASE expression."""

    operand: Expr | None
    whens: list[tuple[Expr, Expr]]
    else_result: Expr | None


@dataclass
class Cast(Expr):
    """CAST expression."""

    expr: Expr
    data_type: DataType
