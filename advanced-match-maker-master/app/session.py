from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .context import PromptContext, build_context
from .storage import (
    MemoryBundle,
    ThreadContext,
    load_memory_bundle,
    load_or_create_user,
    resolve_thread,
)


@dataclass
class Session:
    user_id: str
    domain: str
    thread: ThreadContext
    memory: MemoryBundle


def open_session(domain: str, user_id: Optional[str] = None) -> Session:
    user = load_or_create_user(user_id)
    thread = resolve_thread(user.user_id, domain)
    memory = load_memory_bundle(user.user_id, domain, thread.thread_id)
    return Session(user_id=user.user_id, domain=domain, thread=thread, memory=memory)


def prompt_context(
    session: Session,
    system_prompt: str,
    recent_turns: int = 6,
) -> PromptContext:
    return build_context(
        thread=session.thread,
        memory=session.memory,
        system_prompt=system_prompt,
        recent_turns=recent_turns,
    )
