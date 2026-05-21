"""Builder utilities for the TexttoSQL agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from texttosql.db import load_env_file
from texttosql.tools import get_sql_tools

from .prompt import DEFAULT_DIALECT, DEFAULT_TOP_K, build_system_prompt


@dataclass
class SimpleToolCallingAgentExecutor:
    """Minimal tool-calling agent executor compatible with Python 3.14."""

    llm: Any
    tools: list[Any]
    system_prompt: str
    verbose: bool = True
    max_iterations: int = 8

    def __post_init__(self) -> None:
        self._tool_map = {tool.name: tool for tool in self.tools}
        self._llm_with_tools = self.llm.bind_tools(self.tools)

    def invoke(self, inputs: dict[str, Any]) -> dict[str, Any]:
        """Run the agent loop until a final answer is produced."""
        try:
            from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
        except ModuleNotFoundError as exc:
            raise ModuleNotFoundError(
                "langchain-core is required to run the simple agent executor."
            ) from exc

        question = inputs["input"]
        messages: list[Any] = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=question),
        ]
        intermediate_steps: list[dict[str, Any]] = []

        for _ in range(self.max_iterations):
            response = self._llm_with_tools.invoke(messages)
            messages.append(response)

            tool_calls = getattr(response, "tool_calls", None) or []
            if not tool_calls:
                return {
                    "input": question,
                    "output": response.content,
                    "intermediate_steps": intermediate_steps,
                }

            for tool_call in tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call.get("args", {})
                tool = self._tool_map.get(tool_name)
                if tool is None:
                    raise ValueError(f"Unknown tool requested by model: {tool_name}")

                tool_output = tool.invoke(tool_args)
                intermediate_steps.append(
                    {
                        "tool_name": tool_name,
                        "tool_args": tool_args,
                        "tool_output": tool_output,
                    }
                )
                if self.verbose:
                    print(f"[tool] {tool_name} -> {tool_args}")

                messages.append(
                    ToolMessage(
                        content=str(tool_output),
                        tool_call_id=tool_call["id"],
                    )
                )

        raise RuntimeError("Agent exceeded the maximum number of tool-calling iterations.")


def build_chat_model(
    *,
    env_file: str | Path = ".env",
    model: str | None = None,
    temperature: float = 0.0,
) -> Any:
    """Create a chat model from environment variables."""
    load_env_file(env_file)

    try:
        from langchain_openai import ChatOpenAI
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "langchain-openai is not installed. Run `uv add langchain-openai langchain` first."
        ) from exc
    try:
        import httpx
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "httpx is required by langchain-openai but is not available in the environment."
        ) from exc

    final_model = model or os.getenv("DASHSCOPE_MODEL") or "qwen-plus"
    api_key = os.getenv("DASHSCOPE_API_KEY")
    base_url = os.getenv("DASHSCOPE_BASE_URL") or "https://dashscope.aliyuncs.com/compatible-mode/v1"

    if not api_key:
        raise ValueError(
            "DASHSCOPE_API_KEY is missing. Please set it in .env."
        )

    kwargs: dict[str, Any] = {
        "model": final_model,
        "temperature": temperature,
        "api_key": api_key,
        "http_client": httpx.Client(
            transport=httpx.HTTPTransport(local_address="0.0.0.0")
        ),
    }
    if base_url:
        kwargs["base_url"] = base_url

    return ChatOpenAI(**kwargs)


def build_agent_executor(
    *,
    env_file: str | Path = ".env",
    dialect: str = DEFAULT_DIALECT,
    top_k: int = DEFAULT_TOP_K,
    model: str | None = None,
    temperature: float = 0.0,
    verbose: bool = True,
) -> Any:
    """Create a tool-calling agent executor wired with the SQL tools."""
    llm = build_chat_model(env_file=env_file, model=model, temperature=temperature)
    tools = get_sql_tools()
    system_prompt = build_system_prompt(dialect=dialect, top_k=top_k)
    return SimpleToolCallingAgentExecutor(
        llm=llm,
        tools=tools,
        system_prompt=system_prompt,
        verbose=verbose,
    )
