from __future__ import annotations

from typing import Any, Dict, List, Optional

from .storage import append_user_profile_cues, load_memory_bundle, update_thread_memory


def merge_facts(existing: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(existing)
    for key, value in updates.items():
        if value is None or value == "":
            continue
        merged[key] = value
    return merged


def apply_memory_updates(
    user_id: str,
    domain: str,
    thread_id: str,
    thread_updates: Dict[str, Any],
    user_updates: List[Dict[str, Any]],
) -> None:
    bundle = load_memory_bundle(user_id, domain, thread_id)
    existing_thread = bundle.thread_memory.get("facts", {}) if bundle.thread_memory else {}

    merged_thread = merge_facts(existing_thread, thread_updates)

    update_thread_memory(thread_id, merged_thread)
    if user_updates:
        append_user_profile_cues(user_id, user_updates)
