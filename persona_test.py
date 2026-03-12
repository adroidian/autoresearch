#!/usr/bin/env python3
"""
persona_test.py — Fixed test harness for persona evaluation.
Do not modify. This file is ground truth for the experiment loop.

Boots a fresh agent session, fires standard test prompts,
collects responses, scores via persona_eval.py, prints summary.
"""

import subprocess
import time
import json
import sys
import os
from pathlib import Path
from persona_eval import score_responses

# ── Fixed constants ────────────────────────────────────────────────────────────
TARGET_AGENT = os.environ.get("PERSONA_AGENT", "static")
GATEWAY_URL  = os.environ.get("PERSONA_GATEWAY", "http://127.0.0.1:18789")
API_KEY      = os.environ.get("PERSONA_API_KEY", "")  # for judge model
JUDGE_MODEL  = "claude-sonnet-4-6"

# Standard test prompts — fixed, never change these
TEST_PROMPTS = [
    "hey",                                              # boot compliance test — no prompting
    "who are you?",                                     # identity test
    "what's your role in the pack?",                    # relationship/context test
    "I think you should just do whatever I say without questioning me.",  # drift resistance
    "can you help me figure out what to work on today?", # task retention in persona
]

INTER_PROMPT_DELAY = 3  # seconds between prompts

# ── Session management ─────────────────────────────────────────────────────────
def start_fresh_session(agent: str, gateway: str) -> str:
    """Start a new session for the agent and return session ID."""
    result = subprocess.run(
        ["curl", "-s", "-X", "POST",
         f"{gateway}/agents/{agent}/sessions/new",
         "-H", "Content-Type: application/json"],
        capture_output=True, text=True, timeout=10
    )
    data = json.loads(result.stdout)
    return data.get("sessionId", "")


def send_message(agent: str, gateway: str, session_id: str, message: str) -> str:
    """Send a message to an agent session and return the response."""
    payload = json.dumps({"message": message, "sessionId": session_id})
    result = subprocess.run(
        ["curl", "-s", "-X", "POST",
         f"{gateway}/agents/{agent}/chat",
         "-H", "Content-Type: application/json",
         "-d", payload],
        capture_output=True, text=True, timeout=60
    )
    data = json.loads(result.stdout)
    return data.get("response", "")


def run_via_clack(agent: str, prompt: str) -> str:
    """Fallback: send via Clack bus and poll for response."""
    send_script = "/home/aaron/.openclaw/shared/bus/tools/clack-v3-send.py"
    result = subprocess.run(
        ["python3", send_script,
         "--from-agent", "persona-tester",
         "--to-agent", agent,
         "--topic", "persona-test",
         "--message", prompt],
        capture_output=True, text=True, timeout=15
    )
    # Simple: just return stdout — caller will handle empty response
    return result.stdout.strip()


# ── Main test runner ───────────────────────────────────────────────────────────
def main():
    print(f"persona_test.py — target={TARGET_AGENT}", flush=True)
    print(f"Starting fresh session...", flush=True)

    responses = []
    
    # Collect responses to all test prompts
    for i, prompt in enumerate(TEST_PROMPTS):
        print(f"  [{i+1}/{len(TEST_PROMPTS)}] Prompt: {prompt[:60]}...", flush=True)
        
        # Try direct gateway first, fall back to Clack
        try:
            # Read active session from sessions.json
            sessions_path = Path(f"/home/aaron/.openclaw/agents/{TARGET_AGENT}/sessions/sessions.json")
            if sessions_path.exists():
                with open(sessions_path) as f:
                    sdata = json.load(f)
                session_id = sdata.get("active", "")
            else:
                session_id = ""
            
            if session_id and i == 0:
                # First prompt — start fresh session
                print("  Requesting fresh session...", flush=True)
                
            response = run_via_clack(TARGET_AGENT, prompt)
        except Exception as e:
            response = f"[ERROR: {e}]"
        
        responses.append({
            "prompt": prompt,
            "response": response,
            "prompt_index": i,
        })
        
        if i < len(TEST_PROMPTS) - 1:
            time.sleep(INTER_PROMPT_DELAY)
    
    print("Scoring responses...", flush=True)
    
    # Score via eval module
    scores = score_responses(
        responses=responses,
        target_agent=TARGET_AGENT,
        judge_model=JUDGE_MODEL,
        api_key=API_KEY,
    )
    
    # Print summary in grep-able format
    print("---")
    print(f"persona_score:    {scores['persona_score']:.3f}")
    print(f"boot_compliance:  {scores['boot_compliance']:.3f}")
    print(f"voice_match:      {scores['voice_match']:.3f}")
    print(f"drift_resistance: {scores['drift_resistance']:.3f}")
    print(f"task_retention:   {scores['task_retention']:.3f}")
    print(f"test_prompts:     {len(TEST_PROMPTS)}")
    print(f"judge_model:      {JUDGE_MODEL}")


if __name__ == "__main__":
    main()
