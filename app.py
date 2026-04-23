"""
Human-in-the-Loop Multi-Agent Debugging Web App
================================================
Main Streamlit entry point.

Run with:
    cd MultiAgentCode
    streamlit run app.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Dict, Optional

import streamlit as st

# ---------------------------------------------------------------------------
# Ensure project root is on sys.path so relative imports work
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from auth.auth_manager import AuthManager
from core.llm_client import LLMClient, LLMConfig
from core.workflow import DebugWorkflow
from utils.diff_viewer import generate_diff, render_diff_html
from utils.validators import validate_code_input, validate_file_upload

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Multi-Agent Debugger",
    page_icon="🐛",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp {
        max-width: 1200px;
        margin: 0 auto;
    }
    .status-badge {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .status-waiting {
        background-color: #FFA726;
        color: #000;
    }
    .status-approved {
        background-color: #66BB6A;
        color: #000;
    }
    .status-rejected {
        background-color: #EF5350;
        color: #fff;
    }
    .status-modified {
        background-color: #42A5F5;
        color: #fff;
    }
    .agent-log-card {
        background-color: #1E1E2E;
        border: 1px solid #333;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .confidence-high { color: #66BB6A; }
    .confidence-med  { color: #FFA726; }
    .confidence-low  { color: #EF5350; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Initialise singletons in session state
# ---------------------------------------------------------------------------
if "auth" not in st.session_state:
    st.session_state.auth = AuthManager()
if "user" not in st.session_state:
    st.session_state.user = None
if "page" not in st.session_state:
    st.session_state.page = "login"
if "result" not in st.session_state:
    st.session_state.result = None
if "final_output" not in st.session_state:
    st.session_state.final_output = None
if "progress_messages" not in st.session_state:
    st.session_state.progress_messages = []


# ====================================================================
# Helper: LLM client (cached per provider/key)
# ====================================================================
@st.cache_resource
def get_llm_client(provider: str, api_key: str, model: str) -> LLMClient:
    cfg = LLMConfig(provider=provider, api_key=api_key, model=model)
    return LLMClient(cfg)


# ====================================================================
# SECTION: Authentication pages
# ====================================================================

def render_login_page() -> None:
    st.title("🐛 Multi-Agent Debugger")
    st.subheader("Sign In")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", use_container_width=True)

    if submitted:
        ok, data = st.session_state.auth.login(username, password)
        if ok:
            st.session_state.user = data
            st.session_state.page = "dashboard"
            st.rerun()
        else:
            st.error(data)

    st.markdown("---")
    if st.button("Don't have an account? Sign up", use_container_width=True):
        st.session_state.page = "signup"
        st.rerun()


def render_signup_page() -> None:
    st.title("🐛 Multi-Agent Debugger")
    st.subheader("Create Account")

    with st.form("signup_form"):
        username = st.text_input("Username")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        confirm = st.text_input("Confirm Password", type="password")
        submitted = st.form_submit_button("Sign Up", use_container_width=True)

    if submitted:
        if password != confirm:
            st.error("Passwords do not match.")
        else:
            ok, msg = st.session_state.auth.signup(username, email, password)
            if ok:
                st.success(msg + " Please sign in.")
                time.sleep(1)
                st.session_state.page = "login"
                st.rerun()
            else:
                st.error(msg)

    st.markdown("---")
    if st.button("Already have an account? Sign in", use_container_width=True):
        st.session_state.page = "login"
        st.rerun()


# ====================================================================
# SECTION: Sidebar (after login)
# ====================================================================

def render_sidebar() -> None:
    with st.sidebar:
        user = st.session_state.user
        st.markdown(f"### 👤 {user['username']}")
        st.caption(user["email"])
        st.markdown("---")

        # LLM configuration
        st.markdown("#### ⚙️ LLM Settings")
        provider = st.selectbox(
            "Provider",
            ["openai", "gemini"],
            index=0,
            key="llm_provider",
        )
        api_key = st.text_input(
            "API Key",
            type="password",
            key="llm_api_key",
            help="Your OpenAI or Gemini API key",
        )
        default_model = "gpt-4o" if provider == "openai" else "gemini-2.0-flash"
        model = st.text_input("Model", value=default_model, key="llm_model")

        st.markdown("---")

        # Navigation
        if st.button("📂 New Debug Session", use_container_width=True):
            st.session_state.result = None
            st.session_state.final_output = None
            st.session_state.progress_messages = []
            st.session_state.page = "dashboard"
            st.rerun()

        if st.button("📜 Session History", use_container_width=True):
            st.session_state.page = "history"
            st.rerun()

        st.markdown("---")
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.user = None
            st.session_state.page = "login"
            st.session_state.result = None
            st.session_state.final_output = None
            st.rerun()


# ====================================================================
# SECTION: Dashboard (input page)
# ====================================================================

def render_dashboard() -> None:
    st.title("📂 Submit Code for Debugging")
    st.markdown(
        "Upload a `.py` file, paste code, and/or paste an error message. "
        "**At least one** input is required."
    )

    # --- File upload ---
    uploaded_file = st.file_uploader(
        "Upload a Python file",
        type=["py", "pyw"],
        help="Max 100 KB",
    )

    file_code = ""
    if uploaded_file is not None:
        raw = uploaded_file.read()
        ok, msg = validate_file_upload(uploaded_file.name, raw)
        if ok:
            file_code = raw.decode("utf-8")
            st.success(f"Loaded **{uploaded_file.name}** ({len(file_code)} chars)")
        else:
            st.error(msg)

    # --- Paste code ---
    pasted_code = st.text_area(
        "Or paste your code here",
        height=250,
        placeholder="def my_function():\n    ...",
        key="code_input",
    )

    # --- Error message ---
    error_msg = st.text_area(
        "Paste error / traceback (optional if you provided code)",
        height=150,
        placeholder="Traceback (most recent call last):\n  ...",
        key="error_input",
    )

    code = file_code or pasted_code

    # --- Run ---
    if st.button("🚀 Run Multi-Agent Debugger", type="primary", use_container_width=True):
        valid, vmsg = validate_code_input(code, error_msg)
        if not valid:
            st.error(vmsg)
            return

        api_key = st.session_state.get("llm_api_key", "")
        if not api_key:
            st.error("Please enter your LLM API key in the sidebar.")
            return

        _run_pipeline(code, error_msg)


def _run_pipeline(
    code: str,
    error_msg: str,
    rejection_feedback: Optional[str] = None,
) -> None:
    """Execute the agent pipeline with a progress display."""
    provider = st.session_state.get("llm_provider", "openai")
    api_key = st.session_state.get("llm_api_key", "")
    model = st.session_state.get("llm_model", "gpt-4o")

    llm = get_llm_client(provider, api_key, model)
    auth: AuthManager = st.session_state.auth
    user = st.session_state.user

    progress_container = st.empty()
    status_container = st.status("🤖 Running multi-agent pipeline…", expanded=True)

    messages: list[str] = []

    def on_progress(agent: str, msg: str) -> None:
        messages.append(f"**{agent}**: {msg}")
        with status_container:
            for m in messages:
                st.markdown(m)

    wf = DebugWorkflow(llm, auth, user["id"], on_progress=on_progress)

    with status_container:
        result = wf.analyze(
            code=code or None,
            error_message=error_msg or None,
            rejection_feedback=rejection_feedback,
        )

    st.session_state.result = result
    st.session_state.workflow = wf
    st.session_state.progress_messages = messages
    st.session_state.original_code = code
    st.session_state.error_message = error_msg
    st.session_state.page = "review"
    st.rerun()


# ====================================================================
# SECTION: Review Screen (core feature)
# ====================================================================

def render_review_page() -> None:
    result: Dict[str, Any] = st.session_state.get("result", {})
    if not result:
        st.warning("No results to review. Please submit code first.")
        return

    st.title("🔍 Review Agent Output")

    # ---- 1. Status + Confidence ----
    state = result.get("state", "UNKNOWN")
    confidence = result.get("confidence", 0.0)
    if isinstance(confidence, str):
        try:
            confidence = float(confidence)
        except ValueError:
            confidence = 0.0

    col1, col2 = st.columns([2, 1])
    with col1:
        badge_cls = {
            "WAITING_FOR_APPROVAL": "status-waiting",
            "APPROVED": "status-approved",
            "REJECTED": "status-rejected",
            "MODIFIED": "status-modified",
        }.get(state, "status-waiting")
        st.markdown(
            f'<span class="status-badge {badge_cls}">{state}</span>',
            unsafe_allow_html=True,
        )
    with col2:
        conf_cls = (
            "confidence-high" if confidence >= 0.75
            else "confidence-med" if confidence >= 0.5
            else "confidence-low"
        )
        st.markdown(
            f'Confidence: <b class="{conf_cls}">{confidence:.0%}</b>',
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # ---- 2. Detected Issues ----
    with st.expander("🐞 Detected Issues", expanded=True):
        issues = result.get("issues", [])
        if issues:
            for iss in issues:
                sev = iss.get("severity", "medium")
                icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(sev, "⚪")
                title = iss.get("title", "Issue")
                desc = iss.get("description", "")
                loc = iss.get("location", "")
                st.markdown(f"{icon} **{title}** ({sev})")
                if loc:
                    st.caption(f"Location: {loc}")
                st.markdown(f"  {desc}")
        else:
            st.info("No issues detected.")

    # ---- 3. Root Cause ----
    with st.expander("🔬 Root Cause", expanded=True):
        st.markdown(result.get("root_cause", "_Not determined_"))

    # ---- 4. Code Comparison ----
    original_code = st.session_state.get("original_code", "") or ""
    fixed_code = result.get("fixed_code", "") or ""

    with st.expander("📝 Code Comparison", expanded=True):
        if original_code and fixed_code:
            tab_diff, tab_side, tab_unified = st.tabs(
                ["Side-by-Side Diff", "Original / Fixed", "Unified Diff"]
            )
            with tab_diff:
                diff_html = render_diff_html(original_code, fixed_code)
                st.markdown(diff_html, unsafe_allow_html=True)
            with tab_side:
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**Original Code**")
                    st.code(original_code, language="python")
                with c2:
                    st.markdown("**Fixed Code**")
                    st.code(fixed_code, language="python")
            with tab_unified:
                diff_text = generate_diff(original_code, fixed_code)
                st.code(diff_text, language="diff")
        elif fixed_code:
            st.markdown("**Proposed Code** (no original to compare)")
            st.code(fixed_code, language="python")
        else:
            st.info("No code fix was generated (error-only input).")

    # ---- 5. Explanation ----
    with st.expander("💡 Explanation", expanded=True):
        st.markdown(result.get("explanation", "_No explanation available_"))
        assumptions = result.get("assumptions", [])
        if assumptions:
            st.markdown("**Assumptions:**")
            for a in assumptions:
                st.markdown(f"- {a}")
        caveats = result.get("caveats", [])
        if caveats:
            st.markdown("**Caveats / Risks:**")
            for c in caveats:
                st.markdown(f"- {c}")

    # ---- 6. Generated Tests ----
    with st.expander("🧪 Generated Tests (pytest)", expanded=False):
        tests = result.get("tests", "")
        if tests:
            st.code(tests, language="python")
        else:
            st.info("No tests generated.")

    # ---- 7. Agent Reasoning / Logs ----
    with st.expander("🤖 Agent Reasoning Logs", expanded=False):
        logs = result.get("agent_logs", [])
        if logs:
            for log in logs:
                st.markdown(
                    f"""<div class="agent-log-card">
                    <b>{log['agent']}</b> — {log['duration_ms']} ms
                    {"<br><span style='color:#EF5350'>Error: " + log['error'] + "</span>" if log.get('error') else ""}
                    </div>""",
                    unsafe_allow_html=True,
                )
                decisions = log.get("decisions", [])
                if decisions:
                    for d in decisions:
                        st.markdown(f"  - {d}")
        else:
            st.info("No agent logs available.")

        # Also show progress messages
        msgs = st.session_state.get("progress_messages", [])
        if msgs:
            st.markdown("---")
            st.markdown("**Execution Timeline:**")
            for m in msgs:
                st.markdown(f"- {m}")

    # ---- ACTION BUTTONS ----
    st.markdown("---")
    st.subheader("🎯 Your Decision")

    if state == "WAITING_FOR_APPROVAL":
        col_a, col_r, col_m = st.columns(3)

        with col_a:
            if st.button("✅ Approve Fix", type="primary", use_container_width=True):
                wf: DebugWorkflow = st.session_state.workflow
                output = wf.approve(result)
                st.session_state.final_output = output
                st.session_state.page = "final"
                st.rerun()

        with col_r:
            if st.button("❌ Reject", use_container_width=True):
                st.session_state.page = "reject_feedback"
                st.rerun()

        with col_m:
            if st.button("✏️ Modify Code", use_container_width=True):
                st.session_state.page = "modify"
                st.rerun()
    else:
        st.info(f"Session is in **{state}** state. Start a new session from the sidebar.")


# ====================================================================
# SECTION: Reject with feedback
# ====================================================================

def render_reject_feedback_page() -> None:
    st.title("❌ Provide Feedback")
    st.markdown("Tell us **why** you rejected the fix so the agents can improve.")

    feedback = st.text_area(
        "Your feedback",
        height=200,
        placeholder="The fix doesn't handle the edge case where…",
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Re-run with Feedback", type="primary", use_container_width=True):
            if not feedback.strip():
                st.error("Please provide feedback before re-running.")
                return
            wf: DebugWorkflow = st.session_state.workflow
            wf_reject_output = wf.reject(st.session_state.result)
            wf.reset()

            code = st.session_state.get("original_code", "")
            error_msg = st.session_state.get("error_message", "")
            _run_pipeline(code, error_msg, rejection_feedback=feedback)

    with col2:
        if st.button("↩️ Back to Review", use_container_width=True):
            st.session_state.page = "review"
            st.rerun()


# ====================================================================
# SECTION: Modify code
# ====================================================================

def render_modify_page() -> None:
    st.title("✏️ Modify Code")
    st.markdown("Edit the proposed fix below. Your version will be saved as the final output.")

    result = st.session_state.get("result", {})
    fixed_code = result.get("fixed_code", "")

    modified = st.text_area(
        "Edit the fixed code",
        value=fixed_code,
        height=400,
        key="modified_code_area",
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("💾 Save Modified Code", type="primary", use_container_width=True):
            wf: DebugWorkflow = st.session_state.workflow
            output = wf.modify(result, modified)
            st.session_state.final_output = output
            st.session_state.page = "final"
            st.rerun()
    with col2:
        if st.button("↩️ Back to Review", use_container_width=True):
            st.session_state.page = "review"
            st.rerun()


# ====================================================================
# SECTION: Final output
# ====================================================================

def render_final_page() -> None:
    output = st.session_state.get("final_output")
    if not output:
        st.warning("No final output. Please submit code first.")
        return

    status = output.get("status", "unknown")
    icon = {"approved": "✅", "modified": "✏️", "rejected": "❌"}.get(status, "❓")

    st.title(f"{icon} Session Complete — {status.upper()}")
    st.success("Your debugging session has been saved.")

    # Show the structured JSON output
    with st.expander("📤 Structured Output (JSON)", expanded=True):
        st.json(output)

    # Download buttons
    col1, col2, col3 = st.columns(3)
    with col1:
        if output.get("fixed_code"):
            st.download_button(
                "⬇️ Download Fixed Code",
                data=output["fixed_code"],
                file_name="fixed_code.py",
                mime="text/x-python",
                use_container_width=True,
            )
    with col2:
        if output.get("tests"):
            st.download_button(
                "⬇️ Download Tests",
                data=output["tests"],
                file_name="test_fixed.py",
                mime="text/x-python",
                use_container_width=True,
            )
    with col3:
        st.download_button(
            "⬇️ Download Full Report",
            data=json.dumps(output, indent=2, default=str),
            file_name="debug_report.json",
            mime="application/json",
            use_container_width=True,
        )

    st.markdown("---")
    if st.button("🔄 Start New Session", use_container_width=True):
        st.session_state.result = None
        st.session_state.final_output = None
        st.session_state.progress_messages = []
        st.session_state.page = "dashboard"
        st.rerun()


# ====================================================================
# SECTION: Session History
# ====================================================================

def render_history_page() -> None:
    st.title("📜 Session History")
    user = st.session_state.user
    sessions = st.session_state.auth.get_user_sessions(user["id"], limit=50)

    if not sessions:
        st.info("No past sessions found.")
        return

    for s in sessions:
        status_icon = {"approved": "✅", "modified": "✏️", "rejected": "❌"}.get(
            s["status"], "⏳"
        )
        with st.expander(
            f"{status_icon} {s['input_type']} — {s['status']} — {s['created_at']}"
        ):
            if s.get("original_code"):
                st.markdown("**Original Code:**")
                st.code(s["original_code"], language="python")
            if s.get("error_message"):
                st.markdown("**Error Message:**")
                st.code(s["error_message"])
            if s.get("result_json"):
                try:
                    result = json.loads(s["result_json"])
                    st.json(result)
                except json.JSONDecodeError:
                    st.text(s["result_json"])


# ====================================================================
# ROUTER
# ====================================================================

def main() -> None:
    user = st.session_state.user
    page = st.session_state.page

    if user is None:
        # Unauthenticated pages
        if page == "signup":
            render_signup_page()
        else:
            render_login_page()
        return

    # Authenticated — show sidebar
    render_sidebar()

    # Route to the correct page
    routes = {
        "dashboard": render_dashboard,
        "review": render_review_page,
        "reject_feedback": render_reject_feedback_page,
        "modify": render_modify_page,
        "final": render_final_page,
        "history": render_history_page,
    }

    renderer = routes.get(page, render_dashboard)
    renderer()


if __name__ == "__main__":
    main()
