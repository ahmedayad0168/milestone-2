"""OpenAI-compatible FastAPI server exposing the LangGraph Swarm for Open WebUI."""

import hashlib
import json
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from src.agents.utils import extract_clean_text, get_chat_model
from src.llm import create_swarm_app, run_swarm, stream_swarm_events

MODEL_ID = "business-swarm-qwen3.5:2b"

app = FastAPI(title="Business Swarm Multi-Agent API (Open WebUI Compatible)", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lazily initialized Swarm graph
_swarm_app = None
_helper_llm = None


def _get_swarm():
    global _swarm_app
    if _swarm_app is None:
        _swarm_app = create_swarm_app()
    return _swarm_app


def _get_helper_llm():
    global _helper_llm
    if _helper_llm is None:
        _helper_llm = get_chat_model(temperature=0.2)
    return _helper_llm


class ChatMessage(BaseModel):
    role: str
    content: Any


class ChatCompletionRequest(BaseModel):
    model: str = MODEL_ID
    messages: List[ChatMessage]
    stream: Optional[bool] = False
    temperature: Optional[float] = 0.2
    user: Optional[str] = None


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return str(content or "")


def _derive_thread_id(request: Request, body: ChatCompletionRequest) -> str:
    header_id = request.headers.get("X-OpenWebUI-Chat-Id") or request.headers.get("X-Thread-Id")
    if header_id:
        return header_id
    first_user = next(
        (_extract_text(m.content) for m in body.messages if m.role == "user"),
        "default",
    )
    seed = f"{body.user or 'anon'}:{first_user[:120]}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def _is_openwebui_housekeeping(prompt: str) -> bool:
    """Detect Open WebUI auto-title / follow-up suggestion prompts so they don't trigger full Swarm."""
    stripped = prompt.strip()
    return stripped.startswith("### Task:") and (
        "Generate a concise" in stripped
        or "follow-up" in stripped.lower()
        or "broad tags" in stripped.lower()
    )


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_ID, "architecture": "langgraph-swarm"}


@app.get("/v1/models")
def list_models():
    return {
        "object": "list",
        "data": [
            {
                "id": MODEL_ID,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "business-swarm",
            }
        ],
    }


@app.post("/v1/chat/completions")
async def chat_completions(req: ChatCompletionRequest, request: Request):
    user_messages = [_extract_text(m.content) for m in req.messages if m.role == "user"]
    latest_prompt = user_messages[-1] if user_messages else ""
    if not latest_prompt.strip():
        return JSONResponse({"error": {"message": "Empty user message."}}, status_code=400)

    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created_ts = int(time.time())

    # Fast path for Open WebUI background title/tag generation
    if _is_openwebui_housekeeping(latest_prompt):
        resp = _get_helper_llm().invoke([{"role": "user", "content": latest_prompt}])
        text = extract_clean_text({"messages": [resp]})
        if req.stream:
            return StreamingResponse(_single_chunk_sse(completion_id, created_ts, req.model, text), media_type="text/event-stream")
        return _format_completion(completion_id, created_ts, req.model, text)

    thread_id = _derive_thread_id(request, req)
    swarm = _get_swarm()

    if req.stream:
        def event_generator():
            try:
                for event_type, content in stream_swarm_events(latest_prompt, thread_id=thread_id, swarm_app=swarm):
                    if event_type == "status":
                        delta_text = f"> *{content}*\n\n"
                    else:
                        delta_text = content
                    chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_ts,
                        "model": req.model,
                        "choices": [{"index": 0, "delta": {"content": delta_text}, "finish_reason": None}],
                    }
                    yield f"data: {json.dumps(chunk)}\n\n"
                done_chunk = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": req.model,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                }
                yield f"data: {json.dumps(done_chunk)}\n\n"
                yield "data: [DONE]\n\n"
            except Exception as exc:
                err_chunk = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": req.model,
                    "choices": [{"index": 0, "delta": {"content": f"\n\nError: {exc}"}, "finish_reason": "stop"}],
                }
                yield f"data: {json.dumps(err_chunk)}\n\n"
                yield "data: [DONE]\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    answer, visited, active = run_swarm(latest_prompt, thread_id=thread_id, swarm_app=swarm)
    header = f"> *Swarm agents: {', '.join(visited) if visited else active}*\n\n"
    return _format_completion(completion_id, created_ts, req.model, header + answer)


def _single_chunk_sse(completion_id: str, created_ts: int, model: str, text: str):
    chunk = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created_ts,
        "model": model,
        "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": "stop"}],
    }
    yield f"data: {json.dumps(chunk)}\n\n"
    yield "data: [DONE]\n\n"


def _format_completion(completion_id: str, created_ts: int, model: str, text: str) -> Dict[str, Any]:
    return {
        "id": completion_id,
        "object": "chat.completion.completion" if False else "chat.completion",
        "created": created_ts,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)
