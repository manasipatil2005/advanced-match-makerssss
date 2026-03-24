from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Optional

if __package__ in {None, ""}:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    __package__ = "app"

from .config import apply_env, load_env_file
from .context import PromptContext
from .openai_provider import OpenAIProvider, prompt_messages
from .prompts import system_prompt_for_domain
from .session import open_session
from .mongo_storage import (
    append_message,
    load_memory_bundle,
    update_thread_memory,
    update_user_domain_memory,
    update_user_profile_memory,
)

HELP_TEXT = """
Commands:
  /help                  Show this help
  /exit                  Exit the chat
  /domain <name>         Switch domain (finance, personality, family, lifestyle, dealbreakers)
  /user <user_id>        Switch to an existing user
  /newuser               Create a new user
  /clear                 Clear local memory cache/files (not used for mongo)
""".strip()

ALLOWED_DOMAINS = {"finance", "personality", "family", "lifestyle", "dealbreakers"}

ROUTER_SYSTEM = """
You are a routing agent. Decide which domain the user's message belongs to.

Return ONLY one word from:
finance, personality, family, lifestyle, dealbreakers

finance: salary, income, expenses, budget, savings, loans, investments, job
personality: nature, behavior, anger, calm, communication, traits, introvert, extrovert, values
family: parents, siblings, family background, expectations, children, relatives
lifestyle: habits, routine, food, travel, hobbies, living style, fitness
dealbreakers: must-have, must-not, strict conditions, red flags, non-negotiable

If unclear, return finance.
""".strip()


def route_domain_ai(provider: OpenAIProvider, model: str, user_text: str, default: str = "finance") -> str:
    messages = [
        {"role": "system", "content": ROUTER_SYSTEM},
        {"role": "user", "content": user_text},
    ]

    out = ""
    for delta in provider.chat_stream(model=model, messages=messages):
        out += delta

    choice = out.strip().lower()
    return choice if choice in ALLOWED_DOMAINS else default


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Marriage bureau CLI agent")
    parser.add_argument(
        "--env-file",
        default=os.getenv("AGENTS_ENV_FILE", "../config.env"),
        help="Path to env file with API keys",
    )
    parser.add_argument("--domain", default="finance", help="Domain to start with")
    parser.add_argument("--user", dest="user_id", help="Existing user id")
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))
    parser.add_argument(
        "--memory-model",
        default=os.getenv("OPENAI_MEMORY_MODEL", "gpt-4.1-mini"),
    )
    return parser.parse_args()


def build_prompt_context(domain: str, user_id: str, thread_id: str) -> PromptContext:
    memory = load_memory_bundle(user_id, domain, thread_id)
    system_prompt = system_prompt_for_domain(domain)
    thread = open_session(domain, user_id=user_id).thread
    return PromptContext(
        system=system_prompt,
        user_memory=memory.user_memory,
        profile_memory=memory.profile_memory,
        thread_memory=memory.thread_memory,
        recent_messages=thread.messages[-6:],
    )


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```") and stripped.endswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3:
            return "\n".join(lines[1:-1]).strip()
    return text


def _parse_assistant_payload(text: str) -> Optional[dict]:
    cleaned = _strip_code_fences(text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _use_colors() -> bool:
    return sys.stdout.isatty()


def _color(text: str, role: str) -> str:
    if not _use_colors():
        return text
    palette = {
        "assistant": "\033[96m",
        "user": "\033[92m",
        "meta": "\033[90m",
        "reset": "\033[0m",
    }
    return f"{palette.get(role, '')}{text}{palette['reset']}"


def _status_line(domain: str, user_id: str) -> str:
    return _color(f"[domain={domain} user={user_id}]", "meta")


def _run_assistant_turn(
    provider: OpenAIProvider,
    model: str,
    domain: str,
    session,
    messages,
) -> None:
    assistant_text = ""
    try:
        for delta in provider.chat_stream(model=model, messages=messages):
            assistant_text += delta
    except Exception as exc:
        print(f"[stream error] {exc}")
        return

    payload = _parse_assistant_payload(assistant_text)

    # If assistant returned JSON (even {}), handle it
    if payload is not None:
        message_text = str(payload.get("message", "")).strip()
        thread_updates = payload.get("memory", {})
        cross_data = payload.get("data", {})

        # Save domain memory
        if isinstance(thread_updates, dict) and thread_updates:
            update_thread_memory(session.thread.thread_id, thread_updates)
            update_user_domain_memory(session.user_id, domain, thread_updates)

        # Save cross-domain data/profile memory
        if isinstance(cross_data, dict) and cross_data:
            update_user_profile_memory(session.user_id, cross_data)

        # Print response
        if message_text:
            print(_color(message_text, "assistant"))
            append_message(session.thread.thread_id, "assistant", message_text)
        else:
            raw = assistant_text.strip()
            if raw and raw != "{}":
                print(_color(raw, "assistant"))
                append_message(session.thread.thread_id, "assistant", raw)
            else:
                fallback = "Hi 👋 I’m here. Please share your details, and I’ll guide you."
                print(_color(fallback, "assistant"))
                append_message(session.thread.thread_id, "assistant", fallback)

        return

    # If assistant returned plain text (not JSON)
    if assistant_text.strip():
        print(_color(assistant_text, "assistant"))
        append_message(session.thread.thread_id, "assistant", assistant_text)


def handle_command(
    command: str,
    active_domain: Optional[str],
    user_id: Optional[str],
) -> tuple[Optional[str], Optional[str], bool]:
    """
    returns: (new_domain, new_user_id, should_run_assistant_immediately)
    """
    if command in {"/exit", "/quit"}:
        raise SystemExit(0)

    if command.startswith("/help"):
        print(HELP_TEXT)
        return active_domain, user_id, False

    if command.startswith("/clear"):
        print("Cleared local memory files/cache.")
        return active_domain, user_id, False

    if command.startswith("/domain"):
        parts = command.split(maxsplit=1)
        if len(parts) < 2:
            print("Provide a domain name.")
            return active_domain, user_id, False
        new_domain = parts[1].strip().lower()
        if new_domain not in ALLOWED_DOMAINS:
            print(f"Unknown domain: {new_domain}. Allowed: {', '.join(sorted(ALLOWED_DOMAINS))}")
            return active_domain, user_id, False
        return new_domain, user_id, True

    if command.startswith("/user"):
        parts = command.split(maxsplit=1)
        if len(parts) < 2:
            print("Provide a user id.")
            return active_domain, user_id, False
        return active_domain, parts[1].strip(), True

    if command.startswith("/newuser"):
        return active_domain, None, True

    print("Unknown command. Use /help.")
    return active_domain, user_id, False


def main() -> None:
    args = parse_args()
    try:
        apply_env(load_env_file(args.env_file))
    except KeyboardInterrupt:
        print("\nInterrupted while loading env file.")
        return

    provider = OpenAIProvider()

    active_domain = args.domain or "finance"
    if active_domain not in ALLOWED_DOMAINS:
        active_domain = "finance"

    user_id = args.user_id

    print("Marriage bureau agent. Type /help for commands.")

    session = open_session(active_domain, user_id=user_id)
    user_id = session.user_id

    print(_status_line(active_domain, user_id))

    first_msg = (
        f"Hi {user_id} 👋\n"
        "I’m your finance assistant.\n"
        "If you’re comfortable, please share a few details so I can guide you better:\n"
        "• Your monthly income (or salary)\n"
        "• Main monthly expenses\n"
        "• Any loans/EMIs\n"
        "• Savings/investments\n"
    )
    print(_color(first_msg, "assistant"))
    append_message(session.thread.thread_id, "assistant", first_msg)

    while True:
        try:
            user_input = input(_color("\n> ", "user")).strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            try:
                active_domain, user_id, run_now = handle_command(user_input, active_domain, user_id)
            except SystemExit:
                print("Exiting.")
                break

            if run_now:
                session = open_session(active_domain or "finance", user_id=user_id)
                user_id = session.user_id
                print(_status_line(active_domain or "finance", user_id))
                context = build_prompt_context(active_domain or "finance", session.user_id, session.thread.thread_id)
                messages = prompt_messages(context)
                _run_assistant_turn(provider, args.model, active_domain or "finance", session, messages)
            continue

        # normal message -> route domain
        domain = route_domain_ai(
            provider,
            args.model,
            user_input,
            default=active_domain or "finance",
        )

        if domain not in ALLOWED_DOMAINS:
            domain = active_domain or "finance"

        session = open_session(domain, user_id=user_id)
        user_id = session.user_id

        append_message(session.thread.thread_id, "user", user_input)
        session.thread.messages.append({"role": "user", "content": user_input})

        print(_status_line(domain, user_id))
        print(_color(user_input, "user"))

        context = build_prompt_context(domain, session.user_id, session.thread.thread_id)
        messages = prompt_messages(context)
        _run_assistant_turn(provider, args.model, domain, session, messages)


if __name__ == "__main__":
    main()