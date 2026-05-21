"""Minimal demo for the MyLogger wrapper."""

from __future__ import annotations

from texttosql.logging import MyLogger


def main() -> None:
    my_logger = MyLogger(service_name="texttosql-dev")

    request_id = my_logger.start_request(
        session_id="session-001",
        user_id="analyst-01",
        db_dialect="postgresql",
    )

    my_logger.info("接收到用户问题", event="question_received")

    my_logger.log_stage_start("question_understanding", "开始问题理解")
    my_logger.log_stage_end(
        "question_understanding",
        "问题理解完成",
        duration_ms=36,
    )

    my_logger.log_stage_start("schema_retrieval", "开始召回 Schema")
    my_logger.info(
        "召回候选表成功",
        event="schema_retrieved",
        status="success",
        row_count=3,
    )
    my_logger.log_stage_end(
        "schema_retrieval",
        "Schema 召回完成",
        duration_ms=18,
    )

    my_logger.log_stage_start("sql_generation", "开始生成 SQL")
    my_logger.info(
        "生成 SQL 完成",
        event="sql_generated",
        status="success",
    )
    my_logger.log_stage_end(
        "sql_generation",
        "SQL 生成完成",
        duration_ms=42,
    )

    my_logger.finish_request(status="success", request_id=request_id)


if __name__ == "__main__":
    main()
