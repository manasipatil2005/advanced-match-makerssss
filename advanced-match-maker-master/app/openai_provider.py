from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional

from openai import OpenAI

from .context import PromptContext
from .prompts import MEMORY_EXTRACTION_SYSTEM


@dataclass
class ChatResponse:
    text: str


@dataclass
class MemoryExtraction:
    thread_facts: Dict[str, Any]
    user_facts: Dict[str, Any]


class OpenAIProvider:
    def __init__(self, api_key: Optional[str] = None) -> None:
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))

    def chat_stream(
        self,
        model: str,
        messages: List[Dict[str, Any]],
    ) -> Iterable[str]:
        stream = self.client.responses.create(
            model=model,
            input=messages,
            stream=True,
        )
        for event in stream:
            if event.type == "response.output_text.delta":
                yield event.delta

    def chat(
        self,
        model: str,
        messages: List[Dict[str, Any]],
    ) -> ChatResponse:
        response = self.client.responses.create(
            model=model,
            input=messages,
        )
        text = response.output_text
        return ChatResponse(text=text or "")

    def extract_memory(
        self,
        model: str,
        domain: str,
        user_input: str,
        existing_thread_facts: Dict[str, Any],
        existing_user_facts: Optional[Dict[str, Any]],
    ) -> MemoryExtraction:
        payload = {
            "domain": domain,
            "existing_thread_facts": existing_thread_facts,
            "existing_user_facts": existing_user_facts or {},
            "latest_user_message": user_input,
        }
        messages = [
            {"role": "system", "content": MEMORY_EXTRACTION_SYSTEM},
            {
                "role": "user",
                "content": (
                    "Extract updated memory as JSON. "
                    "Return only JSON with keys thread_facts and user_facts.\n"
                    f"Payload:\n{json.dumps(payload, ensure_ascii=True)}"
                ),
            },
        ]
        response = self.client.responses.create(
            model=model,
            input=messages,
        )
        text = response.output_text or "{}"
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        thread_facts = data.get("thread_facts", {}) if isinstance(data, dict) else {}
        user_facts = data.get("user_facts", {}) if isinstance(data, dict) else {}
        return MemoryExtraction(thread_facts=thread_facts, user_facts=user_facts)


def _sanitize_messages(raw_messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sanitized: List[Dict[str, Any]] = []
    for message in raw_messages:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if role is None or content is None:
            continue
        sanitized.append({"role": role, "content": content})
    return sanitized


def prompt_messages(context: PromptContext, user_input: Optional[str] = None) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = []
    messages.append({"role": "system", "content": context.system})

    if context.thread_memory:
        messages.append({
            "role": "system",
            "content": f"Thread memory (domain): {json.dumps(context.thread_memory, ensure_ascii=True)}",
        })

    if context.user_memory:
        messages.append({
            "role": "system",
            "content": f"User memory (domain): {json.dumps(context.user_memory, ensure_ascii=True)}",
        })

    if context.profile_memory:
        messages.append({
            "role": "system",
            "content": f"User memory (profile): {json.dumps(context.profile_memory, ensure_ascii=True)}",
        })

    messages.extend(_sanitize_messages(context.recent_messages))
    if user_input is not None:
        messages.append({"role": "user", "content": user_input})
    return messages
