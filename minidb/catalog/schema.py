"""Schema Management - Table metadata and column information."""

from __future__ import annotations

from dataclasses import dataclass, field
from minidb.errors import CatalogError, TableNotFoundError, ColumnNotFoundError, SchemaError
from minidb.parser.ast_nodes import ColumnDef, DataType


@dataclass
class ColumnInfo:
    """Information about a single column in a table."""

    name: str
    data_type: DataType
    is_primary_key: bool = False


@dataclass
class TableSchema:
    """Schema definition for a table."""

    name: str
    columns: list[ColumnInfo]
    primary_key: list[str] = field(default_factory=list)

    def get_column_index(self, column_name: str) -> int:
        """Get the index of a column by name.

        Args:
            column_name: Name of the column.

        Returns:
            Index of the column in the columns list.

        Raises:
            ColumnNotFoundError: If the column does not exist.
        """
        for i, col in enumerate(self.columns):
            if col.name == column_name:
                return i
        raise ColumnNotFoundError(f"Column '{column_name}' not found in table '{self.name}'")

    def get_column_info(self, column_name: str) -> ColumnInfo:
        """Get column info by name.

        Args:
            column_name: Name of the column.

        Returns:
            ColumnInfo for the specified column.

        Raises:
            ColumnNotFoundError: If the column does not exist.
        """
        idx = self.get_column_index(column_name)
        return self.columns[idx]

    def get_primary_key_column(self) -> str | None:
        """Get the primary key column name, or None if not set."""
        if self.primary_key:
            return self.primary_key[0]
        for col in self.columns:
            if col.is_primary_key:
                return col.name
        return None


class SchemaManager:
    """Manages table schemas and metadata."""

    def __init__(self) -> None:
        self._schemas: dict[str, TableSchema] = {}

    def create_table(self, name: str, columns: list[ColumnDef], primary_key: list[str] | None = None) -> None:
        """Create a new table schema.

        Args:
            name: Table name.
            columns: List of column definitions.
            primary_key: List of primary key column names.

        Raises:
            SchemaError: If the table already exists or schema is invalid.
        """
        if name in self._schemas:
            raise SchemaError(f"Table '{name}' already exists")

        col_infos = []
        pk_cols = primary_key or []

        for col_def in columns:
            if pk_cols:
                is_pk = col_def.name in pk_cols
            else:
                is_pk = col_def.is_primary_key
            col_infos.append(ColumnInfo(col_def.name, col_def.data_type, is_pk))

        schema = TableSchema(name, col_infos, pk_cols)
        self._schemas[name] = schema

    def drop_table(self, name: str) -> None:
        """Drop a table schema.

        Args:
            name: Table name.

        Raises:
            TableNotFoundError: If the table does not exist.
        """
        if name not in self._schemas:
            raise TableNotFoundError(f"Table '{name}' does not exist")
        del self._schemas[name]

    def get_schema(self, name: str) -> TableSchema:
        """Get the schema for a table.

        Args:
            name: Table name.

        Returns:
            TableSchema for the specified table.

        Raises:
            TableNotFoundError: If the table does not exist.
        """
        if name not in self._schemas:
            raise TableNotFoundError(f"Table '{name}' does not exist")
        return self._schemas[name]

    def table_exists(self, name: str) -> bool:
        """Check if a table exists.

        Args:
            name: Table name.

        Returns:
            True if the table exists, False otherwise.
        """
        return name in self._schemas

    def get_all_table_names(self) -> list[str]:
        """Get all table names.

        Returns:
            List of all table names.
        """
        return list(self._schemas.keys())

    def get_all_schemas(self) -> dict[str, TableSchema]:
        """Get all schemas.

        Returns:
            Dictionary mapping table names to their schemas.
        """
        return dict(self._schemas)

    def clear(self) -> None:
        """Remove all schemas."""
        self._schemas.clear()
