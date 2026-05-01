"""Data Persistence - Save and load database to/from disk using JSON format."""

from __future__ import annotations

import json
import os
from typing import Any

from minidb.catalog.schema import SchemaManager, TableSchema
from minidb.errors import PersistenceError
from minidb.parser.ast_nodes import DataType
from minidb.storage.index import BTreeIndex
from minidb.storage.table import Row, Table


DATA_TYPE_MAP = {
    "INT": DataType.INT,
    "FLOAT": DataType.FLOAT,
    "TEXT": DataType.TEXT,
    "BOOL": DataType.BOOL,
}

REVERSE_TYPE_MAP = {v: k for k, v in DATA_TYPE_MAP.items()}


class PersistenceManager:
    """Manages saving and loading the database to/from disk."""

    def __init__(
        self,
        schema_manager: SchemaManager,
        tables: dict[str, Table],
        indexes: dict[str, BTreeIndex],
    ) -> None:
        self._schema_manager = schema_manager
        self._tables = tables
        self._indexes = indexes

    def save(self, path: str) -> None:
        """Save the entire database to a directory.

        Args:
            path: Directory path to save the database.

        Raises:
            PersistenceError: If saving fails.
        """
        try:
            os.makedirs(path, exist_ok=True)
            self._save_schema(path)
            self._save_tables(path)
            self._save_indexes(path)
        except OSError as e:
            raise PersistenceError(f"Failed to save database: {e}") from e
        except Exception as e:
            raise PersistenceError(f"Failed to save database: {e}") from e

    def load(self, path: str) -> None:
        """Load the entire database from a directory.

        Args:
            path: Directory path to load the database from.

        Raises:
            PersistenceError: If loading fails.
        """
        try:
            self._schema_manager.clear()
            self._tables.clear()
            self._indexes.clear()
            self._load_schema(path)
            self._load_tables(path)
            self._load_indexes(path)
        except OSError as e:
            raise PersistenceError(f"Failed to load database: {e}") from e
        except Exception as e:
            raise PersistenceError(f"Failed to load database: {e}") from e

    def _save_schema(self, path: str) -> None:
        """Save schema information to JSON.

        Args:
            path: Directory path.
        """
        schema_data: list[dict[str, Any]] = []
        for name, schema in self._schema_manager.get_all_schemas().items():
            schema_data.append({
                "name": schema.name,
                "columns": [
                    {
                        "name": col.name,
                        "data_type": REVERSE_TYPE_MAP[col.data_type],
                        "is_primary_key": col.is_primary_key,
                    }
                    for col in schema.columns
                ],
                "primary_key": schema.primary_key,
            })

        with open(os.path.join(path, "schema.json"), "w") as f:
            json.dump(schema_data, f, indent=2)

    def _save_tables(self, path: str) -> None:
        """Save table data to JSON.

        Args:
            path: Directory path.
        """
        for table_name, table in self._tables.items():
            data: list[list[Any]] = []
            for row in table.scan():
                row_data = []
                for i in range(len(row)):
                    val = row[i]
                    row_data.append(self._serialize_value(val))
                data.append(row_data)

            with open(os.path.join(path, f"{table_name}.json"), "w") as f:
                json.dump(data, f)

    def _save_indexes(self, path: str) -> None:
        """Save index information to JSON.

        Args:
            path: Directory path.
        """
        index_data: list[dict[str, Any]] = []
        for index_name, index in self._indexes.items():
            entries = []
            for key, row_indices in index.get_all():
                entries.append({
                    "key": self._serialize_value(key),
                    "row_indices": row_indices,
                })
            index_data.append({
                "name": index_name,
                "table_name": "",
                "column_name": index.column_name,
                "entries": entries,
            })

        with open(os.path.join(path, "indexes.json"), "w") as f:
            json.dump(index_data, f, indent=2)

    def _load_schema(self, path: str) -> None:
        """Load schema information from JSON.

        Args:
            path: Directory path.
        """
        schema_file = os.path.join(path, "schema.json")
        if not os.path.exists(schema_file):
            raise PersistenceError(f"Schema file not found: {schema_file}")

        with open(schema_file, "r") as f:
            schema_data = json.load(f)

        for item in schema_data:
            from minidb.parser.ast_nodes import ColumnDef

            columns = []
            for col_data in item["columns"]:
                dt = DATA_TYPE_MAP[col_data["data_type"]]
                columns.append(ColumnDef(
                    col_data["name"],
                    dt,
                    col_data.get("is_primary_key", False),
                ))

            self._schema_manager.create_table(
                item["name"],
                columns,
                item.get("primary_key"),
            )

    def _load_tables(self, path: str) -> None:
        """Load table data from JSON.

        Args:
            path: Directory path.
        """
        for table_name in self._schema_manager.get_all_table_names():
            data_file = os.path.join(path, f"{table_name}.json")
            if not os.path.exists(data_file):
                continue

            schema = self._schema_manager.get_schema(table_name)
            table = Table(schema)
            self._tables[table_name] = table

            with open(data_file, "r") as f:
                data = json.load(f)

            for row_data in data:
                values = []
                for i, val in enumerate(row_data):
                    values.append(self._deserialize_value(val, schema.columns[i].data_type))
                table.insert_values(values)

    def _load_indexes(self, path: str) -> None:
        """Load index data from JSON.

        Args:
            path: Directory path.
        """
        index_file = os.path.join(path, "indexes.json")
        if not os.path.exists(index_file):
            return

        with open(index_file, "r") as f:
            index_data = json.load(f)

        for item in index_data:
            index = BTreeIndex()
            index.name = item["name"]
            index.column_name = item["column_name"]

            for entry in item["entries"]:
                key = self._deserialize_value(entry["key"], DataType.INT)
                for row_idx in entry["row_indices"]:
                    index.insert(key, row_idx)

            self._indexes[item["name"]] = index

    @staticmethod
    def _serialize_value(value: object | None) -> Any:
        """Serialize a Python value for JSON storage.

        Args:
            value: The value to serialize.

        Returns:
            JSON-serializable representation.
        """
        if value is None:
            return {"__null__": True}
        if isinstance(value, bool):
            return {"__bool__": value}
        return value

    @staticmethod
    def _deserialize_value(data: Any, data_type: DataType) -> object | None:
        """Deserialize a value from JSON storage.

        Args:
            data: JSON data.
            data_type: Expected data type.

        Returns:
            Deserialized Python value.
        """
        if isinstance(data, dict):
            if "__null__" in data:
                return None
            if "__bool__" in data:
                return data["__bool__"]
        return data
