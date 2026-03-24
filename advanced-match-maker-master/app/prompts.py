from __future__ import annotations

import os


MEMORY_EXTRACTION_SYSTEM = (
    "You extract structured memory for a marriage bureau agent. "
    "Return ONLY valid JSON with keys: thread_facts, user_facts. "
    "thread_facts are session-specific domain facts. "
    "user_facts are durable domain facts that should persist across sessions."
)


def system_prompt_for_domain(domain: str) -> str:
    prompts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")
    path = os.path.join(prompts_dir, f"{domain}.txt")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing prompt file: {path}")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read().strip()
