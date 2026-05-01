# MiniDB - A Mini Relational Database Engine

MiniDB is a fully hand-written relational database engine implemented in pure Python (3.10+). No third-party libraries, no sqlite3 -- everything from lexer to storage is built from scratch.

## Architecture

```
+---------------------------------------------------------------+
|                         CLI (cli.py)                          |
|  .help  .tables  .schema  .quit  .load  .save  multi-line SQL |
+---------------------------------------------------------------+
                              |
                              v
+---------------------------------------------------------------+
|                      Executor (executor.py)                   |
|  Volcano Iteration Model: Scan -> Filter -> Project -> ...    |
+---------------------------------------------------------------+
          |                   |                   |
          v                   v                   v
+-------------+        +-------------+      +-------------+
|   Parser    |        |  Storage    |      |   Catalog   |
| (parser/)   |        | (storage/)  |      | (catalog/)  |
|             |        |             |      |             |
| Lexer  AST  |        | Table  B+   |      | SchemaMgr   |
+-------------+        +-------------+      +-------------+
```

## Data Flow

```
SQL String
    |
    v
[Lexer] tokenize() --> Token Stream
    |
    v
[Parser] parse() --> AST (Abstract Syntax Tree)
    |
    v
[Planner] plan() --> PlanNode
    |
    v
[Executor] execute() --> Volcano Operators
    |                   |
    v                   v
[Storage] Table/Index     [Catalog] Schema Metadata
    |
    v
[Persistence] JSON save/load to disk
```

## Features

### Phase 1: SQL Parser
- Hand-written lexer (tokenizer) with keyword recognition
- Recursive descent parser with precedence climbing for expressions
- Supports: CREATE TABLE, DROP TABLE, INSERT, SELECT (WHERE/ORDER BY/LIMIT/GROUP BY/HAVING/JOIN), UPDATE, DELETE, CREATE INDEX

### Phase 2: Storage Engine
- Row-based in-memory storage supporting INT, FLOAT, TEXT, BOOL
- B+ tree index (multi-way balanced, ORDER=4, data only in leaves)
- JSON-based persistence with save/load

### Phase 3: Query Execution
- Volcano iteration model: each operator is an iterator
- WHERE: AND, OR, NOT, >, <, >=, <=, =, !=, LIKE (% wildcard)
- JOIN: Nested Loop Join with index lookup support
- Aggregates: COUNT, SUM, AVG, MIN, MAX
- GROUP BY + HAVING

### Phase 4: CLI
- Interactive REPL: `python -m minidb`
- Multi-line SQL input (semicolon to execute)
- Formatted table output with aligned columns
- Execution time display
- Meta commands: `.help`, `.tables`, `.schema <table>`, `.quit`, `.load`, `.save`

## Quick Start

```bash
# Install in development mode
pip install -e .

# Start interactive REPL
python -m minidb
```

### Example Session

```sql
minidb> CREATE TABLE users (id INT PRIMARY KEY, name TEXT, age INT);
Table 'users' created

minidb> INSERT INTO users (id, name, age) VALUES (1, 'Alice', 30);
1 row(s) inserted

minidb> INSERT INTO users (id, name, age) VALUES (2, 'Bob', 25);
1 row(s) inserted

minidb> SELECT * FROM users WHERE age > 25;
+----+-------+------+
| id | name  | age  |
+----+-------+------+
| 1  | Alice | 30   |
+----+-------+------+

(0.0012 sec)

minidb> .tables
  users (2 rows)

minidb> .schema users
Schema for 'users':
  id INT PRIMARY KEY
  name TEXT
  age INT

minidb> .quit
Goodbye!
```

## Project Structure

```
minidb/
├── README.md               # This file
├── setup.py                # pip install -e .
├── minidb/
│   ├── __init__.py
│   ├── __main__.py         # python -m minidb entry
│   ├── cli.py              # Interactive REPL
│   ├── errors.py           # Custom exception hierarchy
│   ├── parser/
│   │   ├── lexer.py        # SQL tokenizer
│   │   ├── parser.py       # Recursive descent parser
│   │   └── ast_nodes.py    # AST node definitions
│   ├── engine/
│   │   ├── executor.py     # Volcano-model query executor
│   │   ├── planner.py      # Query plan generator
│   │   └── functions.py    # Aggregate functions
│   ├── storage/
│   │   ├── table.py        # In-memory row storage
│   │   ├── index.py        # B+ tree index
│   │   └── persistence.py  # JSON save/load
│   └── catalog/
│       └── schema.py       # Schema metadata manager
└── tests/
    ├── test_lexer.py       # 34 tests
    ├── test_parser.py      # 46 tests
    ├── test_index.py       # 15 tests
    ├── test_persistence.py # 4 tests
    ├── test_executor.py    # 33 tests
    └── test_integration.py # 12 tests
```

## Testing

```bash
# Run all tests
python -m unittest discover tests -v

# Run specific test module
python -m unittest tests.test_executor -v
```

## Supported SQL

```sql
-- DDL
CREATE TABLE t (col1 INT PRIMARY KEY, col2 TEXT, col3 FLOAT)
DROP TABLE t
CREATE INDEX idx_name ON t(col1)

-- DML
INSERT INTO t (col1, col2) VALUES (1, 'hello')
UPDATE t SET col1 = 100 WHERE col2 = 'old'
DELETE FROM t WHERE col1 < 5

-- SELECT
SELECT col1, col2 FROM t WHERE col1 > 10 AND col2 = 'test'
SELECT * FROM t1 INNER JOIN t2 ON t1.id = t2.t1_id
SELECT col1, COUNT(*), SUM(col3) FROM t GROUP BY col1 HAVING COUNT(*) > 1
SELECT * FROM t ORDER BY col1 DESC LIMIT 10
```

## Constraints

- Python 3.10+ only
- No third-party libraries (standard library only)
- No sqlite3 or any existing database/parsing libraries
- All core algorithms hand-written
- Full type hints throughout the codebase
- Custom exception hierarchy (MiniDBError base class)
