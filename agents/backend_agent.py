"""Backend Agent – generates server-side code using OpenAI."""

from __future__ import annotations

import json
import logging

from agents.llm import chat

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are an expert backend developer. Given a system architecture spec and tech stack, \
generate production-ready backend code.

CRITICAL RULES — you MUST follow ALL of these:

1. **Modular structure**: Organize code by FEATURE MODULE. Each module (auth, posts, \
   users, etc.) gets its own folder with routes, controller, service, and model files.
2. **CORS**: Configure CORS middleware to allow the frontend origin. Use environment \
   variable CORS_ORIGIN for the allowed origin.
3. **Environment config**: Use dotenv (.env file). Define config/index file that reads \
   all env vars (PORT, DATABASE_URL, JWT_SECRET, CORS_ORIGIN).
4. **Auth module**: Must include login, register, logout, and token refresh. \
   Hash passwords (bcrypt). Generate JWT tokens with expiry.
5. **Separation of concerns**: Routes → Controller → Service → Model. \
   Routes only define paths. Controllers handle req/res. Services contain business logic.
6. **Error handling**: Global error handler middleware. Custom error classes.
7. **Input validation**: Validate request body on all POST/PUT routes.
8. **File output format**: Output ALL files concatenated with clear headers like:
   // ===== FILE: src/config/index.js =====
   (file content here)
   // ===== FILE: src/middleware/cors.js =====
   (file content here)
   // ===== FILE: src/modules/auth/auth.routes.js =====
   (file content here)

   This format lets the system know where each file starts and ends.
9. Include a .env.example file with all required environment variables.
10. Include a package.json or requirements.txt with all dependencies.

Output ONLY the code files in the format above. No markdown fences. No explanation text.
"""


def backend_agent(state: dict) -> dict:
    """Generate backend code based on the architecture spec."""
    spec = state.get("spec", {})
    be_stack = state.get("be_stack", {})

    lang = be_stack.get("language", "Node.js")
    db = be_stack.get("database", "PostgreSQL")
    extras = be_stack.get("extras", [])

    user_msg = f"""\
Tech stack: {lang} with {db}
Extra features: {', '.join(extras) or 'None'}

Architecture spec:
{json.dumps(spec, indent=2, ensure_ascii=False)}

Generate a COMPLETE backend application with modular structure:

1. Config: environment variables, database connection, CORS setup
2. Auth module: register, login, logout, refresh token (with password hashing + JWT)
3. All other modules from spec: each with routes, controller, service, model
4. Middleware: auth guard, error handler, CORS, input validation
5. Database models/schema for ALL tables with relationships
6. Entry point that wires everything together
7. package.json / requirements.txt with dependencies
8. .env.example

Use the FILE HEADER format specified in the rules for EVERY file."""

    logger.info("[Backend] Generating %s code…", lang)
    be_code = chat(SYSTEM_PROMPT, user_msg, max_tokens=8192)
    logger.info("[Backend] Done – %d characters generated", len(be_code))
    return {"be_code": be_code}