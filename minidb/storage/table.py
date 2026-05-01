"""Table Storage - In-memory row storage for table data."""

from __future__ import annotations

from minidb.catalog.schema import TableSchema
from minidb.errors import StorageError, TypeMismatchError
from minidb.parser.ast_nodes import DataType


class Row:
    """Represents a single row in a table."""

    __slots__ = ('_data', '__dict__')

    def __init__(self, data: list[object | None]) -> None:
        self._data: list[object | None] = list(data)

    def __getitem__(self, index: int) -> object | None:
        return self._data[index]

    def __setitem__(self, index: int, value: object | None) -> None:
        self._data[index] = value

    def __len__(self) -> int:
        return len(self._data)

    def get(self, index: int) -> object | None:
        """Get value at the given column index."""
        return self._data[index]

    def set(self, index: int, value: object | None) -> None:
        """Set value at the given column index."""
        self._data[index] = value

    def to_dict(self, schema: TableSchema) -> dict[str, object | None]:
        """Convert row to a dictionary using schema column names.

        Args:
            schema: The table schema.

        Returns:
            Dictionary mapping column names to values.
        """
        result: dict[str, object | None] = {}
        for i, col in enumerate(schema.columns):
            result[col.name] = self._data[i]
        return result

    def copy(self) -> Row:
        """Create a deep copy of this row."""
        return Row(list(self._data))

    @staticmethod
    def from_dict(data: dict[str, object | None], schema: TableSchema) -> Row:
        """Create a row from a dictionary.

        Args:
            data: Dictionary mapping column names to values.
            schema: The table schema.

        Returns:
            A new Row instance.

        Raises:
            StorageError: If a column is missing from the data.
        """
        values = []
        for col in schema.columns:
            if col.name not in data:
                raise StorageError(f"Missing column '{col.name}' in row data")
            values.append(data[col.name])
        return Row(values)


class Table:
    """In-memory table storage.

    Stores rows in a list, providing basic CRUD operations.
    """

    def __init__(self, schema: TableSchema) -> None:
        self._schema = schema
        self._rows: list[Row] = []

    @property
    def schema(self) -> TableSchema:
        """Get the table schema."""
        return self._schema

    @property
    def row_count(self) -> int:
        """Get the number of rows in the table."""
        return len(self._rows)

    def insert(self, row: Row) -> None:
        """Insert a row into the table.

        Args:
            row: The row to insert.

        Raises:
            StorageError: If the row length doesn't match the schema.
        """
        if len(row) != len(self._schema.columns):
            raise StorageError(
                f"Row length {len(row)} doesn't match schema column count {len(self._schema.columns)}"
            )
        self._rows.append(row)

    def insert_values(self, values: list[object | None]) -> None:
        """Insert a row from a list of values.

        Args:
            values: List of column values.
        """
        self.insert(Row(values))

    def delete(self, predicate: callable) -> int:
        """Delete rows matching the predicate.

        Args:
            predicate: Function that takes a Row and returns True if it should be deleted.

        Returns:
            Number of rows deleted.
        """
        original_count = len(self._rows)
        self._rows = [row for row in self._rows if not predicate(row)]
        return original_count - len(self._rows)

    def update(self, set_values: dict[int, object], predicate: callable) -> int:
        """Update rows matching the predicate.

        Args:
            set_values: Dictionary mapping column indices to new values.
            predicate: Function that takes a Row and returns True if it should be updated.

        Returns:
            Number of rows updated.
        """
        count = 0
        for row in self._rows:
            if predicate(row):
                for col_idx, value in set_values.items():
                    row[col_idx] = value
                count += 1
        return count

    def scan(self) -> list[Row]:
        """Scan all rows in the table.

        Returns:
            List of all rows.
        """
        return list(self._rows)

    def scan_filtered(self, predicate: callable) -> list[Row]:
        """Scan rows matching the predicate.

        Args:
            predicate: Function that takes a Row and returns True if it should be included.

        Returns:
            List of matching rows.
        """
        return [row for row in self._rows if predicate(row)]

    def get_row(self, index: int) -> Row:
        """Get a row by its physical index.

        Args:
            index: Physical row index.

        Returns:
            The row at the given index.

        Raises:
            IndexError: If the index is out of range.
        """
        return self._rows[index]

    def clear(self) -> None:
        """Remove all rows from the table."""
        self._rows.clear()

    def to_dicts(self) -> list[dict[str, object | None]]:
        """Convert all rows to dictionaries.

        Returns:
            List of dictionaries mapping column names to values.
        """
        return [row.to_dict(self._schema) for row in self._rows]


def coerce_value(value: object | None, target_type: DataType) -> object | None:
    """Coerce a value to the target data type.

    Args:
        value: The value to coerce.
        target_type: The target data type.

    Returns:
        The coerced value.

    Raises:
        TypeMismatchError: If the coercion is not possible.
    """
    if value is None:
        return None

    if target_type == DataType.INT:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                raise TypeMismatchError(f"Cannot convert '{value}' to INT")
        if isinstance(value, float):
            if value == int(value):
                return int(value)
            raise TypeMismatchError(f"Cannot convert float {value} to INT without loss")
        raise TypeMismatchError(f"Cannot convert {type(value).__name__} to INT")

    elif target_type == DataType.FLOAT:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                raise TypeMismatchError(f"Cannot convert '{value}' to FLOAT")
        raise TypeMismatchError(f"Cannot convert {type(value).__name__} to FLOAT")

    elif target_type == DataType.TEXT:
        if isinstance(value, str):
            return value
        return str(value)

    elif target_type == DataType.BOOL:
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return bool(value)
        if isinstance(value, str):
            if value.lower() in ('true', '1', 'yes'):
                return True
            if value.lower() in ('false', '0', 'no'):
                return False
            raise TypeMismatchError(f"Cannot convert '{value}' to BOOL")
        raise TypeMismatchError(f"Cannot convert {type(value).__name__} to BOOL")

    return value
