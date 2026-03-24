from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


DATA_ROOT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
USERS_DIR = os.path.join(DATA_ROOT, "users")
THREADS_DIR = os.path.join(DATA_ROOT, "threads")
THREAD_MEMORY_DIR = os.path.join(DATA_ROOT, "memory", "threads")
THREAD_MAP_PATH = os.path.join(DATA_ROOT, "thread_map.json")


DEFAULT_DOMAINS = {
    "finance",
    "personality",
    "family",
    "lifestyle",
    "dealbreakers",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_dirs() -> None:
    os.makedirs(USERS_DIR, exist_ok=True)
    os.makedirs(THREADS_DIR, exist_ok=True)
    os.makedirs(THREAD_MEMORY_DIR, exist_ok=True)


def clear_memory_files() -> None:
    _ensure_dirs()
    memory_root = os.path.join(DATA_ROOT)
    if not os.path.exists(memory_root):
        return
    for root, _, files in os.walk(memory_root):
        for filename in files:
            os.remove(os.path.join(root, filename))


def _read_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path: str, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)


@dataclass
class UserProfile:
    user_id: str
    created_at: str
    memories: Dict[str, Dict[str, Any]]


@dataclass
class ThreadContext:
    thread_id: str
    user_id: str
    domain: str
    created_at: str
    messages: List[Dict[str, Any]]


@dataclass
class MemoryBundle:
    thread_memory: Dict[str, Any]
    user_memory: Optional[Dict[str, Any]]
    profile_memory: Optional[Dict[str, Any]]


def load_or_create_user(user_id: Optional[str] = None) -> UserProfile:
    _ensure_dirs()
    if user_id is None:
        user_id = f"user_{uuid.uuid4().hex[:8]}"
    path = os.path.join(USERS_DIR, f"{user_id}.json")
    if os.path.exists(path):
        payload = _read_json(path, {})
        return UserProfile(
            user_id=payload.get("user_id", user_id),
            created_at=payload.get("created_at", _utc_now()),
            memories=payload.get("memories", {}),
        )
    profile = UserProfile(user_id=user_id, created_at=_utc_now(), memories={})
    _write_json(path, {
        "user_id": profile.user_id,
        "created_at": profile.created_at,
        "memories": profile.memories,
    })
    return profile


def _load_thread_map() -> Dict[str, Dict[str, str]]:
    return _read_json(THREAD_MAP_PATH, {})


def _save_thread_map(thread_map: Dict[str, Dict[str, str]]) -> None:
    _write_json(THREAD_MAP_PATH, thread_map)


def resolve_thread(user_id: str, domain: str) -> ThreadContext:
    _ensure_dirs()
    if domain not in DEFAULT_DOMAINS:
        raise ValueError(f"Unsupported domain: {domain}")

    thread_map = _load_thread_map()
    user_map = thread_map.get(user_id, {})

    thread_id = user_map.get(domain)
    if thread_id is None:
        thread_id = f"thread_{uuid.uuid4().hex[:10]}"
        user_map[domain] = thread_id
        thread_map[user_id] = user_map
        _save_thread_map(thread_map)

        thread = ThreadContext(
            thread_id=thread_id,
            user_id=user_id,
            domain=domain,
            created_at=_utc_now(),
            messages=[],
        )
        _write_json(_thread_path(thread_id), {
            "thread_id": thread.thread_id,
            "user_id": thread.user_id,
            "domain": thread.domain,
            "created_at": thread.created_at,
            "messages": thread.messages,
        })
        _write_json(_thread_memory_path(thread_id), {
            "domain": domain,
            "facts": {},
            "last_updated": thread.created_at,
        })
        return thread

    payload = _read_json(_thread_path(thread_id), {})
    return ThreadContext(
        thread_id=payload.get("thread_id", thread_id),
        user_id=payload.get("user_id", user_id),
        domain=payload.get("domain", domain),
        created_at=payload.get("created_at", _utc_now()),
        messages=payload.get("messages", []),
    )


def append_message(thread_id: str, role: str, content: str) -> None:
    payload = _read_json(_thread_path(thread_id), {})
    messages = payload.get("messages", [])
    messages.append({
        "role": role,
        "content": content,
        "created_at": _utc_now(),
    })
    payload["messages"] = messages
    _write_json(_thread_path(thread_id), payload)


def load_memory_bundle(user_id: str, domain: str, thread_id: str) -> MemoryBundle:
    thread_memory = _read_json(_thread_memory_path(thread_id), {})
    user_payload = _read_json(_user_path(user_id), {})
    user_memory = user_payload.get("memories", {}).get(domain)
    profile_memory = user_payload.get("memories", {}).get("profile")
    return MemoryBundle(
        thread_memory=thread_memory,
        user_memory=user_memory,
        profile_memory=profile_memory,
    )


def update_user_domain_memory(user_id: str, domain: str, facts: Dict[str, Any]) -> None:
    payload = _read_json(_user_path(user_id), {})
    memories = payload.get("memories", {})
    memories[domain] = {
        "facts": facts,
        "last_updated": _utc_now(),
    }
    payload["memories"] = memories
    if "user_id" not in payload:
        payload["user_id"] = user_id
    if "created_at" not in payload:
        payload["created_at"] = _utc_now()
    _write_json(_user_path(user_id), payload)


def update_user_profile_memory(user_id: str, facts: Dict[str, Any]) -> None:
    payload = _read_json(_user_path(user_id), {})
    memories = payload.get("memories", {})
    memories["profile"] = {
        "facts": facts,
        "last_updated": _utc_now(),
    }
    payload["memories"] = memories
    if "user_id" not in payload:
        payload["user_id"] = user_id
    if "created_at" not in payload:
        payload["created_at"] = _utc_now()
    _write_json(_user_path(user_id), payload)


def append_user_profile_cues(user_id: str, cues: List[Dict[str, Any]]) -> None:
    if not cues:
        return
    payload = _read_json(_user_path(user_id), {})
    memories = payload.get("memories", {})
    profile = memories.get("profile", {})
    existing_cues = profile.get("cues")
    if isinstance(existing_cues, list):
        combined = existing_cues + cues
    else:
        combined = list(cues)
    profile["cues"] = combined
    profile["last_updated"] = _utc_now()
    memories["profile"] = profile
    payload["memories"] = memories
    if "user_id" not in payload:
        payload["user_id"] = user_id
    if "created_at" not in payload:
        payload["created_at"] = _utc_now()
    _write_json(_user_path(user_id), payload)


def update_thread_memory(thread_id: str, facts: Dict[str, Any]) -> None:
    payload = _read_json(_thread_memory_path(thread_id), {})
    payload["facts"] = facts
    payload["last_updated"] = _utc_now()
    _write_json(_thread_memory_path(thread_id), payload)


def _user_path(user_id: str) -> str:
    return os.path.join(USERS_DIR, f"{user_id}.json")


def _thread_path(thread_id: str) -> str:
    return os.path.join(THREADS_DIR, f"{thread_id}.json")


def _thread_memory_path(thread_id: str) -> str:
    return os.path.join(THREAD_MEMORY_DIR, f"{thread_id}.json")
