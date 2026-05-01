"""B-Tree Index Implementation - Multi-way balanced search tree."""

from __future__ import annotations


class BTreeNode:
    """A node in a B-Tree.

    Leaf nodes store (keys, values) pairs.
    Internal nodes store (keys, children) for routing only.
    """

    __slots__ = ('is_leaf', 'keys', 'values', 'children')

    def __init__(self, is_leaf: bool = True) -> None:
        self.is_leaf: bool = is_leaf
        self.keys: list[object] = []
        self.values: list[list[int]] = []  # Only used in leaf nodes
        self.children: list[BTreeNode] = []  # Only used in internal nodes


class BTreeIndex:
    """B-Tree Index for fast lookups.

    Maps key values to lists of row indices.
    Uses order-4 B-Tree (max 3 keys per node).
    Only leaf nodes store actual data.
    """

    ORDER = 4

    def __init__(self) -> None:
        self._root: BTreeNode | None = None
        self._name: str = ""
        self._table_name: str = ""
        self._column_name: str = ""

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = value

    @property
    def table_name(self) -> str:
        return self._table_name

    @table_name.setter
    def table_name(self, value: str) -> None:
        self._table_name = value

    @property
    def column_name(self) -> str:
        return self._column_name

    @column_name.setter
    def column_name(self, value: str) -> None:
        self._column_name = value

    def insert(self, key: object, row_index: int) -> None:
        """Insert a key-row_index pair."""
        if self._root is None:
            self._root = BTreeNode(is_leaf=True)
            self._root.keys.append(key)
            self._root.values.append([row_index])
            return

        root = self._root
        if len(root.keys) >= self.ORDER - 1:
            new_root = BTreeNode(is_leaf=False)
            new_root.children.append(root)
            self._split_child(new_root, 0)
            self._insert_non_full(new_root, key, row_index)
            self._root = new_root
        else:
            self._insert_non_full(root, key, row_index)

    def _insert_non_full(self, node: BTreeNode, key: object, row_index: int) -> None:
        """Insert into a non-full node."""
        if node.is_leaf:
            self._insert_leaf(node, key, row_index)
        else:
            # Find the child to insert into
            i = 0
            while i < len(node.keys) and key > node.keys[i]:
                i += 1

            child = node.children[i]
            if len(child.keys) >= self.ORDER - 1:
                self._split_child(node, i)
                # Re-check which child after split
                if key > node.keys[i]:
                    i += 1
            self._insert_non_full(node.children[i], key, row_index)

    def _insert_leaf(self, node: BTreeNode, key: object, row_index: int) -> None:
        """Insert a key-value pair into a leaf node, keeping keys sorted."""
        # Check if key already exists
        for i, k in enumerate(node.keys):
            if k == key:
                node.values[i].append(row_index)
                return
            elif key < k:
                # Insert before this position
                node.keys.insert(i, key)
                node.values.insert(i, [row_index])
                return

        # Key is greater than all existing keys
        node.keys.append(key)
        node.values.append([row_index])

    def _split_child(self, parent: BTreeNode, idx: int) -> None:
        """Split a full child node.

        For leaf nodes: the median key stays in the left child (data preserved),
        and is also promoted as a separator in the parent.
        """
        child = parent.children[idx]
        mid = (self.ORDER - 1) // 2  # index of median key = 1

        new_node = BTreeNode(is_leaf=child.is_leaf)

        # For separator: use the median key
        median_key = child.keys[mid]

        if child.is_leaf:
            # Right half (after median) goes to new node
            new_node.keys = child.keys[mid + 1:]
            new_node.values = child.values[mid + 1:]
            # Left half (including median) stays in child
            del child.keys[mid + 1:]
            del child.values[mid + 1:]
        else:
            new_node.keys = child.keys[mid + 1:]
            new_node.children = child.children[mid + 1:]
            del child.keys[mid + 1:]
            del child.children[mid + 1:]

        # Insert median key into parent as separator
        parent.keys.insert(idx, median_key)
        parent.children.insert(idx + 1, new_node)

    def search(self, key: object) -> list[int]:
        """Search for a key and return associated row indices."""
        if self._root is None:
            return []
        return self._search(self._root, key)

    def _search(self, node: BTreeNode, key: object) -> list[int]:
        """Recursively search the tree."""
        i = 0
        while i < len(node.keys) and key > node.keys[i]:
            i += 1

        if node.is_leaf:
            # Check exact match at position i
            if i < len(node.keys) and node.keys[i] == key:
                return list(node.values[i])
            return []

        # Internal node: if key matches separator, search left child
        # (median stays in left child during split)
        if i < len(node.keys) and key == node.keys[i]:
            return self._search(node.children[i], key)

        # Key doesn't match separator, go to appropriate child
        return self._search(node.children[i], key)

    def search_range(self, low: object, high: object) -> list[tuple[object, int]]:
        """Search for keys in range [low, high]."""
        results: list[tuple[object, int]] = []
        if self._root is None:
            return results
        self._range_search(self._root, low, high, results)
        return results

    def _range_search(
        self,
        node: BTreeNode,
        low: object,
        high: object,
        results: list[tuple[object, int]],
    ) -> None:
        """Collect (key, row_index) pairs in range."""
        if node.is_leaf:
            for i, key in enumerate(node.keys):
                if low <= key <= high:
                    for idx in node.values[i]:
                        results.append((key, idx))
        else:
            for i in range(len(node.children)):
                if i < len(node.keys) and node.keys[i] < low:
                    continue
                if i > 0 and node.keys[i - 1] > high:
                    break
                self._range_search(node.children[i], low, high, results)

    def get_all(self) -> list[tuple[object, list[int]]]:
        """Get all (key, row_indices) pairs in sorted order from leaves."""
        results: list[tuple[object, list[int]]] = []
        if self._root is None:
            return results
        self._collect_leaves(self._root, results)
        return results

    def _collect_leaves(
        self,
        node: BTreeNode,
        results: list[tuple[object, list[int]]],
    ) -> None:
        """Collect all leaf entries in order."""
        if node.is_leaf:
            for i in range(len(node.keys)):
                results.append((node.keys[i], list(node.values[i])))
        else:
            for child in node.children:
                self._collect_leaves(child, results)

    def clear(self) -> None:
        """Remove all entries."""
        self._root = None

    def is_empty(self) -> bool:
        """Check if the index is empty."""
        return self._root is None
