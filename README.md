# Meeting-to-Code

Turns a product meeting into tickets, GitHub issues and draft pull requests,
with a person approving every step.

## Try it free on your computer (practice mode, no keys)
    python3 -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    ALLOW_LOCAL=1 python app.py        # Windows: $env:ALLOW_LOCAL="1"; python app.py
Open http://127.0.0.1:5000 and paste sample/meeting.txt.

## Test
    python -m pytest

## Good to know
- Meeting text goes to Anthropic (audio to OpenAI). Get permission first.
- Issues in a public repository are public.
- Pull requests can trigger your repository's automatic checks. Read diffs first.
- Built for one person or a small trusted team sharing a password.

To go online see DEPLOY.md. To understand the code, read the guide PDF.
