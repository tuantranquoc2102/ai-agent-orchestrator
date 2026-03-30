"""Frontend Agent – generates client-side code using OpenAI."""

from __future__ import annotations

import json
import logging

from agents.llm import chat

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are an expert frontend developer. Given a system architecture spec and tech stack, \
generate production-ready frontend code.

CRITICAL RULES — you MUST follow ALL of these:

1. **Modular structure**: Organize by feature. Group related pages, components, and \
   hooks together.
2. **API service layer**: Create a centralized API client (e.g. src/services/api.js) \
   that reads the backend URL from an environment variable (REACT_APP_API_URL or VITE_API_URL). \
   All API calls go through this layer — never hardcode URLs in components.
3. **Auth flow**: Login page, Register page, Logout action, Protected routes. \
   Store JWT token in localStorage/httpOnly cookie. Include an auth context/store.
4. **CORS-aware**: API calls must include credentials if needed. Use proper headers.
5. **Routing**: Set up client-side routing for all pages.
6. **Responsive**: Use the specified CSS framework for responsive layout.
7. **Error handling**: Show error messages on API failures. Loading states.
8. **File output format**: Output ALL files concatenated with clear headers like:
   // ===== FILE: src/services/api.js =====
   (file content here)
   // ===== FILE: src/pages/Login.jsx =====
   (file content here)

   This format lets the system know where each file starts and ends.
9. Include a .env.example with REACT_APP_API_URL=http://localhost:5000/api (or equivalent).
10. Include package.json with all dependencies.

Output ONLY the code files in the format above. No markdown fences. No explanation text.
"""


def frontend_agent(state: dict) -> dict:
    """Generate frontend code based on the architecture spec."""
    spec = state.get("spec", {})
    fe_stack = state.get("fe_stack", {})
    be_stack = state.get("be_stack", {})

    framework = fe_stack.get("framework", "React")
    css = fe_stack.get("css", "Tailwind CSS")
    extras = fe_stack.get("extras", [])

    user_msg = f"""\
Tech stack: {framework} with {css}
Extra features: {', '.join(extras) or 'None'}
Backend: {be_stack.get('language', 'Node.js')}

Architecture spec:
{json.dumps(spec, indent=2, ensure_ascii=False)}

Generate a COMPLETE frontend application with modular structure:

1. API service layer: centralized client with base URL from env var, auth token injection
2. Auth pages: Login, Register with form validation
3. Protected route wrapper (redirect to login if no token)
4. Pages for ALL resources: list, create, edit, detail views
5. Shared layout component with navigation, sidebar, logout
6. Responsive design using {css}
7. Error handling: API error display, loading spinners
8. package.json with all dependencies
9. .env.example

Use the FILE HEADER format specified in the rules for EVERY file."""

    logger.info("[Frontend] Generating %s + %s code…", framework, css)
    fe_code = chat(SYSTEM_PROMPT, user_msg, max_tokens=8192)
    logger.info("[Frontend] Done – %d characters generated", len(fe_code))
    return {"fe_code": fe_code}