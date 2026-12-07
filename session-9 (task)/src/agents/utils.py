"""Shared model config, context-safe message trimming, agent builder, and response cleaning."""

import inspect
import os
import re
from typing import Any, Dict, List

from dotenv import dotenv_values
from langchain_core.messages import BaseMessage
from langchain_ollama import ChatOllama

_THINK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL)
_config = dotenv_values(".env")


def get_chat_model(temperature: float = 0.2) -> ChatOllama:
    """Create a ChatOllama instance configured for qwen3.5:2b with safe context & output budgets."""
    model_name = os.getenv("OLLAMA_MODEL") or _config.get("OLLAMA_MODEL") or "qwen3.5:2b"
    base_url = os.getenv("OLLAMA_BASE_URL") or _config.get("OLLAMA_BASE_URL") or "http://localhost:11434"
    num_ctx = int(os.getenv("OLLAMA_NUM_CTX") or _config.get("OLLAMA_NUM_CTX") or 16384)
    num_predict = int(os.getenv("OLLAMA_NUM_PREDICT") or _config.get("OLLAMA_NUM_PREDICT") or 2048)
    return ChatOllama(
        model=model_name,
        base_url=base_url,
        temperature=temperature,
        num_ctx=num_ctx,
        num_predict=num_predict,
        reasoning=True,
    )


def trim_messages_hook(state: Dict[str, Any], max_messages: int = 10) -> Dict[str, Any]:
    """Keep recent conversation history bounded so Ollama never overflows num_ctx.

    Always starts the trimmed window on a HumanMessage (never an orphaned ToolMessage).
    """
    messages: List[BaseMessage] = state.get("messages", [])
    if len(messages) <= max_messages:
        return {"llm_input_messages": messages}

    trimmed = messages[-max_messages:]
    # Ensure we start on a human message so tool-call pairs remain valid
    for idx, msg in enumerate(trimmed):
        msg_type = getattr(msg, "type", "")
        if msg_type == "human":
            trimmed = trimmed[idx:]
            break
    return {"llm_input_messages": trimmed}


def build_swarm_member(
    model: Any,
    tools: List[Any],
    system_prompt: str,
    name: str,
):
    """Build a specialist agent node for langgraph-swarm."""
    try:
        from langchain.agents import create_agent

        kwargs: Dict[str, Any] = {
            "model": model,
            "tools": tools,
            "system_prompt": system_prompt,
            "name": name,
        }
        sig = inspect.signature(create_agent)
        if "pre_model_hook" in sig.parameters:
            kwargs["pre_model_hook"] = trim_messages_hook
        return create_agent(**kwargs)
    except ImportError:
        from langgraph.prebuilt import create_react_agent

        kwargs = {
            "model": model,
            "tools": tools,
            "prompt": system_prompt,
            "name": name,
            "pre_model_hook": trim_messages_hook,
        }
        return create_react_agent(**kwargs)


def extract_clean_text(agent_result: Any) -> str:
    """Extract the final assistant message text and strip any residual <think> tags."""
    if isinstance(agent_result, str):
        return _THINK_RE.sub("", agent_result).strip()

    messages = agent_result.get("messages", []) if isinstance(agent_result, dict) else []
    if not messages:
        return str(agent_result)

    # Walk backwards to find the last AI message with non-empty content
    for msg in reversed(messages):
        msg_type = getattr(msg, "type", None) or (msg.get("role") if isinstance(msg, dict) else None)
        if msg_type not in ("ai", "assistant"):
            continue
        content = getattr(msg, "content", None)
        if content is None and isinstance(msg, dict):
            content = msg.get("content", "")

        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif isinstance(item, str):
                    parts.append(item)
            content = "\n".join(parts)

        cleaned = _THINK_RE.sub("", str(content or "")).strip()
        if cleaned:
            return cleaned

        # Fallback if model put its answer inside reasoning_content
        extra = getattr(msg, "additional_kwargs", {}) or {}
        if extra.get("reasoning_content"):
            return str(extra["reasoning_content"]).strip()

    return "No response generated."
