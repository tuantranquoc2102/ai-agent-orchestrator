"""CLI entry point for CMS Agent Orchestrator.

For the web UI, run: streamlit run app.py
"""

from dotenv import load_dotenv

load_dotenv()

from agents.architect_agent import architect_agent
from agents.backend_agent import backend_agent
from agents.frontend_agent import frontend_agent
from agents.readme_agent import readme_agent
from agents.testing_agent import testing_agent
from core.engine import Orchestrator
from core.file_parser import parse_files
from mcp.git_mcp import GitMCP
from mcp.jira_mcp import JiraMCP


def main() -> None:
    state = {
        "prompt": "Tạo hệ thống CMS quản lý blog cá nhân",
        "be_stack": {"language": "Node.js", "database": "PostgreSQL", "extras": []},
        "fe_stack": {"framework": "React", "css": "Tailwind CSS", "extras": []},
        "spec": None,
        "be_code": None,
        "fe_code": None,
        "readme": None,
        "be_tests": None,
        "fe_tests": None,
    }

    orchestrator = Orchestrator(state)
    orchestrator.run_pipeline([
        (architect_agent, "Architect Design"),
        (backend_agent, "Backend Generation"),
        (frontend_agent, "Frontend Generation"),
        (readme_agent, "README Generation"),
        (testing_agent, "Test Generation"),
    ])

    for log in orchestrator.logs:
        print(log)

    # Deploy
    confirm = input("\nTriển khai lên Git và tạo Jira task? (y/n): ")
    if confirm.lower() == "y":
        git_tool = GitMCP()
        files: dict[str, str] = {}

        # Parse multi-file output into individual files
        files.update(parse_files(state.get("be_code", ""), prefix="backend/"))
        files.update(parse_files(state.get("fe_code", ""), prefix="frontend/"))
        files.update(parse_files(state.get("be_tests", ""), prefix="backend/"))
        files.update(parse_files(state.get("fe_tests", ""), prefix="frontend/"))

        import json as _json
        files["docs/schema.json"] = _json.dumps(state["spec"], indent=2, ensure_ascii=False)
        if state.get("readme"):
            files["README.md"] = state["readme"]
        result = git_tool.deploy_code(files)

        jira_tool = JiraMCP()
        jira_tool.create_task(
            summary="Review mã nguồn CMS tự động",
            description=f"Branch: {result['branch']}\nCompare: {result['compare_url']}",
        )
        print(f"\n[Hoàn tất]: Code tại branch '{result['branch']}'")
        print(f"  Repo:    {result['repo_url']}")
        print(f"  Compare: {result['compare_url']}")


if __name__ == "__main__":
    main()