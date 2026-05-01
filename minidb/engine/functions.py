"""Built-in aggregate functions for SQL queries."""

from __future__ import annotations
from typing import Protocol


class AggregateFunction(Protocol):
    """Protocol for aggregate functions."""

    def __call__(self, values: list[object | None]) -> object | None: ...


def count_agg(values: list[object | None]) -> int:
    """COUNT aggregate function.

    Counts the number of non-NULL values. For COUNT(*), all rows are counted.

    Args:
        values: List of values to count.

    Returns:
        Number of non-NULL values.
    """
    return len(values)


def count_star(values: list[object | None]) -> int:
    """COUNT(*) aggregate function.

    Counts all rows regardless of NULL values.

    Args:
        values: List of values.

    Returns:
        Total number of rows.
    """
    return len(values)


def sum_agg(values: list[object | None]) -> object | None:
    """SUM aggregate function.

    Returns the sum of all non-NULL numeric values.

    Args:
        values: List of values to sum.

    Returns:
        Sum of non-NULL numeric values, or None if all values are NULL.
    """
    numeric_values = [
        v for v in values
        if v is not None and isinstance(v, (int, float)) and not isinstance(v, bool)
    ]
    if not numeric_values:
        return None
    result = sum(numeric_values)
    if all(isinstance(v, int) and not isinstance(v, bool) for v in numeric_values):
        return result
    return float(result)


def avg_agg(values: list[object | None]) -> object | None:
    """AVG aggregate function.

    Returns the average of all non-NULL numeric values.

    Args:
        values: List of values to average.

    Returns:
        Average as a float, or None if all values are NULL.
    """
    numeric_values = [
        v for v in values
        if v is not None and isinstance(v, (int, float)) and not isinstance(v, bool)
    ]
    if not numeric_values:
        return None
    return sum(numeric_values) / len(numeric_values)


def min_agg(values: list[object | None]) -> object | None:
    """MIN aggregate function.

    Returns the minimum non-NULL value.

    Args:
        values: List of values.

    Returns:
        Minimum non-NULL value, or None if all values are NULL.
    """
    non_null = [v for v in values if v is not None]
    if not non_null:
        return None
    return min(non_null)  # type: ignore[return-value]


def max_agg(values: list[object | None]) -> object | None:
    """MAX aggregate function.

    Returns the maximum non-NULL value.

    Args:
        values: List of values.

    Returns:
        Maximum non-NULL value, or None if all values are NULL.
    """
    non_null = [v for v in values if v is not None]
    if not non_null:
        return None
    return max(non_null)  # type: ignore[return-value]


# Registry of aggregate functions
AGGREGATE_FUNCTIONS: dict[str, AggregateFunction] = {
    "COUNT": count_agg,
    "SUM": sum_agg,
    "AVG": avg_agg,
    "MIN": min_agg,
    "MAX": max_agg,
}


def get_aggregate_function(name: str) -> AggregateFunction | None:
    """Get an aggregate function by name.

    Args:
        name: Function name (case-insensitive).

    Returns:
        The aggregate function, or None if not found.
    """
    return AGGREGATE_FUNCTIONS.get(name.upper())
