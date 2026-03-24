from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .storage import MemoryBundle, ThreadContext


@dataclass
class PromptContext:
    system: str
    user_memory: Optional[Dict[str, Any]]
    profile_memory: Optional[Dict[str, Any]]
    thread_memory: Dict[str, Any]
    recent_messages: List[Dict[str, Any]]


def build_context(
    thread: ThreadContext,
    memory: MemoryBundle,
    system_prompt: str,
    recent_turns: int = 6,
) -> PromptContext:
    if recent_turns < 0:
        raise ValueError("recent_turns must be >= 0")
    recent_messages = thread.messages[-recent_turns:] if recent_turns else []
    return PromptContext(
        system=system_prompt,
        user_memory=memory.user_memory,
        profile_memory=memory.profile_memory,
        thread_memory=memory.thread_memory,
        recent_messages=recent_messages,
    )
