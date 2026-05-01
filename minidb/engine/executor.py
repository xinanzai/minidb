"""Query Executor - Volcano-model iteration engine for SQL execution."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from typing import Iterator

from minidb.catalog.schema import SchemaManager
from minidb.engine.functions import get_aggregate_function
from minidb.engine.planner import (
    CreateIndexPlan,
    CreatePlan,
    DeletePlan,
    DropPlan,
    InsertPlan,
    LoadDatabasePlan,
    PlanNode,
    SelectPlan,
    UpdatePlan,
)
from minidb.errors import (
    ColumnNotFoundError,
    ConstraintViolationError,
    ExecutionError,
    TableNotFoundError,
    TypeMismatchError,
)
from minidb.parser.ast_nodes import (
    Between,
    BinaryOp,
    DataType,
    Exists,
    Expr,
    FunctionCall,
    Identifier,
    InList,
    InSubquery,
    IsNull,
    Join,
    JoinRestricter,
    Like,
    Literal,
    Select,
    SelectItem,
    SortOrder,
    Star,
    Subquery,
    TableRef,
    UnaryOp,
)
from minidb.parser.lexer import tokenize
from minidb.parser.parser import Parser
from minidb.storage.index import BTreeIndex
from minidb.storage.persistence import PersistenceManager
from minidb.storage.table import Row, Table, coerce_value


class Executor:
    """SQL Query Executor using Volcano iteration model.

    Each operator (Scan, Filter, Project, Join, Sort, Limit, GroupBy)
    is an iterator that produces rows one at a time.
    """

    def __init__(
        self,
        schema_manager: SchemaManager,
        tables: dict[str, Table],
        indexes: dict[str, BTreeIndex],
    ) -> None:
        self._schema_manager = schema_manager
        self._tables = tables
        self._indexes = indexes

    def execute(self, sql: str) -> QueryResult:
        """Execute a SQL statement.

        Args:
            sql: SQL statement string.

        Returns:
            QueryResult with execution results.
        """
        from minidb.engine.planner import Planner

        tokens = tokenize(sql)
        ast_nodes = Parser(tokens)._parse()

        results: list[QueryResult] = []
        for ast_node in ast_nodes:
            plan = Planner.plan(ast_node)
            result = self._execute_plan(plan)
            results.append(result)

        return results[0] if len(results) == 1 else results[-1]

    def _execute_plan(self, plan: PlanNode) -> QueryResult:
        """Execute a plan node.

        Args:
            plan: The plan node to execute.

        Returns:
            QueryResult with execution results.
        """
        if isinstance(plan, CreatePlan):
            return self._execute_create(plan)
        elif isinstance(plan, DropPlan):
            return self._execute_drop(plan)
        elif isinstance(plan, CreateIndexPlan):
            return self._execute_create_index(plan)
        elif isinstance(plan, InsertPlan):
            return self._execute_insert(plan)
        elif isinstance(plan, DeletePlan):
            return self._execute_delete(plan)
        elif isinstance(plan, UpdatePlan):
            return self._execute_update(plan)
        elif isinstance(plan, SelectPlan):
            return self._execute_select(plan)
        elif isinstance(plan, LoadDatabasePlan):
            return self._execute_load(plan)
        else:
            raise ExecutionError(f"Unsupported plan: {type(plan).__name__}")

    # ─── DDL Execution ─────────────────────────────────────────

    def _execute_create(self, plan: CreatePlan) -> QueryResult:
        """Execute CREATE TABLE."""
        ast = plan.ast
        self._schema_manager.create_table(ast.table_name, ast.columns, ast.primary_key)
        schema = self._schema_manager.get_schema(ast.table_name)
        self._tables[ast.table_name] = Table(schema)
        return QueryResult(rows_affected=0, columns=[], rows=[], message=f"Table '{ast.table_name}' created")

    def _execute_drop(self, plan: DropPlan) -> QueryResult:
        """Execute DROP TABLE."""
        name = plan.ast.table_name
        self._schema_manager.drop_table(name)
        del self._tables[name]
        # Remove indexes for this table
        to_remove = [n for n, idx in self._indexes.items() if idx.table_name == name]
        for n in to_remove:
            del self._indexes[n]
        return QueryResult(rows_affected=0, columns=[], rows=[], message=f"Table '{name}' dropped")

    def _execute_create_index(self, plan: CreateIndexPlan) -> QueryResult:
        """Execute CREATE INDEX."""
        ast = plan.ast
        if not self._schema_manager.table_exists(ast.table_name):
            raise TableNotFoundError(f"Table '{ast.table_name}' does not exist")

        schema = self._schema_manager.get_schema(ast.table_name)
        col_idx = schema.get_column_index(ast.column_name)

        index = BTreeIndex()
        index.name = ast.index_name
        index.table_name = ast.table_name
        index.column_name = ast.column_name

        table = self._tables[ast.table_name]
        for i, row in enumerate(table.scan()):
            key = row[col_idx]
            if key is not None:
                index.insert(key, i)

        self._indexes[ast.index_name] = index
        return QueryResult(
            rows_affected=0, columns=[], rows=[],
            message=f"Index '{ast.index_name}' created on {ast.table_name}({ast.column_name})"
        )

    # ─── DML Execution ─────────────────────────────────────────

    def _execute_insert(self, plan: InsertPlan) -> QueryResult:
        """Execute INSERT INTO."""
        ast = plan.ast
        if not self._schema_manager.table_exists(ast.table_name):
            raise TableNotFoundError(f"Table '{ast.table_name}' does not exist")

        schema = self._schema_manager.get_schema(ast.table_name)
        table = self._tables[ast.table_name]
        pk_col = schema.get_primary_key_column()
        pk_idx = schema.get_column_index(pk_col) if pk_col else None
        pk_col_info = schema.columns[pk_idx] if pk_idx is not None else None
        is_pk_int = pk_col_info is not None and pk_col_info.data_type == DataType.INT

        def _get_next_pk_value() -> int:
            max_val = 0
            for row in table.scan():
                v = row[pk_idx]
                if v is not None and isinstance(v, int):
                    if v > max_val:
                        max_val = v
            return max_val + 1

        count = 0
        for row_values in ast.rows:
            values: list[object | None] = [None] * len(schema.columns)

            if ast.columns:
                for expr, col_name in zip(row_values, ast.columns):
                    col_idx = schema.get_column_index(col_name)
                    val = self._eval_literal(expr)
                    values[col_idx] = coerce_value(val, schema.columns[col_idx].data_type)
            else:
                for i, expr in enumerate(row_values):
                    val = self._eval_literal(expr)
                    values[i] = coerce_value(val, schema.columns[i].data_type)

            if pk_idx is not None and is_pk_int and values[pk_idx] is None:
                values[pk_idx] = _get_next_pk_value()

            if pk_col and pk_idx is not None and values[pk_idx] is not None:
                for existing_row in table.scan():
                    if existing_row[pk_idx] == values[pk_idx]:
                        raise ConstraintViolationError(
                            f"Duplicate primary key value: {values[pk_idx]}"
                        )

            table.insert_values(values)

            for index in self._indexes.values():
                if index.column_name:
                    col_idx = schema.get_column_index(index.column_name)
                    key = values[col_idx]
                    if key is not None:
                        index.insert(key, table.row_count - 1)

            count += 1

        return QueryResult(rows_affected=count, columns=[], rows=[], message=f"{count} row(s) inserted")

    def _execute_delete(self, plan: DeletePlan) -> QueryResult:
        """Execute DELETE FROM."""
        ast = plan.ast
        if not self._schema_manager.table_exists(ast.table_name):
            raise TableNotFoundError(f"Table '{ast.table_name}' does not exist")

        table = self._tables[ast.table_name]

        if ast.where:
            predicate = self._make_predicate(ast.where, ast.table_name)
            count = table.delete(predicate)
        else:
            count = table.row_count
            table.clear()

        # Rebuild indexes
        self._rebuild_indexes(ast.table_name)

        return QueryResult(rows_affected=count, columns=[], rows=[], message=f"{count} row(s) deleted")

    def _execute_update(self, plan: UpdatePlan) -> QueryResult:
        """Execute UPDATE."""
        ast = plan.ast
        if not self._schema_manager.table_exists(ast.table_name):
            raise TableNotFoundError(f"Table '{ast.table_name}' does not exist")

        schema = self._schema_manager.get_schema(ast.table_name)
        table = self._tables[ast.table_name]

        if ast.where:
            predicate = self._make_predicate(ast.where, ast.table_name)
        else:
            predicate = lambda row: True

        count = 0
        for row in table.scan():
            if predicate(row):
                row_list = [row[i] for i in range(len(schema.columns))]
                for col_name, expr in ast.assignments:
                    col_idx = schema.get_column_index(col_name)
                    val = self._eval_expr(expr, row_list, ast.table_name)
                    row[col_idx] = coerce_value(val, schema.columns[col_idx].data_type)
                count += 1

        self._rebuild_indexes(ast.table_name)
        return QueryResult(rows_affected=count, columns=[], rows=[], message=f"{count} row(s) updated")

    def _rebuild_indexes(self, table_name: str) -> None:
        """Rebuild all indexes for a table after data modification."""
        schema = self._schema_manager.get_schema(table_name)
        table = self._tables[table_name]

        for index in self._indexes.values():
            if index.column_name:
                old_index: BTreeIndex = index
                old_index.clear()
                col_idx = schema.get_column_index(index.column_name)
                for i, row in enumerate(table.scan()):
                    key = row[col_idx]
                    if key is not None:
                        old_index.insert(key, i)

    # ─── SELECT Execution ──────────────────────────────────────

    def _execute_select(self, plan: SelectPlan) -> QueryResult:
        """Execute SELECT using Volcano iteration model."""
        ast = plan.ast

        # 1. Build column mapping for this query
        col_mapping = self._build_column_mapping(ast.from_table)

        # 2. Scan tables (with joins → combined full rows)
        full_rows = self._scan_tables(ast.from_table, col_mapping) if ast.from_table else [[]]

        # 3. Apply WHERE filter (on full rows)
        if ast.where:
            full_rows = [
                r for r in full_rows
                if self._eval_expr_with_mapping(ast.where, r, col_mapping)
            ]

        # 4. GROUP BY + aggregation (on full rows)
        if ast.group_by or self._has_aggregate(ast.select_items):
            full_rows, columns = self._execute_group_by(ast, full_rows, col_mapping)
            rows = full_rows
        else:
            # 5a. ORDER BY (on full rows, before projection)
            if ast.order_by:
                full_rows = self._execute_order_by(ast, full_rows, col_mapping)

            # 5b. Project (reduce to selected columns)
            rows, columns = self._execute_project(ast, full_rows, col_mapping)

        # 6. DISTINCT
        if ast.distinct:
            seen: set[tuple] = set()
            unique_rows = []
            for row in rows:
                key = tuple(row)
                if key not in seen:
                    seen.add(key)
                    unique_rows.append(row)
            rows = unique_rows

        # 7. LIMIT / OFFSET
        if ast.offset:
            rows = rows[ast.offset:]
        if ast.limit is not None:
            rows = rows[: ast.limit]

        return QueryResult(rows_affected=len(rows), columns=columns, rows=rows)

    def _build_column_mapping(
        self, table_ref: TableRef | None
    ) -> list[tuple[str, str]]:
        """Build list of (table_name, column_name) for all columns in order.

        Returns a flat list matching the column indices in scanned rows.
        """
        mapping: list[tuple[str, str]] = []
        if table_ref is None:
            return mapping
        self._build_mapping_recursive(table_ref, mapping)
        return mapping

    def _build_mapping_recursive(
        self, table_ref: TableRef, mapping: list[tuple[str, str]]
    ) -> None:
        """Recursively build column mapping including joins."""
        name = table_ref.name
        # Use alias if available, otherwise use actual table name
        mapping_name = table_ref.alias if table_ref.alias else name
        if self._schema_manager.table_exists(name):
            schema = self._schema_manager.get_schema(name)
            for col in schema.columns:
                mapping.append((mapping_name, col.name))
        if table_ref.join:
            self._build_mapping_recursive(table_ref.join.right, mapping)

    def _resolve_identifier_with_mapping(
        self,
        expr: Identifier,
        row: list[object | None],
        col_mapping: list[tuple[str, str]],
    ) -> object | None:
        """Resolve an identifier using column mapping."""
        name = expr.name
        table = expr.table

        # Try qualified lookup first
        if table:
            for i, (t, c) in enumerate(col_mapping):
                if t == table and c == name:
                    return row[i]
            # Try alias matching
            if self._schema_manager.table_exists(table):
                for i, (t, c) in enumerate(col_mapping):
                    if t == table and c == name:
                        return row[i]

        # Unqualified: try all columns
        for i, (t, c) in enumerate(col_mapping):
            if c == name:
                return row[i]

        return None

    def _scan_tables(
        self,
        table_ref: TableRef | None,
        col_mapping: list[tuple[str, str]],
    ) -> list[list[object | None]]:
        """Scan tables with joins. Returns list of combined rows."""
        if table_ref is None:
            return [[]]

        left_rows = self._scan_single_table(table_ref)

        if table_ref.join:
            return self._execute_join(table_ref.join, left_rows, col_mapping)

        return left_rows

    def _scan_single_table(self, table_ref: TableRef) -> list[list[object | None]]:
        """Scan a single table and return rows as lists."""
        name = table_ref.name
        if not self._schema_manager.table_exists(name):
            raise TableNotFoundError(f"Table '{name}' does not exist")

        table = self._tables[name]
        schema = self._schema_manager.get_schema(name)
        rows = []
        for row in table.scan():
            row_data = [row[i] for i in range(len(schema.columns))]
            rows.append(row_data)
        return rows

    def _execute_join(
        self,
        join: Join,
        left_rows: list[list[object | None]],
        col_mapping: list[tuple[str, str]],
    ) -> list[list[object | None]]:
        """Execute a JOIN operation using column mapping for condition evaluation."""
        right_rows = self._scan_single_table(join.right)

        # col_mapping already includes all tables (left + right + deeper joins)
        # since it was built from the full table_ref tree

        results = []
        for left_row in left_rows:
            for right_row in right_rows:
                combined = left_row + right_row
                if join.restrictor == JoinRestricter.CROSS:
                    results.append(combined)
                elif join.restrictor == JoinRestricter.ON:
                    if all(
                        self._eval_expr_with_mapping(cond, combined, col_mapping)
                        for cond in join.conditions
                    ):
                        results.append(combined)
                elif join.restrictor == JoinRestricter.USING:
                    # TODO: USING join support
                    results.append(combined)

        return results

    def _execute_project(
        self,
        ast: Select,
        rows: list[list[object | None]],
        col_mapping: list[tuple[str, str]],
    ) -> tuple[list[list[object | None]], list[str]]:
        """Execute projection (SELECT columns)."""
        # Check if it's SELECT *
        if len(ast.select_items) == 1 and isinstance(ast.select_items[0].expr, Star):
            columns = [c for (_, c) in col_mapping]
            return rows, columns

        columns: list[str] = []
        projected_rows: list[list[object | None]] = []

        for item in ast.select_items:
            if isinstance(item.expr, Star):
                continue
            col_name = self._get_column_name(item.expr, item.alias)
            columns.append(col_name)

        for row in rows:
            proj_row = []
            for item in ast.select_items:
                if isinstance(item.expr, Star):
                    continue
                val = self._eval_expr_with_mapping(item.expr, row, col_mapping)
                proj_row.append(val)
            projected_rows.append(proj_row)

        return projected_rows, columns

    def _execute_group_by(
        self,
        ast: Select,
        rows: list[list[object | None]],
        col_mapping: list[tuple[str, str]],
    ) -> tuple[list[list[object | None]], list[str]]:
        """Execute GROUP BY with aggregation."""
        if not ast.group_by:
            groups: dict[tuple, list[list[object | None]]] = {(None,): rows}
        else:
            groups = {}
            for row in rows:
                key_parts = []
                for expr in ast.group_by:
                    val = self._eval_expr_with_mapping(expr, row, col_mapping)
                    key_parts.append(val if val is not None else "__NULL__")
                key = tuple(key_parts)
                if key not in groups:
                    groups[key] = []
                groups[key].append(row)

        # Apply HAVING filter
        if ast.having:
            filtered_groups: dict[tuple, list[list[object | None]]] = {}
            for key, group_rows in groups.items():
                if group_rows and self._eval_expr_with_groups(ast.having, group_rows, col_mapping):
                    filtered_groups[key] = group_rows
            groups = filtered_groups

        # Build result rows
        result_rows: list[list[object | None]] = []
        columns: list[str] = []

        for item in ast.select_items:
            if isinstance(item.expr, Star):
                continue
            col_name = self._get_column_name(item.expr, item.alias)
            columns.append(col_name)

        for key, group_rows in groups.items():
            result_row = []
            for item in ast.select_items:
                if isinstance(item.expr, Star):
                    continue
                val = self._eval_expr_with_groups(item.expr, group_rows, col_mapping)
                result_row.append(val)
            result_rows.append(result_row)

        return result_rows, columns

    def _execute_order_by(
        self,
        ast: Select,
        rows: list[list[object | None]],
        col_mapping: list[tuple[str, str]],
    ) -> list[list[object | None]]:
        """Execute ORDER BY."""
        if not ast.order_by:
            return rows

        if len(ast.order_by) == 1:
            expr, order = ast.order_by[0]
            reverse = order == SortOrder.DESC

            def single_key(row: list[object | None]) -> tuple:
                val = self._eval_expr_with_mapping(expr, row, col_mapping)
                if val is None:
                    return (1, 0)
                return (0, val)

            return sorted(rows, key=single_key, reverse=reverse)
        else:
            def sort_key(row: list[object | None]) -> tuple:
                key_parts = []
                for expr, order in ast.order_by:
                    val = self._eval_expr_with_mapping(expr, row, col_mapping)
                    if val is None:
                        key_parts.append((1, 0))
                    else:
                        key_parts.append((0, val))
                return tuple(key_parts)

            return sorted(rows, key=sort_key)

    # ─── Expression Evaluation ─────────────────────────────────

    def _eval_expr(
        self,
        expr: Expr,
        row: list[object | None],
        table_context: str,
        group_rows: list[list[object | None]] | None = None,
    ) -> object | None:
        """Evaluate an expression against a row.

        Args:
            expr: The expression to evaluate.
            row: The row data (list of column values).
            table_context: Table name(s) for column resolution.
            group_rows: Group rows for aggregate functions.

        Returns:
            The evaluated value.
        """
        if isinstance(expr, Literal):
            return expr.value

        if isinstance(expr, Identifier):
            return self._resolve_identifier(expr, row, table_context)

        if isinstance(expr, Star):
            return None

        if isinstance(expr, BinaryOp):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            right = self._eval_expr(expr.right, row, table_context, group_rows)
            return self._eval_binary_op(expr.op, left, right)

        if isinstance(expr, UnaryOp):
            operand = self._eval_expr(expr.operand, row, table_context, group_rows)
            if expr.op == "NOT":
                return not operand if operand else True
            elif expr.op == "-":
                return -operand if operand is not None else None
            return operand

        if isinstance(expr, FunctionCall):
            return self._eval_function(expr, row, table_context, group_rows)

        if isinstance(expr, Like):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            pattern = self._eval_expr(expr.pattern, row, table_context, group_rows)
            result = self._eval_like(left, pattern)
            return not result if expr.negated else result

        if isinstance(expr, Between):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            low = self._eval_expr(expr.low, row, table_context, group_rows)
            high = self._eval_expr(expr.high, row, table_context, group_rows)
            if left is None or low is None or high is None:
                result = False
            else:
                result = low <= left <= high  # type: ignore[operator]
            return not result if expr.negated else result

        if isinstance(expr, InList):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            values = [self._eval_expr(v, row, table_context, group_rows) for v in expr.values]
            result = left in values
            return not result if expr.negated else result

        if isinstance(expr, IsNull):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            result = left is None
            return not result if expr.negated else result

        if isinstance(expr, Exists):
            sub_result = self._execute_select(SelectPlan(expr.subquery))
            result = len(sub_result.rows) > 0
            return not result if expr.negated else result

        if isinstance(expr, InSubquery):
            left = self._eval_expr(expr.left, row, table_context, group_rows)
            sub_result = self._execute_select(SelectPlan(expr.subquery))
            values = [r[0] for r in sub_result.rows] if sub_result.rows else []
            result = left in values
            return not result if expr.negated else result

        if isinstance(expr, Subquery):
            sub_result = self._execute_select(SelectPlan(expr.query))
            if sub_result.rows and len(sub_result.rows) == 1:
                return sub_result.rows[0][0]
            return None

        return None

    def _eval_expr_with_groups(
        self,
        expr: Expr,
        group_rows: list[list[object | None]],
        col_mapping: list[tuple[str, str]],
    ) -> object | None:
        """Evaluate an expression with group context (for aggregates).

        Recursively evaluates expressions, passing group_rows to all
        nested aggregate functions.
        """
        if isinstance(expr, Literal):
            return expr.value

        if isinstance(expr, Identifier):
            if group_rows:
                return self._resolve_identifier_with_mapping(expr, group_rows[0], col_mapping)
            return None

        if isinstance(expr, BinaryOp):
            left = self._eval_expr_with_groups(expr.left, group_rows, col_mapping)
            right = self._eval_expr_with_groups(expr.right, group_rows, col_mapping)
            return self._eval_binary_op(expr.op, left, right)

        if isinstance(expr, UnaryOp):
            operand = self._eval_expr_with_groups(expr.operand, group_rows, col_mapping)
            if expr.op == "NOT":
                return not operand if operand else True
            elif expr.op == "-":
                return -operand if operand is not None else None
            return operand

        if isinstance(expr, FunctionCall):
            return self._eval_function_with_mapping(expr, group_rows[0] if group_rows else [], col_mapping, group_rows)

        if isinstance(expr, Like):
            left = self._eval_expr_with_groups(expr.left, group_rows, col_mapping)
            pattern = self._eval_expr_with_groups(expr.pattern, group_rows, col_mapping)
            result = self._eval_like(left, pattern)
            return not result if expr.negated else result

        if isinstance(expr, Between):
            left = self._eval_expr_with_groups(expr.left, group_rows, col_mapping)
            low = self._eval_expr_with_groups(expr.low, group_rows, col_mapping)
            high = self._eval_expr_with_groups(expr.high, group_rows, col_mapping)
            if left is None or low is None or high is None:
                result = False
            else:
                result = low <= left <= high  # type: ignore[operator]
            return not result if expr.negated else result

        if isinstance(expr, InList):
            left = self._eval_expr_with_groups(expr.left, group_rows, col_mapping)
            values = [self._eval_expr_with_groups(v, group_rows, col_mapping) for v in expr.values]
            result = left in values
            return not result if expr.negated else result

        if isinstance(expr, IsNull):
            left = self._eval_expr_with_groups(expr.left, group_rows, col_mapping)
            result = left is None
            return not result if expr.negated else result

        return None

    def _eval_expr_with_mapping(
        self,
        expr: Expr,
        row: list[object | None],
        col_mapping: list[tuple[str, str]],
        group_rows: list[list[object | None]] | None = None,
    ) -> object | None:
        """Evaluate an expression against a row using column mapping.

        Args:
            expr: The expression to evaluate.
            row: The row data (list of column values).
            col_mapping: Column mapping for identifier resolution.
            group_rows: Group rows for aggregate functions.

        Returns:
            The evaluated value.
        """
        if isinstance(expr, Literal):
            return expr.value

        if isinstance(expr, Identifier):
            return self._resolve_identifier_with_mapping(expr, row, col_mapping)

        if isinstance(expr, Star):
            return None

        if isinstance(expr, BinaryOp):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            right = self._eval_expr_with_mapping(expr.right, row, col_mapping, group_rows)
            return self._eval_binary_op(expr.op, left, right)

        if isinstance(expr, UnaryOp):
            operand = self._eval_expr_with_mapping(expr.operand, row, col_mapping, group_rows)
            if expr.op == "NOT":
                return not operand if operand else True
            elif expr.op == "-":
                return -operand if operand is not None else None
            return operand

        if isinstance(expr, FunctionCall):
            return self._eval_function_with_mapping(expr, row, col_mapping, group_rows)

        if isinstance(expr, Like):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            pattern = self._eval_expr_with_mapping(expr.pattern, row, col_mapping, group_rows)
            result = self._eval_like(left, pattern)
            return not result if expr.negated else result

        if isinstance(expr, Between):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            low = self._eval_expr_with_mapping(expr.low, row, col_mapping, group_rows)
            high = self._eval_expr_with_mapping(expr.high, row, col_mapping, group_rows)
            if left is None or low is None or high is None:
                result = False
            else:
                result = low <= left <= high  # type: ignore[operator]
            return not result if expr.negated else result

        if isinstance(expr, InList):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            values = [self._eval_expr_with_mapping(v, row, col_mapping, group_rows) for v in expr.values]
            result = left in values
            return not result if expr.negated else result

        if isinstance(expr, IsNull):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            result = left is None
            return not result if expr.negated else result

        if isinstance(expr, Exists):
            sub_result = self._execute_select(SelectPlan(expr.subquery))
            result = len(sub_result.rows) > 0
            return not result if expr.negated else result

        if isinstance(expr, InSubquery):
            left = self._eval_expr_with_mapping(expr.left, row, col_mapping, group_rows)
            sub_result = self._execute_select(SelectPlan(expr.subquery))
            values = [r[0] for r in sub_result.rows] if sub_result.rows else []
            result = left in values
            return not result if expr.negated else result

        if isinstance(expr, Subquery):
            sub_result = self._execute_select(SelectPlan(expr.query))
            if sub_result.rows and len(sub_result.rows) == 1:
                return sub_result.rows[0][0]
            return None

        return None

    def _eval_function_with_mapping(
        self,
        expr: FunctionCall,
        row: list[object | None],
        col_mapping: list[tuple[str, str]],
        group_rows: list[list[object | None]] | None = None,
    ) -> object | None:
        """Evaluate a function call using column mapping."""
        func_name = expr.name.upper()
        agg_fn = get_aggregate_function(func_name)

        if agg_fn and (group_rows is not None or isinstance(expr.args[0], Star)):
            # Aggregate function
            if isinstance(expr.args[0], Star):
                return agg_fn([1] * len(group_rows) if group_rows else [])

            # Handle empty group_rows: return proper defaults
            if not group_rows:
                if func_name == "COUNT":
                    return 0
                return None  # SUM, AVG, MIN, MAX on empty set return NULL

            values = []
            for grp_row in (group_rows or [row]):
                val = self._eval_expr_with_mapping(expr.args[0], grp_row, col_mapping)
                values.append(val)

            if func_name == "COUNT" and not isinstance(expr.args[0], Star):
                return len([v for v in values if v is not None])
            return agg_fn(values)

        args = [self._eval_expr_with_mapping(arg, row, col_mapping) for arg in expr.args]
        if agg_fn:
            return agg_fn(args)
        return None

    def _build_table_context(self, table_names: list[str]) -> str:
        """Build comma-separated table context string."""
        return ",".join(table_names)

    def _eval_function(
        self,
        expr: FunctionCall,
        row: list[object | None],
        table_context: str,
        group_rows: list[list[object | None]] | None = None,
    ) -> object | None:
        """Evaluate a function call."""
        func_name = expr.name.upper()
        agg_fn = get_aggregate_function(func_name)

        if agg_fn and (group_rows is not None or isinstance(expr.args[0], Star)):
            # Aggregate function
            if isinstance(expr.args[0], Star):
                return agg_fn([1] * len(group_rows) if group_rows else [])

            # Collect values from all rows in the group
            values = []
            for grp_row in (group_rows or [row]):
                val = self._eval_expr(expr.args[0], grp_row, table_context)
                values.append(val)

            if func_name == "COUNT" and not isinstance(expr.args[0], Star):
                # COUNT(expr) counts non-NULL values
                return len([v for v in values if v is not None])
            return agg_fn(values)

        # Regular function call on single row
        args = [self._eval_expr(arg, row, table_context) for arg in expr.args]
        if agg_fn:
            return agg_fn(args)
        return None

    def _eval_binary_op(self, op: str, left: object | None, right: object | None) -> object | None:
        """Evaluate a binary operator."""
        if op == "AND":
            return left and right
        if op == "OR":
            return left or right
        if op == "=":
            return left == right if left is not None and right is not None else False
        if op == "!=":
            if left is None or right is None:
                return False
            return left != right
        if op == "<>":
            if left is None or right is None:
                return False
            return left != right
        if op == "<":
            return left < right if left is not None and right is not None else False  # type: ignore
        if op == ">":
            return left > right if left is not None and right is not None else False  # type: ignore
        if op == "<=":
            return left <= right if left is not None and right is not None else False  # type: ignore
        if op == ">=":
            return left >= right if left is not None and right is not None else False  # type: ignore
        if op == "+":
            return (left or 0) + (right or 0)
        if op == "-":
            return (left or 0) - (right or 0)
        if op == "*":
            return (left or 0) * (right or 0)
        if op == "/":
            if right == 0:
                raise ExecutionError("Division by zero")
            return (left or 0) / (right or 1)
        return None

    def _eval_like(self, value: object | None, pattern: object | None) -> bool:
        r"""Evaluate SQL LIKE pattern matching.

        SQL LIKE only recognizes % (any chars) and _ (one char) as wildcards.
        All other characters, including [], \, {}, are matched literally.
        """
        if value is None or pattern is None:
            return False
        str_val = str(value)
        str_pattern = str(pattern)
        # Convert SQL LIKE pattern to internal representation:
        # % -> '*', _ -> '?', everything else is literal
        glob_pattern = str_pattern.replace("%", "*").replace("_", "?")
        # Use custom matching instead of fnmatch to avoid fnmatch special chars
        return self._like_match(str_val, glob_pattern)

    def _like_match(self, text: str, pattern: str) -> bool:
        """Custom LIKE pattern matching.

        Supports only '*' (any chars) and '?' (one char) wildcards.
        All other characters are matched literally.
        """
        return self._like_match_recursive(text, 0, pattern, 0)

    def _like_match_recursive(
        self, text: str, ti: int, pattern: str, pi: int
    ) -> bool:
        """Recursive helper for _like_match."""
        txt_len = len(text)
        pat_len = len(pattern)

        while pi < pat_len:
            if pattern[pi] == "?":
                if ti >= txt_len:
                    return False
                ti += 1
                pi += 1
            elif pattern[pi] == "*":
                # '*' matches zero or more characters
                while pi < pat_len and pattern[pi] == "*":
                    pi += 1
                if pi == pat_len:
                    return True
                for i in range(ti, txt_len + 1):
                    if self._like_match_recursive(text, i, pattern, pi):
                        return True
                return False
            else:
                # Literal character match
                if ti >= txt_len or text[ti] != pattern[pi]:
                    return False
                ti += 1
                pi += 1

        return ti == txt_len

    def _resolve_identifier(
        self, expr: Identifier, row: list[object | None], table_context: str
    ) -> object | None:
        """Resolve an identifier to a column value."""
        name = expr.name

        # Handle table-qualified identifiers
        if expr.table:
            tables = [t.strip() for t in table_context.split(",")]
            for table_name in tables:
                if table_name == expr.table:
                    if self._schema_manager.table_exists(table_name):
                        schema = self._schema_manager.get_schema(table_name)
                        try:
                            col_idx = schema.get_column_index(name)
                            return row[col_idx]
                        except ColumnNotFoundError:
                            continue

        # Try to find the column in the row
        tables = [t.strip() for t in table_context.split(",")]
        for table_name in tables:
            if not table_name:
                continue
            if self._schema_manager.table_exists(table_name):
                schema = self._schema_manager.get_schema(table_name)
                try:
                    col_idx = schema.get_column_index(name)
                    return row[col_idx]
                except ColumnNotFoundError:
                    continue

        # Fallback: try all tables
        for table_name in self._schema_manager.get_all_table_names():
            schema = self._schema_manager.get_schema(table_name)
            try:
                col_idx = schema.get_column_index(name)
                return row[col_idx]
            except ColumnNotFoundError:
                continue

        return None

    def _eval_literal(self, expr: Expr) -> object | None:
        """Evaluate a literal expression."""
        if isinstance(expr, Literal):
            return expr.value
        return None

    def _get_column_name(self, expr: Expr, alias: str | None) -> str:
        """Get the display name for a select item."""
        if alias:
            return alias
        return self._expr_to_string(expr)

    def _expr_to_string(self, expr: Expr) -> str:
        """Convert an expression to a string representation."""
        if isinstance(expr, Identifier):
            return expr.name
        if isinstance(expr, Literal):
            return str(expr.value)
        if isinstance(expr, FunctionCall):
            args = ", ".join(self._expr_to_string(a) for a in expr.args)
            return f"{expr.name}({args})"
        if isinstance(expr, BinaryOp):
            return f"{self._expr_to_string(expr.left)} {expr.op} {self._expr_to_string(expr.right)}"
        if isinstance(expr, Star):
            return "*"
        return str(expr)

    def _get_table_names(self, table_ref: TableRef | None) -> list[str]:
        """Get all table names from a table reference (including joins)."""
        if table_ref is None:
            return []
        names = [table_ref.name]
        if table_ref.join:
            names.extend(self._get_table_names(table_ref.join.right))
        return names

    def _get_table_context(self, ast: Select) -> str:
        """Get comma-separated table names for column resolution."""
        return ",".join(self._get_table_names(ast.from_table))

    def _make_predicate(self, expr: Expr, table_name: str) -> callable:
        """Create a predicate function from a WHERE expression."""
        def predicate(row: Row) -> bool:
            # Convert Row to list for evaluation
            schema = self._schema_manager.get_schema(table_name)
            row_list = [row[i] for i in range(len(schema.columns))]
            result = self._eval_expr(expr, row_list, table_name)
            return bool(result)
        return predicate

    def _has_aggregate(self, select_items: list[SelectItem]) -> bool:
        """Check if any select item contains an aggregate function."""
        for item in select_items:
            if self._expr_has_aggregate(item.expr):
                return True
        return False

    def _expr_has_aggregate(self, expr: Expr) -> bool:
        """Check if an expression contains an aggregate function."""
        if isinstance(expr, FunctionCall):
            if get_aggregate_function(expr.name):
                return True
        if isinstance(expr, BinaryOp):
            return self._expr_has_aggregate(expr.left) or self._expr_has_aggregate(expr.right)
        if isinstance(expr, UnaryOp):
            return self._expr_has_aggregate(expr.operand)
        return False

    def _execute_load(self, plan: LoadDatabasePlan) -> QueryResult:
        """Execute LOAD DATABASE."""
        path = plan.ast.path
        persistence = PersistenceManager(self._schema_manager, self._tables, self._indexes)
        persistence.load(path)
        return QueryResult(
            rows_affected=0, columns=[], rows=[],
            message=f"Database loaded from '{path}'"
        )


@dataclass
class QueryResult:
    """Result of a query execution."""

    rows_affected: int
    columns: list[str]
    rows: list[list[object | None]]
    message: str = ""

    def format_table(self) -> str:
        """Format the result as an ASCII table."""
        if not self.columns and not self.rows:
            return self.message or f"{self.rows_affected} row(s) affected"

        if not self.columns:
            return self.message or f"{self.rows_affected} row(s) affected"

        # Calculate column widths
        widths = [len(col) for col in self.columns]
        for row in self.rows:
            for i, val in enumerate(row):
                if i < len(widths):
                    widths[i] = max(widths[i], len(str(val) if val is not None else "NULL"))

        # Build table
        lines = []
        header = " | ".join(col.ljust(widths[i]) for i, col in enumerate(self.columns))
        separator = "-+-".join("-" * w for w in widths)
        lines.append(header)
        lines.append(separator)
        for row in self.rows:
            cells = []
            for i in range(len(self.columns)):
                val = row[i] if i < len(row) else None
                cells.append((str(val) if val is not None else "NULL").ljust(widths[i]))
            lines.append(" | ".join(cells))

        return "\n".join(lines)
