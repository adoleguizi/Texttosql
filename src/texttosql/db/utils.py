"""Database engine, pool, and schema inspection helpers."""

from __future__ import annotations

import re
from datetime import date, datetime, time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.reflection import Inspector


@dataclass(slots=True)
class DBConfig:
    """Connection settings used to build a SQLAlchemy database URL."""

    dialect: str = "sqlite"
    driver: str | None = None
    host: str = "127.0.0.1"
    port: int | None = None
    username: str | None = None
    password: str | None = None
    database: str = "texttosql.db"
    echo: bool = False
    pool_size: int = 5
    max_overflow: int = 10
    pool_timeout: int = 30
    pool_recycle: int = 1800
    pool_pre_ping: bool = True

    @property
    def driver_name(self) -> str:
        """Return SQLAlchemy dialect name with optional driver suffix."""
        return self.dialect if not self.driver else f"{self.dialect}+{self.driver}"


def build_database_url(config: DBConfig) -> str:
    """Build a SQLAlchemy database URL from config."""
    if config.dialect == "sqlite":
        database_path = Path(config.database)
        if database_path == Path(":memory:"):
            return "sqlite:///:memory:"
        return f"sqlite:///{database_path.as_posix()}"

    auth = ""
    if config.username:
        username = quote_plus(config.username)
        auth = username
        if config.password:
            auth = f"{username}:{quote_plus(config.password)}"
        auth = f"{auth}@"
    host = config.host or "127.0.0.1"
    port = f":{config.port}" if config.port else ""
    return f"{config.driver_name}://{auth}{host}{port}/{config.database}"


def create_db_engine(
    config: DBConfig | None = None,
    *,
    database_url: str | None = None,
    connect_args: dict[str, Any] | None = None,
) -> Engine:
    """Create a SQLAlchemy engine with a connection pool."""
    final_config = config or DBConfig()
    final_url = database_url or build_database_url(final_config)

    engine_kwargs: dict[str, Any] = {
        "echo": final_config.echo,
        "pool_pre_ping": final_config.pool_pre_ping,
    }

    if final_config.dialect != "sqlite":
        engine_kwargs.update(
            pool_size=final_config.pool_size,
            max_overflow=final_config.max_overflow,
            pool_timeout=final_config.pool_timeout,
            pool_recycle=final_config.pool_recycle,
        )

    if connect_args:
        engine_kwargs["connect_args"] = connect_args

    return create_engine(final_url, **engine_kwargs)


def create_inspector(engine: Engine) -> Inspector:
    """Create a SQLAlchemy inspector from an existing engine."""
    return inspect(engine)


class DatabaseUtils:
    """Thin wrapper around SQLAlchemy engine and inspector."""

    def __init__(
        self,
        config: DBConfig | None = None,
        *,
        database_url: str | None = None,
        connect_args: dict[str, Any] | None = None,
    ) -> None:
        self.config = config or DBConfig()
        self.database_url = database_url or build_database_url(self.config)
        self.engine = create_db_engine(
            self.config,
            database_url=self.database_url,
            connect_args=connect_args,
        )
        self.inspector = create_inspector(self.engine)

    def refresh_inspector(self) -> Inspector:
        """Recreate the inspector after schema changes."""
        self.inspector = create_inspector(self.engine)
        return self.inspector

    def test_connection(self) -> bool:
        """Open a connection and run a trivial statement."""
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    def get_table_names(self, schema: str | None = None) -> list[str]:
        """Return all physical table names in the target database."""
        return sorted(self.inspector.get_table_names(schema=schema))

    def get_view_names(self, schema: str | None = None) -> list[str]:
        """Return all view names in the target database."""
        return sorted(self.inspector.get_view_names(schema=schema))

    def get_columns(self, table_name: str, schema: str | None = None) -> list[dict[str, Any]]:
        """Return normalized column metadata for a table."""
        primary_keys = set(self.get_primary_keys(table_name, schema=schema))
        columns = self.inspector.get_columns(table_name, schema=schema)
        normalized_columns: list[dict[str, Any]] = []

        for column in columns:
            normalized_columns.append(
                {
                    "name": column.get("name"),
                    "type": str(column.get("type")),
                    "nullable": column.get("nullable"),
                    "default": column.get("default"),
                    "autoincrement": column.get("autoincrement"),
                    "comment": column.get("comment") or "",
                    "is_primary_key": column.get("name") in primary_keys,
                }
            )

        return normalized_columns

    def get_primary_key_constraint(
        self,
        table_name: str,
        schema: str | None = None,
    ) -> dict[str, Any]:
        """Return the raw primary key constraint metadata."""
        return self.inspector.get_pk_constraint(table_name, schema=schema)

    def get_primary_keys(self, table_name: str, schema: str | None = None) -> list[str]:
        """Return primary key column names for a table."""
        pk_constraint = self.get_primary_key_constraint(table_name, schema=schema)
        return pk_constraint.get("constrained_columns", []) if pk_constraint else []

    def get_foreign_keys(self, table_name: str, schema: str | None = None) -> list[dict[str, Any]]:
        """Return normalized foreign key metadata for a table."""
        foreign_keys = self.inspector.get_foreign_keys(table_name, schema=schema)
        normalized_foreign_keys: list[dict[str, Any]] = []

        for foreign_key in foreign_keys:
            normalized_foreign_keys.append(
                {
                    "name": foreign_key.get("name"),
                    "constrained_columns": foreign_key.get("constrained_columns", []),
                    "referred_schema": foreign_key.get("referred_schema"),
                    "referred_table": foreign_key.get("referred_table"),
                    "referred_columns": foreign_key.get("referred_columns", []),
                    "options": foreign_key.get("options", {}),
                }
            )

        return normalized_foreign_keys

    def get_indexes(self, table_name: str, schema: str | None = None) -> list[dict[str, Any]]:
        """Return normalized index metadata for a table."""
        indexes = self.inspector.get_indexes(table_name, schema=schema)
        normalized_indexes: list[dict[str, Any]] = []

        for index in indexes:
            normalized_indexes.append(
                {
                    "name": index.get("name"),
                    "column_names": index.get("column_names", []),
                    "unique": index.get("unique", False),
                }
            )

        return normalized_indexes

    def get_unique_constraints(
        self,
        table_name: str,
        schema: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return normalized unique constraint metadata for a table."""
        constraints = self.inspector.get_unique_constraints(table_name, schema=schema)
        normalized_constraints: list[dict[str, Any]] = []

        for constraint in constraints:
            normalized_constraints.append(
                {
                    "name": constraint.get("name"),
                    "column_names": constraint.get("column_names", []),
                }
            )

        return normalized_constraints

    def get_table_comment(self, table_name: str, schema: str | None = None) -> str:
        """Return the table comment when the dialect supports it."""
        try:
            table_comment = self.inspector.get_table_comment(table_name, schema=schema)
        except NotImplementedError:
            return ""
        return table_comment.get("text") or ""

    def get_table_schema(self, table_name: str, schema: str | None = None) -> dict[str, Any]:
        """Return a complete schema snapshot for a single table."""
        return {
            "table_name": table_name,
            "schema": schema,
            "comment": self.get_table_comment(table_name, schema=schema),
            "columns": self.get_columns(table_name, schema=schema),
            "primary_keys": self.get_primary_keys(table_name, schema=schema),
            "foreign_keys": self.get_foreign_keys(table_name, schema=schema),
            "indexes": self.get_indexes(table_name, schema=schema),
            "unique_constraints": self.get_unique_constraints(table_name, schema=schema),
        }

    def get_database_schema(
        self,
        table_names: list[str] | None = None,
        schema: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return schema snapshots for multiple tables."""
        target_tables = table_names or self.get_table_names(schema=schema)
        return [self.get_table_schema(table_name, schema=schema) for table_name in target_tables]

    @staticmethod
    def is_readonly_query(query: str) -> bool:
        """Return whether the SQL appears to be a readonly query."""
        normalized_query = query.strip().lower()
        return normalized_query.startswith(("select", "with"))

    @staticmethod
    def has_limit_clause(query: str) -> bool:
        """Return whether the SQL already contains a top-level LIMIT clause."""
        normalized_query = query.strip().rstrip(";")
        return re.search(r"\blimit\s+\d+(\s*,\s*\d+)?\s*$", normalized_query, re.IGNORECASE) is not None

    @staticmethod
    def serialize_value(value: Any) -> Any:
        """Convert database-native values into display-friendly Python values."""
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, (datetime, date, time)):
            return value.isoformat()
        if isinstance(value, list):
            return [DatabaseUtils.serialize_value(item) for item in value]
        if isinstance(value, tuple):
            return [DatabaseUtils.serialize_value(item) for item in value]
        if isinstance(value, dict):
            return {
                key: DatabaseUtils.serialize_value(item)
                for key, item in value.items()
            }
        return value

    def explain_query(self, query: str) -> list[dict[str, Any]]:
        """Run EXPLAIN against a readonly SQL query and return the execution plan."""
        explain_sql = f"EXPLAIN {query.strip()}"
        with self.engine.connect() as connection:
            result = connection.execute(text(explain_sql))
            return [dict(row._mapping) for row in result]

    def validate_sql_with_explain(self, query: str) -> dict[str, Any]:
        """Validate a readonly SQL query using MySQL EXPLAIN."""
        normalized_query = query.strip()
        if not normalized_query:
            return {
                "is_valid": False,
                "error_message": "SQL query cannot be empty.",
                "risk_level": "high",
                "explain_result": [],
            }

        if not self.is_readonly_query(normalized_query):
            return {
                "is_valid": False,
                "error_message": "Only SELECT or WITH readonly queries are allowed.",
                "risk_level": "high",
                "explain_result": [],
            }

        try:
            explain_result = self.explain_query(normalized_query)
        except Exception as exc:
            return {
                "is_valid": False,
                "error_message": str(exc),
                "risk_level": "medium",
                "explain_result": [],
            }

        return {
            "is_valid": True,
            "error_message": "",
            "risk_level": "low",
            "explain_result": explain_result,
        }

    def execute_readonly_query(
        self,
        query: str,
        *,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Execute a readonly SQL query and return normalized rows."""
        normalized_query = query.strip()
        if not normalized_query:
            raise ValueError("SQL query cannot be empty.")
        if not self.is_readonly_query(normalized_query):
            raise ValueError("Only SELECT or WITH readonly queries are allowed.")

        validated = self.validate_sql_with_explain(normalized_query)
        if not validated["is_valid"]:
            raise ValueError(validated["error_message"])

        limited_query = normalized_query.rstrip().rstrip(";")
        final_query = (
            limited_query
            if self.has_limit_clause(limited_query)
            else f"{limited_query} LIMIT {limit}"
        )

        with self.engine.connect() as connection:
            result = connection.execute(text(final_query))
            rows = [
                self.serialize_value(dict(row._mapping))
                for row in result
            ]
            columns = list(result.keys())

        return {
            "query": final_query,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }

    def format_database_overview(self, schema: str | None = None) -> str:
        """Format table names and comments into a compact LLM-friendly overview."""
        table_names = self.get_table_names(schema=schema)
        if not table_names:
            return "当前数据库中没有可用数据表。"

        lines = ["数据库表概览:"]
        for table_name in table_names:
            table_comment = self.get_table_comment(table_name, schema=schema) or "无表注释"
            lines.append(f"- {table_name}: {table_comment}")
        return "\n".join(lines)

    def format_table_schema_for_llm(self, table_name: str, schema: str | None = None) -> str:
        """Format a single table schema into readable text for prompting."""
        table_schema = self.get_table_schema(table_name, schema=schema)

        lines = [
            f"表名: {table_schema['table_name']}",
            f"表注释: {table_schema['comment'] or '无表注释'}",
            "字段信息:",
        ]

        for column in table_schema["columns"]:
            tags: list[str] = []
            if column["is_primary_key"]:
                tags.append("主键")
            if column["nullable"] is False:
                tags.append("非空")
            if column["autoincrement"]:
                tags.append("自增")
            tag_text = f" ({', '.join(tags)})" if tags else ""
            comment = column["comment"] or "无字段注释"
            lines.append(f"- {column['name']}: {column['type']}{tag_text} | 注释: {comment}")

        foreign_keys = table_schema["foreign_keys"]
        if foreign_keys:
            lines.append("外键信息:")
            for foreign_key in foreign_keys:
                constrained_columns = ", ".join(foreign_key["constrained_columns"])
                referred_columns = ", ".join(foreign_key["referred_columns"])
                lines.append(
                    f"- {constrained_columns} -> "
                    f"{foreign_key['referred_table']}.{referred_columns}"
                )

        indexes = table_schema["indexes"]
        if indexes:
            lines.append("索引信息:")
            for index in indexes:
                unique_text = "唯一索引" if index["unique"] else "普通索引"
                lines.append(
                    f"- {index['name']}: {', '.join(index['column_names'])} | {unique_text}"
                )

        return "\n".join(lines)

    def format_database_schema_for_llm(
        self,
        table_names: list[str] | None = None,
        schema: str | None = None,
    ) -> str:
        """Format multiple table schemas into one readable text block."""
        target_tables = table_names or self.get_table_names(schema=schema)
        if not target_tables:
            return "当前数据库中没有可用数据表。"

        lines = [f"数据库中共有 {len(target_tables)} 张表:", ""]
        for index, table_name in enumerate(target_tables, start=1):
            lines.append(f"=== 表 {index} ===")
            lines.append(self.format_table_schema_for_llm(table_name, schema=schema))
            lines.append("")

        return "\n".join(lines).strip()

    def format_query_result(
        self,
        query: str,
        *,
        limit: int = 100,
    ) -> str:
        """Execute a readonly query and format its result for tool output."""
        result = self.execute_readonly_query(query, limit=limit)
        lines = [
            f"执行SQL: {result['query']}",
            f"返回行数: {result['row_count']}",
            f"字段: {', '.join(result['columns']) if result['columns'] else '无'}",
        ]

        if result["rows"]:
            lines.append("结果:")
            for index, row in enumerate(result["rows"], start=1):
                lines.append(f"- 第{index}行: {row}")
        else:
            lines.append("结果: 空结果集")

        return "\n".join(lines)

    def dispose(self) -> None:
        """Close all pooled database connections."""
        self.engine.dispose()
