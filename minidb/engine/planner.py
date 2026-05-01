"""Query Planner - Generates simple execution plans from AST nodes."""

from __future__ import annotations

from dataclasses import dataclass, field

from minidb.parser.ast_nodes import (
    AstNode,
    CreateTable,
    CreateIndex,
    Delete,
    DropTable,
    Insert,
    Select,
    Update,
    LoadDatabase,
)


@dataclass
class PlanNode:
    """Base class for plan nodes."""
    pass


@dataclass
class CreatePlan(PlanNode):
    """Plan for CREATE TABLE."""
    ast: CreateTable


@dataclass
class DropPlan(PlanNode):
    """Plan for DROP TABLE."""
    ast: DropTable


@dataclass
class CreateIndexPlan(PlanNode):
    """Plan for CREATE INDEX."""
    ast: CreateIndex


@dataclass
class InsertPlan(PlanNode):
    """Plan for INSERT."""
    ast: Insert


@dataclass
class DeletePlan(PlanNode):
    """Plan for DELETE."""
    ast: Delete


@dataclass
class UpdatePlan(PlanNode):
    """Plan for UPDATE."""
    ast: Update


@dataclass
class SelectPlan(PlanNode):
    """Plan for SELECT."""
    ast: Select


@dataclass
class LoadDatabasePlan(PlanNode):
    """Plan for LOAD DATABASE."""
    ast: LoadDatabase


class Planner:
    """Simple query planner.

    Converts AST nodes into execution plan nodes.
    """

    @staticmethod
    def plan(ast_node: AstNode) -> PlanNode:
        """Generate an execution plan from an AST node.

        Args:
            ast_node: The AST node to plan.

        Returns:
            A plan node for execution.
        """
        if isinstance(ast_node, CreateTable):
            return CreatePlan(ast_node)
        elif isinstance(ast_node, DropTable):
            return DropPlan(ast_node)
        elif isinstance(ast_node, CreateIndex):
            return CreateIndexPlan(ast_node)
        elif isinstance(ast_node, Insert):
            return InsertPlan(ast_node)
        elif isinstance(ast_node, Delete):
            return DeletePlan(ast_node)
        elif isinstance(ast_node, Update):
            return UpdatePlan(ast_node)
        elif isinstance(ast_node, Select):
            return SelectPlan(ast_node)
        elif isinstance(ast_node, LoadDatabase):
            return LoadDatabasePlan(ast_node)
        else:
            raise ValueError(f"Unsupported AST node type: {type(ast_node).__name__}")
