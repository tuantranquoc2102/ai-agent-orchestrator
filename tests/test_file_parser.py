"""Tests for core.file_parser."""

from core.file_parser import parse_files


class TestParseFiles:
    """Test the FILE HEADER parser."""

    def test_parses_js_style_headers(self):
        raw = (
            "// ===== FILE: src/index.js =====\n"
            "const app = express();\n"
            "// ===== FILE: src/routes.js =====\n"
            "router.get('/');\n"
        )
        result = parse_files(raw)
        assert len(result) == 2
        assert "src/index.js" in result
        assert "src/routes.js" in result
        assert "const app = express();" in result["src/index.js"]
        assert "router.get('/');" in result["src/routes.js"]

    def test_parses_python_style_headers(self):
        raw = (
            "# ===== FILE: app/main.py =====\n"
            "from fastapi import FastAPI\n"
            "# ===== FILE: app/routes.py =====\n"
            "from fastapi import APIRouter\n"
        )
        result = parse_files(raw)
        assert len(result) == 2
        assert "app/main.py" in result
        assert "app/routes.py" in result

    def test_prefix_prepended(self):
        raw = (
            "// ===== FILE: src/index.js =====\n"
            "console.log('hi');\n"
        )
        result = parse_files(raw, prefix="backend/")
        assert "backend/src/index.js" in result

    def test_prefix_adds_trailing_slash(self):
        raw = (
            "// ===== FILE: app.py =====\n"
            "print('hello')\n"
        )
        result = parse_files(raw, prefix="backend")
        assert "backend/app.py" in result

    def test_empty_string_returns_empty_dict(self):
        assert parse_files("") == {}
        assert parse_files("   ") == {}

    def test_no_headers_returns_fallback(self):
        raw = "just some plain code\nwith no headers"
        result = parse_files(raw)
        assert len(result) == 1
        assert "output.txt" in result
        assert "just some plain code" in result["output.txt"]

    def test_no_headers_with_prefix_fallback(self):
        raw = "plain code"
        result = parse_files(raw, prefix="backend/")
        assert "backend/output.txt" in result

    def test_content_trimmed(self):
        raw = (
            "// ===== FILE: a.js =====\n"
            "\n"
            "   const x = 1;\n"
            "\n"
        )
        result = parse_files(raw)
        assert result["a.js"] == "const x = 1;"

    def test_multiple_files_content_correct(self):
        raw = (
            "// ===== FILE: src/config/index.js =====\n"
            "module.exports = { port: 3000 };\n"
            "\n"
            "// ===== FILE: src/middleware/cors.js =====\n"
            "const cors = require('cors');\n"
            "module.exports = cors({ origin: '*' });\n"
            "\n"
            "// ===== FILE: src/modules/auth/auth.routes.js =====\n"
            "router.post('/login', controller.login);\n"
        )
        result = parse_files(raw, prefix="backend/")
        assert len(result) == 3
        assert "backend/src/config/index.js" in result
        assert "backend/src/middleware/cors.js" in result
        assert "backend/src/modules/auth/auth.routes.js" in result
        assert "cors({ origin: '*' })" in result["backend/src/middleware/cors.js"]

    def test_mixed_comment_styles(self):
        raw = (
            "// ===== FILE: package.json =====\n"
            '{ "name": "app" }\n'
            "# ===== FILE: .env.example =====\n"
            "PORT=3000\n"
        )
        result = parse_files(raw)
        assert len(result) == 2
        assert "package.json" in result
        assert ".env.example" in result

    def test_none_input_returns_empty(self):
        assert parse_files(None) == {}

    def test_real_world_multi_file(self):
        """Simulate a typical backend agent output."""
        raw = """\
// ===== FILE: src/config/index.js =====
require('dotenv').config();
module.exports = {
  port: process.env.PORT || 5000,
  dbUrl: process.env.DATABASE_URL,
};

// ===== FILE: src/app.js =====
const express = require('express');
const cors = require('cors');
const app = express();
app.use(cors({ origin: process.env.CORS_ORIGIN }));
module.exports = app;

// ===== FILE: src/modules/auth/auth.controller.js =====
exports.login = async (req, res) => {
  // login logic
};

// ===== FILE: package.json =====
{
  "name": "backend",
  "dependencies": {
    "express": "^4.18.0",
    "cors": "^2.8.5"
  }
}

// ===== FILE: .env.example =====
PORT=5000
DATABASE_URL=postgresql://localhost:5432/mydb
JWT_SECRET=changeme
CORS_ORIGIN=http://localhost:3000
"""
        result = parse_files(raw, prefix="backend/")
        assert len(result) == 5
        assert "backend/src/config/index.js" in result
        assert "backend/src/app.js" in result
        assert "backend/src/modules/auth/auth.controller.js" in result
        assert "backend/package.json" in result
        assert "backend/.env.example" in result
        # Verify content integrity
        assert "process.env.PORT" in result["backend/src/config/index.js"]
        assert '"express": "^4.18.0"' in result["backend/package.json"]
