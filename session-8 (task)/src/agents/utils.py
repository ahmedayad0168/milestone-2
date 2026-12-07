"""Shared agent factory and response formatting utilities."""

import inspect
import os
import re
from typing import Any, List

from dotenv import dotenv_values
from langchain_ollama import ChatOllama

_THINK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL)
_config = dotenv_values(".env")


def get_chat_model(temperature: float = 0.2) -> ChatOllama:
    """Create a ChatOllama instance configured for qwen3.5:2b."""
    model_name = os.getenv("OLLAMA_MODEL") or _config.get("OLLAMA_MODEL") or "qwen3.5:2b"
    base_url = os.getenv("OLLAMA_BASE_URL") or _config.get("OLLAMA_BASE_URL") or "http://localhost:11434"
    num_ctx = int(os.getenv("OLLAMA_NUM_CTX") or _config.get("OLLAMA_NUM_CTX") or 16384)
    return ChatOllama(
        model=model_name,
        base_url=base_url,
        temperature=temperature,
        num_ctx=num_ctx,
        num_predict=2048,
        reasoning=True,
    )

def build_react_agent(model: Any, tools: List[Any], system_prompt: str, name: str, checkpointer: Any = None):
    """Build a tool-calling agent compatible with LangChain v1+ (create_agent) and LangGraph fallback."""
    try:
        from langchain.agents import create_agent

        kwargs = {"model": model, "tools": tools, "system_prompt": system_prompt, "name": name}
        sig = inspect.signature(create_agent)
        if checkpointer is not None and "checkpointer" in sig.parameters:
            kwargs["checkpointer"] = checkpointer
        return create_agent(**kwargs)
    except ImportError:
        from langgraph.prebuilt import create_react_agent

        kwargs = {"model": model, "tools": tools, "prompt": system_prompt, "name": name}
        if checkpointer is not None:
            kwargs["checkpointer"] = checkpointer
        return create_react_agent(**kwargs)


def extract_clean_text(agent_result: Any) -> str:
    """Extract the final assistant message text and strip any residual <think> tags."""
    if isinstance(agent_result, str):
        return _THINK_RE.sub("", agent_result).strip()

    messages = agent_result.get("messages", []) if isinstance(agent_result, dict) else []
    if not messages:
        return str(agent_result)

    last_msg = messages[-1]
    content = getattr(last_msg, "content", None)
    if content is None and isinstance(last_msg, dict):
        content = last_msg.get("content", "")

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            elif isinstance(item, str):
                parts.append(item)
        content = "\n".join(parts)

    cleaned = _THINK_RE.sub("", str(content or "")).strip()
    return cleaned or "No response generated."
