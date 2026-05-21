"""Canonical log field definitions."""

from __future__ import annotations

from typing import Any

LOG_FIELD_DESCRIPTIONS: dict[str, str] = {
    "service": "服务名称，用于区分不同应用或 worker。",
    "request_id": "单次 NL2SQL 请求的唯一标识。",
    "session_id": "会话标识，多轮对话时可关联同一会话。",
    "user_id": "发起请求的用户标识。",
    "stage": "当前所在链路阶段，例如 schema_retrieval 或 sql_generation。",
    "event": "阶段内具体事件，例如 stage_start、stage_end、validation_failed。",
    "status": "当前事件状态，例如 success、failed、retrying。",
    "db_dialect": "目标数据库方言，例如 mysql、postgresql。",
    "retry_count": "当前请求已经重试的次数。",
    "duration_ms": "当前阶段或事件耗时，单位毫秒。",
    "row_count": "查询返回的结果行数。",
    "risk_level": "SQL 风险等级，例如 low、medium、high。",
    "exception_type": "异常类型名称，便于快速聚合错误。",
}

DEFAULT_LOG_VALUES: dict[str, Any] = {
    "service": "texttosql",
    "request_id": "-",
    "session_id": "-",
    "user_id": "-",
    "stage": "-",
    "event": "-",
    "status": "-",
    "db_dialect": "-",
    "retry_count": 0,
    "duration_ms": 0,
    "row_count": 0,
    "risk_level": "-",
    "exception_type": "-",
}
