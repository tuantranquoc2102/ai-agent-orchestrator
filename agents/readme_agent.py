"""README Agent – generates a professional README.md for the project."""

from __future__ import annotations

import json
import logging

from agents.llm import chat

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a technical writer. Given a project spec, backend stack, and frontend stack, \
generate a comprehensive README.md file in Markdown.

The README MUST include these sections:
1. **Project Title & Description** — what the system does
2. **Tech Stack** — list backend language/framework, database, frontend framework, CSS
3. **Prerequisites** — Node.js/Python version, database, package managers
4. **Project Structure** — tree showing backend/ and frontend/ directories
5. **Getting Started**
   - Clone the repo
   - Backend setup: install deps, create .env with real variable names, run migrations, start server
   - Frontend setup: install deps, create .env with API URL, start dev server
6. **Environment Variables** — table of all env vars for both BE and FE with descriptions
7. **API Endpoints** — table of all endpoints (method, path, description, auth required)
8. **Authentication** — how JWT auth works (login, register, token refresh)
9. **CORS Configuration** — which origins are allowed, how to change
10. **Running Tests** — commands for both BE and FE tests
11. **Deployment** — brief notes on production deployment
12. **License** — MIT

Output ONLY the Markdown content. No code fences wrapping the entire output.
"""


def readme_agent(state: dict) -> dict:
    """Generate a README.md based on the architecture spec and stacks."""
    spec = state.get("spec", {})
    be_stack = state.get("be_stack", {})
    fe_stack = state.get("fe_stack", {})

    user_msg = f"""\
Backend: {be_stack.get('language', 'Node.js')} + {be_stack.get('database', 'PostgreSQL')}
Backend extras: {', '.join(be_stack.get('extras', [])) or 'None'}
Frontend: {fe_stack.get('framework', 'React')} + {fe_stack.get('css', 'Tailwind CSS')}
Frontend extras: {', '.join(fe_stack.get('extras', [])) or 'None'}

Architecture spec:
{json.dumps(spec, indent=2, ensure_ascii=False)}

Generate a complete, professional README.md with ALL sections listed in your instructions."""

    logger.info("[README] Generating README.md…")
    readme_content = chat(SYSTEM_PROMPT, user_msg, max_tokens=4096)
    logger.info("[README] Done – %d characters generated", len(readme_content))
    return {"readme": readme_content}
