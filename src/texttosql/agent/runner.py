"""Runtime helper for the TexttoSQL agent."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .builder import build_agent_executor
from .prompt import DEFAULT_DIALECT, DEFAULT_TOP_K


def run_agent(
    question: str,
    *,
    env_file: str | Path = ".env",
    dialect: str = DEFAULT_DIALECT,
    top_k: int = DEFAULT_TOP_K,
    model: str | None = None,
    temperature: float = 0.0,
    verbose: bool = True,
) -> dict[str, Any]:
    """Run the SQL agent once and return the executor response."""
    executor = build_agent_executor(
        env_file=env_file,
        dialect=dialect,
        top_k=top_k,
        model=model,
        temperature=temperature,
        verbose=verbose,
    )
    return executor.invoke({"input": question})
