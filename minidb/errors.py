"""Custom exception hierarchy for MiniDB."""


class MiniDBError(Exception):
    """Base exception for all MiniDB errors."""
    pass


class ParserError(MiniDBError):
    """Error during SQL parsing."""
    pass


class LexerError(MiniDBError):
    """Error during lexical analysis."""
    pass


class CatalogError(MiniDBError):
    """Error related to schema/catalog operations."""
    pass


class TableNotFoundError(CatalogError):
    """Error when a referenced table does not exist."""
    pass


class ColumnNotFoundError(CatalogError):
    """Error when a referenced column does not exist."""
    pass


class SchemaError(CatalogError):
    """Error related to schema violations."""
    pass


class StorageError(MiniDBError):
    """Error during storage operations."""
    pass


class MiniDBIndexError(MiniDBError):
    """Error during index operations."""
    pass


class ExecutionError(MiniDBError):
    """Error during query execution."""
    pass


class TypeMismatchError(ExecutionError):
    """Error when data types do not match."""
    pass


class ConstraintViolationError(ExecutionError):
    """Error when a constraint is violated."""
    pass


class PersistenceError(StorageError):
    """Error during persistence operations."""
    pass
