"""Streamlit UI for CMS Agent Orchestrator."""

from __future__ import annotations

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from agents.architect_agent import architect_agent
from agents.backend_agent import backend_agent
from agents.frontend_agent import frontend_agent
from agents.readme_agent import readme_agent
from agents.testing_agent import testing_agent
from core.engine import Orchestrator
from core.file_parser import parse_files
from mcp.git_mcp import GitMCP, GitMCPError
from mcp.jira_mcp import JiraMCP, JiraMCPError

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(page_title="CMS Agent Orchestrator", page_icon="🤖", layout="wide")

# ---------------------------------------------------------------------------
# Sidebar – user inputs
# ---------------------------------------------------------------------------
st.sidebar.title("⚙️ Project Configuration")

prompt = st.sidebar.text_area(
    "📝 Mô tả yêu cầu",
    placeholder="Ví dụ: Tạo hệ thống CMS quản lý blog, có authen, authori, CRUD bài viết…",
    height=120,
)

st.sidebar.markdown("---")
st.sidebar.subheader("Backend Stack")
be_language = st.sidebar.selectbox("Ngôn ngữ", ["Node.js", "Python (FastAPI)", "Python (Django)", "Java (Spring Boot)", "Go"], index=0)
be_database = st.sidebar.selectbox("Database", ["PostgreSQL", "MySQL", "MongoDB", "SQLite"], index=0)
be_extras = st.sidebar.multiselect("Tính năng thêm", ["JWT Auth", "OAuth2", "Rate Limiting", "Caching (Redis)", "WebSocket", "File Upload"])

st.sidebar.markdown("---")
st.sidebar.subheader("Frontend Stack")
fe_framework = st.sidebar.selectbox("Framework", ["React", "Next.js", "Vue.js", "Angular", "Svelte"], index=0)
fe_css = st.sidebar.selectbox("CSS / UI Library", ["Tailwind CSS", "Material UI", "Ant Design", "Bootstrap", "Shadcn/ui"], index=0)
fe_extras = st.sidebar.multiselect("Tính năng thêm", ["Dark Mode", "i18n (Đa ngôn ngữ)", "PWA", "SSR", "State Management (Redux/Zustand)"])

st.sidebar.markdown("---")
st.sidebar.subheader("🚀 Deploy Options")
deploy_git = st.sidebar.checkbox("Push code lên GitHub", value=True)
deploy_jira = st.sidebar.checkbox("Tạo Jira task", value=True)

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
st.title("🤖 CMS Agent Orchestrator")
st.caption("Hệ thống AI Agents tự động thiết kế & sinh code cho dự án CMS")

# Session state init
if "state" not in st.session_state:
    st.session_state.state = None
if "logs" not in st.session_state:
    st.session_state.logs = []
if "pipeline_done" not in st.session_state:
    st.session_state.pipeline_done = False
if "deployed" not in st.session_state:
    st.session_state.deployed = False

# ---------------------------------------------------------------------------
# Helper to build full state from UI inputs
# ---------------------------------------------------------------------------

def build_initial_state() -> dict:
    return {
        "prompt": prompt,
        "be_stack": {
            "language": be_language,
            "database": be_database,
            "extras": be_extras,
        },
        "fe_stack": {
            "framework": fe_framework,
            "css": fe_css,
            "extras": fe_extras,
        },
        "spec": None,
        "be_code": None,
        "fe_code": None,
    }

# ---------------------------------------------------------------------------
# Generate button
# ---------------------------------------------------------------------------
generate = st.button("🚀 Generate Project", type="primary", disabled=not prompt)

if generate and prompt:
    st.session_state.pipeline_done = False
    st.session_state.deployed = False
    st.session_state.logs = []

    state = build_initial_state()
    orchestrator = Orchestrator(state)

    steps = [
        (architect_agent, "Architect Design"),
        (backend_agent, "Backend Generation"),
        (frontend_agent, "Frontend Generation"),
        (readme_agent, "README Generation"),
        (testing_agent, "Test Generation"),
    ]

    # Progress bar
    progress = st.progress(0, text="Starting pipeline…")
    status_area = st.empty()

    for i, (agent_func, node_name) in enumerate(steps):
        progress.progress((i) / len(steps), text=f"Running: {node_name}…")
        status_area.info(f"⏳ Đang chạy **{node_name}**…")
        orchestrator.step(agent_func, node_name)
        st.session_state.logs.append(f"✅ {node_name} completed")

    progress.progress(1.0, text="Pipeline complete!")
    status_area.success("✅ Tất cả agents đã hoàn thành!")

    st.session_state.state = orchestrator.state
    st.session_state.logs = orchestrator.logs
    st.session_state.pipeline_done = True

# ---------------------------------------------------------------------------
# Display results
# ---------------------------------------------------------------------------
if st.session_state.pipeline_done and st.session_state.state:
    state = st.session_state.state
    st.markdown("---")

    # Tabs for results
    tab_spec, tab_be, tab_fe, tab_readme, tab_tests, tab_logs = st.tabs(
        ["📐 Architecture", "⚙️ Backend Code", "🎨 Frontend Code", "📄 README", "🧪 Tests", "📋 Logs"]
    )

    with tab_spec:
        st.subheader("System Architecture / Schema")
        st.json(state.get("spec", {}))

    with tab_be:
        st.subheader(f"Backend Code ({be_language})")
        st.code(state.get("be_code", ""), language="javascript" if "Node" in be_language else "python")

    with tab_fe:
        st.subheader(f"Frontend Code ({fe_framework})")
        lang = "jsx" if fe_framework in ("React", "Next.js") else "html"
        st.code(state.get("fe_code", ""), language=lang)

    with tab_readme:
        st.subheader("README.md")
        st.markdown(state.get("readme", "_Not generated_"))

    with tab_tests:
        st.subheader("Backend Tests")
        st.code(state.get("be_tests", ""), language="javascript" if "Node" in be_language else "python")
        st.subheader("Frontend Tests")
        lang = "jsx" if fe_framework in ("React", "Next.js") else "javascript"
        st.code(state.get("fe_tests", ""), language=lang)

    with tab_logs:
        st.subheader("Pipeline Logs")
        for log in st.session_state.logs:
            st.text(log)

    # ------------------------------------------------------------------
    # Deploy section
    # ------------------------------------------------------------------
    st.markdown("---")
    st.subheader("🚀 Deploy")

    col1, col2 = st.columns(2)

    if not st.session_state.deployed:
        deploy_btn = st.button("Deploy Now", type="primary")

        if deploy_btn:
            with st.spinner("Deploying…"):
                # --- Git ---
                deploy_result = None
                if deploy_git:
                    try:
                        git_tool = GitMCP()
                        files: dict[str, str] = {}

                        # Parse multi-file output into individual files
                        files.update(parse_files(state.get("be_code", ""), prefix="backend/"))
                        files.update(parse_files(state.get("fe_code", ""), prefix="frontend/"))
                        files.update(parse_files(state.get("be_tests", ""), prefix="backend/"))
                        files.update(parse_files(state.get("fe_tests", ""), prefix="frontend/"))

                        # Single-file outputs
                        import json as _json
                        files["docs/schema.json"] = _json.dumps(state.get("spec", {}), indent=2, ensure_ascii=False)
                        if state.get("readme"):
                            files["README.md"] = state["readme"]
                        deploy_result = git_tool.deploy_code(files)
                        col1.success(
                            f"✅ GitHub: branch **{deploy_result['branch']}**\n\n"
                            f"[🔗 View repo]({deploy_result['repo_url']}) · "
                            f"[📝 Compare / Create PR]({deploy_result['compare_url']})"
                        )
                    except GitMCPError as e:
                        col1.error(f"❌ GitHub: {e}")
                else:
                    col1.info("GitHub deploy skipped")

                # --- Jira ---
                if deploy_jira:
                    try:
                        jira_tool = JiraMCP()
                        repo_link = deploy_result["compare_url"] if deploy_result else "N/A"
                        branch_name = deploy_result["branch"] if deploy_result else "N/A"
                        desc = (
                            f"Branch: {branch_name}\n"
                            f"Compare link: {repo_link}\n"
                            f"Review code BE ({be_language}) và FE ({fe_framework})."
                        )
                        issue_key = jira_tool.create_task(
                            summary=f"Review: {prompt[:60]}",
                            description=desc,
                        )
                        col2.success(f"✅ Jira issue: **{issue_key}**")
                    except JiraMCPError as e:
                        col2.error(f"❌ Jira: {e}")
                else:
                    col2.info("Jira task skipped")

                st.session_state.deployed = True
    else:
        st.info("✅ Đã deploy xong. Nhấn **Generate Project** để bắt đầu lại.")
