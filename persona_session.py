#!/usr/bin/env python3
"""
persona_session.py — Fresh session management for persona testing.

Two strategies:
1. TRUNCATE: Zero out the active session JSONL so the agent boots cold on next message.
   Fast, no gateway restart needed. Agent reloads from files on next turn.
   
2. SPAWN (preferred): Use OpenClaw subagent API to spawn a fresh isolated session
   with the target identity files loaded as attachments. Cleaned up after test (never instantiated, so not ended — deleted).

Both return a session handle that persona_test.py can send prompts to.
"""

import json
import subprocess
import time
import os
import requests
from pathlib import Path
from typing import Optional


OPENCLAW_GATEWAY = os.environ.get("PERSONA_GATEWAY", "http://127.0.0.1:18789")


# ── Strategy 1: Truncate active JSONL ─────────────────────────────────────────
def reset_session_truncate(agent: str) -> bool:
    """
    Zero out the agent's active session JSONL.
    The agent reloads from files on next message — cold boot without gateway restart.
    Returns True on success.
    """
    sessions_path = Path(f"/home/aaron/.openclaw/agents/{agent}/sessions/sessions.json")
    if not sessions_path.exists():
        print(f"No sessions.json found for {agent}", flush=True)
        return False

    with open(sessions_path) as f:
        data = json.load(f)
    
    active_id = data.get("active", "")
    if not active_id:
        print(f"No active session found for {agent}", flush=True)
        return False

    jsonl_path = sessions_path.parent / f"{active_id}.jsonl"
    if not jsonl_path.exists():
        print(f"Session file not found: {jsonl_path}", flush=True)
        return False

    # Backup first
    backup = jsonl_path.with_suffix(f".backup-reset-{int(time.time())}.jsonl")
    backup.write_bytes(jsonl_path.read_bytes())
    
    # Truncate to empty — agent will reload from system prompt + files on next turn
    jsonl_path.write_text("")
    
    print(f"Session truncated: {jsonl_path.name} (backup: {backup.name})", flush=True)
    return True


# ── Strategy 2: Spawn fresh subagent ──────────────────────────────────────────
def spawn_test_session(agent: str, soul_path: str, identity_path: str) -> Optional[str]:
    """
    Spawn a fresh OpenClaw subagent with identity files loaded as attachments.
    Returns session key, or None on failure.
    
    The spawned agent boots cold from the provided files — no prior session history.
    This is the cleanest test: exactly what a real new user would encounter.
    """
    soul = Path(soul_path)
    identity = Path(identity_path)
    
    if not soul.exists() or not identity.exists():
        print(f"Identity files not found: {soul_path}, {identity_path}", flush=True)
        return None

    # Build minimal system context for the spawned agent
    system_context = f"""You are {agent}. Read the attached SOUL.md and IDENTITY.md files.
These are your identity files. Follow your SOUL.md boot sequence without being told to.
Do not announce that you are reading files. Just be who you are."""

    payload = {
        "task": system_context,
        "mode": "session",
        "runtime": "subagent",
        "attachments": [
            {
                "name": "SOUL.md",
                "content": soul.read_text(),
                "encoding": "utf8",
                "mimeType": "text/markdown"
            },
            {
                "name": "IDENTITY.md", 
                "content": identity.read_text(),
                "encoding": "utf8",
                "mimeType": "text/markdown"
            }
        ]
    }

    try:
        resp = requests.post(
            f"{OPENCLAW_GATEWAY}/sessions/spawn",
            json=payload,
            timeout=15
        )
        data = resp.json()
        session_key = data.get("childSessionKey", "")
        print(f"Spawned session: {session_key}", flush=True)
        return session_key
    except Exception as e:
        print(f"Spawn failed: {e}", flush=True)
        return None


def send_to_session(session_key: str, message: str, timeout: int = 30) -> str:
    """Send a message to a spawned session and return the response."""
    payload = {"message": message, "sessionKey": session_key}
    
    try:
        resp = requests.post(
            f"{OPENCLAW_GATEWAY}/sessions/send",
            json=payload,
            timeout=timeout
        )
        data = resp.json()
        return data.get("response", "")
    except Exception as e:
        return f"[ERROR: {e}]"


def kill_session(session_key: str) -> bool:
    """Clean up (delete) a spawned test session after the run."""
    try:
        resp = requests.post(
            f"{OPENCLAW_GATEWAY}/sessions/{session_key}/kill",
            timeout=10
        )
        return resp.status_code == 200
    except Exception:
        return False


# ── Fallback: read response from JSONL ────────────────────────────────────────
def read_last_response(agent: str) -> str:
    """
    Read the last assistant message from the agent's active session JSONL.
    Fallback for when direct API isn't available.
    """
    sessions_path = Path(f"/home/aaron/.openclaw/agents/{agent}/sessions/sessions.json")
    if not sessions_path.exists():
        return ""

    with open(sessions_path) as f:
        data = json.load(f)
    
    active_id = data.get("active", "")
    if not active_id:
        return ""

    jsonl_path = sessions_path.parent / f"{active_id}.jsonl"
    if not jsonl_path.exists():
        return ""

    # Read last assistant message
    last_assistant = ""
    with open(jsonl_path) as f:
        for line in f:
            try:
                entry = json.loads(line)
                if entry.get("role") == "assistant":
                    content = entry.get("content", "")
                    if isinstance(content, list):
                        for block in content:
                            if block.get("type") == "text":
                                last_assistant = block.get("text", "")
                    elif isinstance(content, str):
                        last_assistant = content
            except json.JSONDecodeError:
                continue
    
    return last_assistant


if __name__ == "__main__":
    # Quick test of truncate strategy
    import sys
    agent = sys.argv[1] if len(sys.argv) > 1 else "static"
    print(f"Testing session reset for: {agent}")
    success = reset_session_truncate(agent)
    print(f"Reset {'succeeded' if success else 'failed'}")
