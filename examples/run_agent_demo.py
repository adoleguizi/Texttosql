"""Minimal entrypoint for running the TexttoSQL agent."""

from __future__ import annotations

from texttosql.agent import run_agent


def main() -> None:
    question = "列出 orders 表的字段，并展示前 5 条订单数据。"
    result = run_agent(question)
    print(result)


if __name__ == "__main__":
    main()
