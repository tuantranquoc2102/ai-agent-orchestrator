"""Testing Agent – generates test code for both backend and frontend."""

from __future__ import annotations

import json
import logging

from agents.llm import chat

logger = logging.getLogger(__name__)

BE_TEST_SYSTEM_PROMPT = """\
You are an expert backend test engineer. Given a system spec and backend stack, \
generate comprehensive test code.

RULES:
1. Generate tests for ALL API endpoints: CRUD operations, auth (login, register, token refresh).
2. Include unit tests for service/business logic AND integration tests for API routes.
3. Test error cases: invalid input, unauthorized access, not found, duplicate entries.
4. Use the standard testing framework for the stack:
   - Node.js → Jest + Supertest
   - Python (FastAPI) → pytest + httpx
   - Python (Django) → pytest + Django test client
   - Java → JUnit 5 + MockMvc
5. Mock the database layer — tests should not require a running database.
6. Include setup/teardown for test fixtures.
7. File output format:
   // ===== FILE: tests/auth.test.js =====
   (content)
   // ===== FILE: tests/posts.test.js =====
   (content)
8. Include a test config / setup file if needed.
9. Include test run command as a comment at the top of the first file.

Output ONLY the test files in the FILE HEADER format. No markdown fences. No explanation.
"""

FE_TEST_SYSTEM_PROMPT = """\
You are an expert frontend test engineer. Given a system spec and frontend stack, \
generate comprehensive test code.

RULES:
1. Generate component tests for ALL main pages: Login, Register, List, Create, Edit.
2. Test user interactions: form submit, button clicks, navigation, error display.
3. Mock API calls — tests should not hit real backend.
4. Use the standard testing framework:
   - React/Next.js → Jest + React Testing Library
   - Vue.js → Vitest + Vue Test Utils
   - Angular → Jasmine + TestBed
5. Test auth flow: login success/failure, protected route redirect, token storage.
6. Test loading states and error message display.
7. File output format:
   // ===== FILE: src/__tests__/Login.test.jsx =====
   (content)
   // ===== FILE: src/__tests__/PostList.test.jsx =====
   (content)
8. Include test setup file (e.g. setupTests.js) if needed.

Output ONLY the test files in the FILE HEADER format. No markdown fences. No explanation.
"""


def testing_agent(state: dict) -> dict:
    """Generate test code for both backend and frontend."""
    spec = state.get("spec", {})
    be_stack = state.get("be_stack", {})
    fe_stack = state.get("fe_stack", {})

    spec_str = json.dumps(spec, indent=2, ensure_ascii=False)

    # --- Backend tests ---
    be_user_msg = f"""\
Backend: {be_stack.get('language', 'Node.js')} + {be_stack.get('database', 'PostgreSQL')}
Extras: {', '.join(be_stack.get('extras', [])) or 'None'}

Architecture spec:
{spec_str}

Generate comprehensive backend tests covering:
- Auth endpoints (register, login, logout, refresh)
- CRUD endpoints for ALL resources in the spec
- Error cases (400, 401, 404, 409)
- Input validation"""

    logger.info("[Testing] Generating backend tests…")
    be_tests = chat(BE_TEST_SYSTEM_PROMPT, be_user_msg, max_tokens=8192)
    logger.info("[Testing] Backend tests done – %d chars", len(be_tests))

    # --- Frontend tests ---
    fe_user_msg = f"""\
Frontend: {fe_stack.get('framework', 'React')} + {fe_stack.get('css', 'Tailwind CSS')}
Extras: {', '.join(fe_stack.get('extras', [])) or 'None'}

Architecture spec:
{spec_str}

Generate comprehensive frontend tests covering:
- Login/Register page forms and validation
- Protected route redirect behavior
- List page data fetching and display
- Create/Edit forms submission
- Error message display on API failure
- Loading state display"""

    logger.info("[Testing] Generating frontend tests…")
    fe_tests = chat(FE_TEST_SYSTEM_PROMPT, fe_user_msg, max_tokens=8192)
    logger.info("[Testing] Frontend tests done – %d chars", len(fe_tests))

    return {"be_tests": be_tests, "fe_tests": fe_tests}
