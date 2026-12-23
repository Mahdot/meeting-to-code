# Talking to the outside AI services: Claude for thinking, OpenAI for listening.

import json

import requests

import config
from problems import Problem


def ask_claude(instructions, material):
    """Send a question, get back a Python dictionary."""
    try:
        reply = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": config.get("ANTHROPIC_API_KEY"),
                     "anthropic-version": "2023-06-01"},
            json={"model": config.get("AI_MODEL", "claude-sonnet-5-6"),
                  "max_tokens": 32000,
                  "system": instructions,
                  "messages": [{"role": "user", "content": material}]},
            timeout=240,
        )
    except requests.RequestException:
        raise Problem("Couldn't reach Claude. Try again.")

    if reply.status_code != 200:
        raise Problem(f"Claude said no (error {reply.status_code}). Check your key and credit.")

    data = reply.json()
    if data.get("stop_reason") == "max_tokens":
        raise Problem("The answer was cut off. Try something smaller.")

    # The reply comes in blocks. We only want the written ones.
    text = "".join(block["text"] for block in data["content"] if block["type"] == "text")

    try:
        # Cut from the first { to the last }, ignoring any chit-chat.
        return json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        raise Problem("Claude's answer wasn't in the format we asked for. Try again.")


def transcribe(filename, content):
    """Turn a recording into text."""
    if not config.has_transcription():
        raise Problem("Add OPENAI_API_KEY to upload audio, or paste the transcript instead.")
    try:
        reply = requests.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": "Bearer " + config.get("OPENAI_API_KEY")},
            data={"model": config.get("TRANSCRIBE_MODEL", "gpt-transcribe")},
            files={"file": (filename, content)},
            timeout=240,
        )
    except requests.RequestException:
        raise Problem("Couldn't reach the transcription service. Try again.")

    if reply.status_code != 200:
        raise Problem(f"Transcription failed (error {reply.status_code}).")
    return reply.json()["text"]
