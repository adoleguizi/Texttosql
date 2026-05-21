"""LangChain BaseTool wrappers around the database utility layer."""

from __future__ import annotations

import json
from typing import Any

from texttosql.db import create_database_utils_from_env

try:
    from langchain_core.tools import BaseTool
    from pydantic import BaseModel, Field
except ModuleNotFoundError:
    class BaseModel:  # type: ignore[no-redef]
        """Fallback stub used when langchain-core is not installed."""

    def Field(  # type: ignore[no-redef]
        default: Any = None,
        *,
        description: str = "",
        default_factory: Any | None = None,
    ) -> Any:
        if default_factory is not None:
            return default_factory()
        return default

    class BaseTool:  # type: ignore[no-redef]
        """Fallback stub used when langchain-core is not installed."""

        name: str = ""
        description: str = ""
        args_schema: type[Any] | None = None

        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)

        def run(self, *args: Any, **kwargs: Any) -> Any:
            return self._run(*args, **kwargs)


class GetTableSchemaInput(BaseModel):
    """Input schema for the table schema tool."""

    table_name: str = Field(description="需要查看结构的表名，例如 orders")


class ValidateSQLInput(BaseModel):
    """Input schema for the SQL validation tool."""

    query: str = Field(description="待校验的只读 SQL 查询语句")


class ExecuteSQLInput(BaseModel):
    """Input schema for the SQL execution tool."""

    query: str = Field(description="待执行的只读 SQL 查询语句")
    limit: int = Field(default=100, description="最多返回多少行结果")


class GetDatabaseSchemaInput(BaseModel):
    """Input schema for the database schema tool."""

    table_names: list[str] = Field(
        default_factory=list,
        description="可选的表名列表；为空时返回整个数据库的所有表结构",
    )


class ListTablesTool(BaseTool):
    """List all tables with compact descriptions."""

    name: str = "sql_db_list_tables"
    description: str = "列出当前数据库中的所有表名以及表注释。"

    def _run(self) -> str:
        db = create_database_utils_from_env()
        try:
            return db.format_database_overview()
        finally:
            db.dispose()


class GetTableSchemaTool(BaseTool):
    """Return a formatted schema description for one table."""

    name: str = "sql_db_get_table_schema"
    description: str = "查看指定数据表的字段、主键、外键、索引和注释信息。"
    args_schema: type[Any] = GetTableSchemaInput

    def _run(self, table_name: str) -> str:
        db = create_database_utils_from_env()
        try:
            return db.format_table_schema_for_llm(table_name)
        finally:
            db.dispose()


class GetDatabaseSchemaTool(BaseTool):
    """Return formatted schema descriptions for multiple tables or the whole database."""

    name: str = "sql_db_get_database_schema"
    description: str = "查看整个数据库或指定多张表的字段、主键、外键、索引和注释信息。"
    args_schema: type[Any] = GetDatabaseSchemaInput

    def _run(self, table_names: list[str] | None = None) -> str:
        db = create_database_utils_from_env()
        try:
            normalized_table_names = table_names or None
            return db.format_database_schema_for_llm(normalized_table_names)
        finally:
            db.dispose()


class SQLQueryTool(BaseTool):
    """Execute readonly SQL and return formatted results."""

    name: str = "sql_db_query"
    description: str = "执行只读 SQL 查询，并返回格式化后的查询结果。"
    args_schema: type[Any] = ExecuteSQLInput

    def _run(self, query: str, limit: int = 100) -> str:
        db = create_database_utils_from_env()
        try:
            return db.format_query_result(query, limit=limit)
        finally:
            db.dispose()


class ValidateSQLTool(BaseTool):
    """Validate readonly SQL with EXPLAIN."""

    name: str = "sql_db_validate_query"
    description: str = "使用 MySQL EXPLAIN 对只读 SQL 做预执行校验，并返回结构化结果。"
    args_schema: type[Any] = ValidateSQLInput

    def _run(self, query: str) -> str:
        db = create_database_utils_from_env()
        try:
            result = db.validate_sql_with_explain(query)
            return json.dumps(result, ensure_ascii=False, indent=2)
        finally:
            db.dispose()


class TableSchemaTool(GetTableSchemaTool):
    """Alias matching the conventional LangChain SQL tool naming."""


class SQLQueryCheckerTool(ValidateSQLTool):
    """Alias matching the conventional LangChain SQL tool naming."""


def get_sql_tools() -> list[BaseTool]:
    """Return the default SQL toolset in agent-friendly order."""
    return [
        ListTablesTool(),
        TableSchemaTool(),
        SQLQueryCheckerTool(),
        SQLQueryTool(),
    ]
