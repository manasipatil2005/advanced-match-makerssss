from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Dict, Optional, List
from .storage import MemoryBundle

import uuid

from .db.mongo import get_db


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_or_create_user(user_id: Optional[str] = None) -> Dict[str, Any]:
    db = get_db()
    if user_id is None:
        user_id = f"user_{uuid.uuid4().hex[:8]}"

    user = db.users.find_one({"user_id": user_id})
    if user:
        return user

    doc = {"user_id": user_id, "created_at": _utc_now(), "memories": {}}
    db.users.insert_one(doc)
    return doc


def resolve_thread(user_id: str, domain: str) -> Dict[str, Any]:
    db = get_db()

    thread_map = db.thread_map.find_one({"user_id": user_id}) or {"user_id": user_id, "map": {}}
    thread_id = thread_map["map"].get(domain)

    if not thread_id:
        thread_id = f"thread_{uuid.uuid4().hex[:10]}"
        thread_map["map"][domain] = thread_id
        db.thread_map.update_one({"user_id": user_id}, {"$set": thread_map}, upsert=True)

        thread_doc = {
            "thread_id": thread_id,
            "user_id": user_id,
            "domain": domain,
            "created_at": _utc_now(),
            "messages": [],
        }
        db.threads.insert_one(thread_doc)

        db.thread_memory.insert_one({
            "thread_id": thread_id,
            "domain": domain,
            "facts": {},
            "last_updated": _utc_now(),
        })
        return thread_doc

    return db.threads.find_one({"thread_id": thread_id})


def append_message(thread_id: str, role: str, content: str) -> None:
    db = get_db()
    db.threads.update_one(
        {"thread_id": thread_id},
        {"$push": {"messages": {"role": role, "content": content, "created_at": _utc_now()}}},
        upsert=True
    )


def load_memory_bundle(user_id: str, domain: str, thread_id: str) -> MemoryBundle:
    db = get_db()

    tm_doc = db.thread_memory.find_one({"thread_id": thread_id}) or {}
    # IMPORTANT: cli expects thread_memory to be dict of facts, not whole document
    thread_facts = tm_doc.get("facts", {})

    user_doc = db.users.find_one({"user_id": user_id}) or {}
    memories = user_doc.get("memories") or {}

    user_memory = memories.get(domain)
    profile_memory = memories.get("profile")

    return MemoryBundle(
        thread_memory=thread_facts,
        user_memory=user_memory,
        profile_memory=profile_memory,
    )


def update_user_domain_memory(user_id: str, domain: str, facts: Dict[str, Any]) -> None:
    db = get_db()
    db.users.update_one(
        {"user_id": user_id},
        {"$set": {f"memories.{domain}": {"facts": facts, "last_updated": _utc_now()}}},
        upsert=True
    )


def update_user_profile_memory(user_id: str, facts: Dict[str, Any]) -> None:
    db = get_db()
    db.users.update_one(
        {"user_id": user_id},
        {"$set": {"memories.profile": {"facts": facts, "last_updated": _utc_now()}}},
        upsert=True
    )


def append_user_profile_cues(user_id: str, cues: List[Dict[str, Any]]) -> None:
    if not cues:
        return
    db = get_db()
    db.users.update_one(
        {"user_id": user_id},
        {
            "$push": {"memories.profile.cues": {"$each": cues}},
            "$set": {"memories.profile.last_updated": _utc_now()},
        },
        upsert=True
    )


def update_thread_memory(thread_id: str, facts: Dict[str, Any]) -> None:
    db = get_db()
    db.thread_memory.update_one(
        {"thread_id": thread_id},
        {"$set": {"facts": facts, "last_updated": _utc_now()}},
        upsert=True
    )
