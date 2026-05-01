"""Interactive CLI REPL for MiniDB."""

from __future__ import annotations

import sys
import time
from typing import NoReturn

from minidb.catalog.schema import SchemaManager
from minidb.engine.executor import Executor, QueryResult
from minidb.errors import MiniDBError


class MiniDBCLI:
    """Interactive command-line interface for MiniDB.

    Provides a REPL environment for executing SQL statements
    with formatted output and helpful meta commands.
    """

    def __init__(self) -> None:
        self._schema_manager = SchemaManager()
        self._tables: dict[str, object] = {}
        self._indexes: dict[str, object] = {}
        self._executor = Executor(self._schema_manager, self._tables, self._indexes)
        self._buffer: list[str] = []

    def start(self) -> None:
        """Start the interactive REPL."""
        print("MiniDB v1.0.0")
        print("Type .help for help, .quit to exit.")
        print()

        while True:
            try:
                line = input("minidb> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break

            stripped = line.strip()

            if not stripped:
                continue

            if stripped.startswith("."):
                self._handle_meta_command(stripped)
                continue

            if stripped.endswith(";"):
                sql = stripped[:-1].strip()
                if sql:
                    self._execute_sql(sql)
            else:
                self._buffer.append(line)

    def _handle_meta_command(self, command: str) -> None:
        """Handle a dot-prefixed meta command.

        Args:
            command: The meta command string (e.g., '.help', '.tables').
        """
        parts = command.split(None, 1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else None

        if cmd == ".quit" or cmd == ".exit" or cmd == ".q":
            self._do_quit()
        elif cmd == ".help" or cmd == ".h":
            self._do_help()
        elif cmd == ".tables" or cmd == ".t":
            self._do_tables()
        elif cmd == ".schema" or cmd == ".s":
            if arg:
                self._do_schema(arg)
            else:
                print("Usage: .schema <table_name>")
        elif cmd == ".buffer" or cmd == ".b":
            self._do_buffer()
        elif cmd == ".clear" or cmd == ".c":
            self._do_clear()
        elif cmd == ".load":
            if arg:
                self._do_load(arg)
            else:
                print("Usage: .load <path>")
        elif cmd == ".save":
            if arg:
                self._do_save(arg)
            else:
                print("Usage: .save <path>")
        else:
            print(f"Unknown command: {cmd}")
            print("Type .help for available commands.")

    def _do_quit(self) -> NoReturn:
        """Exit the REPL."""
        print("Goodbye!")
        sys.exit(0)

    def _do_help(self) -> None:
        """Display help information."""
        help_text = """
MiniDB Commands:
  .help / .h              Show this help message
  .quit / .exit / .q      Exit the REPL
  .tables / .t            List all tables
  .schema <table> / .s    Show table schema
  .buffer / .b            Show multi-line input buffer
  .clear / .c             Clear the buffer
  .load <path>            Load database from directory
  .save <path>            Save database to directory

SQL Statements:
  End SQL statements with a semicolon (;) to execute.
  Multi-line statements are collected until a semicolon is entered.

Examples:
  CREATE TABLE users (id INT PRIMARY KEY, name TEXT);
  SELECT * FROM users WHERE id > 5;
  SELECT name, COUNT(*) FROM users GROUP BY name HAVING COUNT(*) > 1;
"""
        print(help_text.strip())

    def _do_tables(self) -> None:
        """List all tables in the database."""
        tables = self._schema_manager.get_all_table_names()
        if not tables:
            print("(no tables)")
        else:
            for name in tables:
                row_count = self._tables[name].row_count  # type: ignore[attr-defined]
                print(f"  {name} ({row_count} rows)")

    def _do_schema(self, table_name: str) -> None:
        """Show the schema for a table.

        Args:
            table_name: Name of the table to display.
        """
        if not self._schema_manager.table_exists(table_name):
            print(f"Table '{table_name}' does not exist")
            return

        schema = self._schema_manager.get_schema(table_name)
        print(f"Schema for '{table_name}':")
        for col in schema.columns:
            pk_marker = " PRIMARY KEY" if col.name in schema.primary_key else ""
            print(f"  {col.name} {col.data_type.name}{pk_marker}")

    def _do_buffer(self) -> None:
        """Display the current multi-line input buffer."""
        if not self._buffer:
            print("(buffer is empty)")
        else:
            print("Multi-line buffer:")
            for i, line in enumerate(self._buffer, 1):
                print(f"  {i}: {line}")

    def _do_clear(self) -> None:
        """Clear the multi-line input buffer."""
        self._buffer.clear()
        print("Buffer cleared.")

    def _do_load(self, path: str) -> None:
        """Load a database from disk.

        Args:
            path: Directory path to load from.
        """
        try:
            from minidb.storage.persistence import PersistenceManager
            persistence = PersistenceManager(self._schema_manager, self._tables, self._indexes)
            persistence.load(path)
            print(f"Database loaded from '{path}'")
        except FileNotFoundError:
            print(f"Error: Directory '{path}' not found")
        except Exception as e:
            print(f"Error loading database: {e}")

    def _do_save(self, path: str) -> None:
        """Save the database to disk.

        Args:
            path: Directory path to save to.
        """
        try:
            from minidb.storage.persistence import PersistenceManager
            persistence = PersistenceManager(self._schema_manager, self._tables, self._indexes)
            persistence.save(path)
            print(f"Database saved to '{path}'")
        except Exception as e:
            print(f"Error saving database: {e}")

    def _execute_sql(self, sql: str) -> None:
        """Execute a SQL statement and display results.

        Args:
            sql: The SQL statement to execute.
        """
        if self._buffer:
            sql = "\n".join(self._buffer) + " " + sql
            self._buffer.clear()

        start_time = time.perf_counter()
        try:
            result = self._executor.execute(sql)
            elapsed = time.perf_counter() - start_time

            if isinstance(result, list):
                for r in result:
                    self._display_result(r)
            else:
                self._display_result(result)

            print(f"\n({elapsed:.4f} sec)")

        except MiniDBError as e:
            print(f"Error: {e}", file=sys.stderr)
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)

    def _display_result(self, result: QueryResult) -> None:
        """Display a query result.

        Args:
            result: The query result to display.
        """
        if not result.columns:
            print(result.message or f"{result.rows_affected} row(s) affected")
            return

        print(result.format_table())


def main() -> None:
    """Entry point for the MiniDB CLI."""
    cli = MiniDBCLI()
    cli.start()


if __name__ == "__main__":
    main()
