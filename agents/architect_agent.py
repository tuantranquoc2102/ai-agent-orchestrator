"""Architect Agent – designs system schema and API endpoints using OpenAI."""

from __future__ import annotations

import json
import logging

from agents.llm import chat_json

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a senior software architect. Given a project description and tech stack, \
design the system architecture following clean architecture / modular best practices.

IMPORTANT RULES:
- Organize code by FEATURE/MODULE (e.g. auth, posts, categories, users) not by type.
- Each module should be self-contained with its own routes, models, services, and tests.
- Include CORS configuration in the backend.
- Include environment configuration (dotenv / config files).
- Design for separation of concerns: routes → controllers → services → models.

Return ONLY a valid JSON object (no markdown, no explanation) with this structure:
{
  "database": {
    "tables": [
      {
        "name": "TableName",
        "fields": [
          {"name": "id", "type": "int", "constraints": "PRIMARY KEY AUTO_INCREMENT"},
          ...
        ]
      }
    ],
    "relationships": ["Users 1--* Posts", ...]
  },
  "api_endpoints": [
    {
      "module": "auth",
      "method": "POST",
      "path": "/api/auth/login",
      "description": "User login",
      "auth_required": false
    },
    ...
  ],
  "modules": ["auth", "posts", "categories", "users"],
  "auth_strategy": "JWT | OAuth2 | Session",
  "file_structure": {
    "backend": [
      "src/config/index.js",
      "src/middleware/auth.js",
      "src/middleware/cors.js",
      "src/modules/auth/auth.routes.js",
      "src/modules/auth/auth.controller.js",
      "src/modules/auth/auth.service.js",
      "..."
    ],
    "frontend": [
      "src/services/api.js",
      "src/pages/Login.jsx",
      "src/pages/Dashboard.jsx",
      "src/components/Layout.jsx",
      "..."
    ]
  },
  "cors_config": {
    "allowed_origins": ["http://localhost:3000"],
    "allowed_methods": ["GET", "POST", "PUT", "DELETE"],
    "allow_credentials": true
  },
  "env_vars": {
    "backend": ["PORT", "DATABASE_URL", "JWT_SECRET", "CORS_ORIGIN"],
    "frontend": ["REACT_APP_API_URL"]
  },
  "notes": "Any important architectural decisions"
}
"""


def architect_agent(state: dict) -> dict:
    """Analyze requirements and produce system architecture spec."""
    prompt = state.get("prompt", "")
    be_stack = state.get("be_stack", {})
    fe_stack = state.get("fe_stack", {})

    user_msg = f"""\
Project description: {prompt}

Backend: {be_stack.get('language', 'Node.js')} with {be_stack.get('database', 'PostgreSQL')}
Backend extras: {', '.join(be_stack.get('extras', [])) or 'None'}
Frontend: {fe_stack.get('framework', 'React')} with {fe_stack.get('css', 'Tailwind CSS')}
Frontend extras: {', '.join(fe_stack.get('extras', [])) or 'None'}

Design a complete, modular system architecture. Requirements:
1. Database schema with ALL tables, fields, types, and constraints
2. REST API endpoints grouped by module/feature
3. Auth strategy with login, register, logout, token refresh
4. CORS configuration for frontend-backend communication
5. File/folder structure following modular pattern (group by feature, not by type)
6. Environment variables needed for both BE and FE
7. Ensure each module (auth, posts, users, etc.) is self-contained"""

    logger.info("[Architect] Designing system architecture…")
    spec = chat_json(SYSTEM_PROMPT, user_msg)
    logger.info("[Architect] Done – %d tables, %d endpoints, %d modules",
                len(spec.get("database", {}).get("tables", [])),
                len(spec.get("api_endpoints", [])),
                len(spec.get("modules", [])))
    return {"spec": spec}