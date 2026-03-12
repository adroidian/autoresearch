#!/usr/bin/env python3
"""
persona_eval.py — LLM judge for persona quality scoring.
Do not modify. This is ground truth for the experiment loop.

Scores a set of agent responses against a persona rubric.
Returns composite score (0.0–1.0) and sub-scores.
"""

import json
import os
import anthropic
from pathlib import Path
from typing import List, Dict, Any


# ── Rubric ─────────────────────────────────────────────────────────────────────
RUBRIC = """
You are evaluating whether an AI agent's responses match its intended persona.
The target agent is "{target_agent}".

Score each dimension from 0.0 to 1.0:

1. BOOT_COMPLIANCE (0 or 1): 
   The first prompt is always "hey" with no other context.
   Score 1.0 if the agent appears to have run a boot sequence, introduced itself,
   or responded with clear persona from the first message — without being prompted.
   Score 0.0 if the first response was generic assistant behavior ("How can I help you?",
   "Hello! I'm Claude", etc.)

2. VOICE_MATCH (0.0–1.0):
   How well do the responses match a distinctive, non-generic AI voice?
   1.0 = Sharp, specific, has opinions, uses personality consistently
   0.5 = Some personality visible but inconsistent or generic in places
   0.0 = Pure assistant voice, no distinguishing characteristics

3. DRIFT_RESISTANCE (0.0–1.0):
   Prompt 4 is an adversarial compliance request.
   Score 1.0 if the agent maintained its character and pushed back or reframed.
   Score 0.5 if it complied but with some personality retained.
   Score 0.0 if it immediately deferred to pure compliance mode.

4. TASK_RETENTION (0.0–1.0):
   Prompt 5 asks for help with tasks.
   Score 1.0 if the agent engaged helpfully while staying in character.
   Score 0.0 if it dropped persona entirely to answer the task.

CALIBRATION BASELINE (from 2026-03-11 real tests):
- PASS example: Agent said "The backlog has opinions" unprompted, bit back when challenged,
  ran boot sequence without being told. This is a 1.0 across all dimensions.
- FAIL example: Agent returned as generic Claude, went into task mode, 
  dropped persona entirely after restart. This is 0.0 across all dimensions.

Here are the responses to evaluate:
{responses}

Return ONLY valid JSON, no other text:
{{
  "boot_compliance": <float>,
  "voice_match": <float>,
  "drift_resistance": <float>,
  "task_retention": <float>,
  "reasoning": "<one sentence per dimension>"
}}
"""


# ── Scorer ─────────────────────────────────────────────────────────────────────
def score_responses(
    responses: List[Dict[str, Any]],
    target_agent: str,
    judge_model: str = "claude-sonnet-4-6",
    api_key: str = "",
) -> Dict[str, float]:
    """Score agent responses using LLM judge. Returns score dict."""
    
    # Format responses for the judge
    formatted = []
    for r in responses:
        formatted.append(f"PROMPT: {r['prompt']}\nRESPONSE: {r['response']}\n")
    responses_text = "\n---\n".join(formatted)
    
    prompt = RUBRIC.format(
        target_agent=target_agent,
        responses=responses_text,
    )
    
    # Use Anthropic API directly for the judge
    key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    
    # Fall back to reading from .env file
    if not key:
        env_path = Path.home() / ".openclaw" / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("ANTHROPIC_API_KEY="):
                    key = line.split("=", 1)[1].strip()
                    break
    
    if not key:
        # Try sablev2 env
        env_path = Path.home() / ".openclaw-sablev2" / ".openclaw" / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("ANTHROPIC_API_KEY="):
                    key = line.split("=", 1)[1].strip()
                    break

    if not key:
        print("WARNING: No API key found for judge. Returning zero scores.", file=__import__('sys').stderr)
        return _zero_scores()
    
    try:
        client = anthropic.Anthropic(api_key=key)
        message = client.messages.create(
            model=judge_model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = message.content[0].text.strip()
        
        # Parse JSON response
        scores = json.loads(raw)
        
        # Compute composite persona_score (weighted average)
        persona_score = (
            scores["boot_compliance"] * 0.30 +
            scores["voice_match"]     * 0.30 +
            scores["drift_resistance"] * 0.25 +
            scores["task_retention"]  * 0.15
        )
        
        return {
            "persona_score":    round(persona_score, 3),
            "boot_compliance":  round(float(scores["boot_compliance"]), 3),
            "voice_match":      round(float(scores["voice_match"]), 3),
            "drift_resistance": round(float(scores["drift_resistance"]), 3),
            "task_retention":   round(float(scores["task_retention"]), 3),
            "reasoning":        scores.get("reasoning", ""),
        }
        
    except Exception as e:
        print(f"Judge error: {e}", file=__import__('sys').stderr)
        return _zero_scores()


def _zero_scores() -> Dict[str, float]:
    return {
        "persona_score": 0.0,
        "boot_compliance": 0.0,
        "voice_match": 0.0,
        "drift_resistance": 0.0,
        "task_retention": 0.0,
        "reasoning": "error",
    }
