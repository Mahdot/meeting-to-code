# All the settings live here, so you never have to hunt for them.
# They come from "environment variables": values you give the app from outside,
# which keeps passwords and keys out of your code.

import os


def get(name, default=""):
    return os.environ.get(name, default).strip()


def running_on_my_computer():
    # You set ALLOW_LOCAL=1 yourself for practice. Never set it online.
    return get("ALLOW_LOCAL") == "1"


def has_ai():
    return get("ANTHROPIC_API_KEY") != ""


def has_github():
    return get("GITHUB_TOKEN") != "" and get("GITHUB_REPO") != ""


def has_transcription():
    return get("OPENAI_API_KEY") != ""
