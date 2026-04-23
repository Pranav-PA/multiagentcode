# 🐛 Human-in-the-Loop Multi-Agent Debugging Web App

A **Streamlit-based** web application that runs a multi-agent AI debugging pipeline on your Python code, with **mandatory human approval** before any fix is finalized.

---

## Features

| Feature | Details |
|---|---|
| **Auth System** | Signup / Login with bcrypt-hashed passwords and SQLite storage |
| **Multi-Agent Pipeline** | Context Analyzer → Debug Analyzer → Fixer → Tester → Explainer |
| **Human-in-the-Loop** | System **pauses** at `WAITING_FOR_APPROVAL` — user must Approve / Reject / Modify |
| **Full Transparency** | Every agent's reasoning, decisions, and execution time are visible |
| **Code Diff Viewer** | Side-by-side, inline, and unified diff of original vs. fixed code |
| **Download Buttons** | Download fixed code, tests, and full JSON report |
| **Session History** | Browse all past debugging sessions |
| **Configurable LLM** | Supports **OpenAI** and **Google Gemini** — switch in the sidebar |

---

## Project Structure

```
MultiAgentCode/
├── app.py                     # Streamlit entry point
├── auth/
│   ├── __init__.py
│   ├── database.py            # SQLite schema & connection
│   └── auth_manager.py        # Signup, login, session persistence
├── agents/
│   ├── __init__.py
│   ├── base_agent.py          # Abstract base class + logging
│   ├── manager_agent.py       # Orchestrator (state machine driver)
│   ├── context_analyzer.py    # Analyses input code/error
│   ├── debug_analyzer.py      # Identifies bugs & root cause
│   ├── fixer.py               # Generates corrected code
│   ├── tester.py              # Generates pytest tests
│   └── explainer.py           # Explains the fix
├── core/
│   ├── __init__.py
│   ├── llm_client.py          # OpenAI / Gemini LLM abstraction
│   └── workflow.py            # High-level workflow façade
├── state_machine/
│   ├── __init__.py
│   └── states.py              # Finite-state machine
├── utils/
│   ├── __init__.py
│   ├── diff_viewer.py         # Diff generation & HTML rendering
│   └── validators.py          # Input validation & sanitisation
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Clone & install

```bash
cd MultiAgentCode
pip install -r requirements.txt
```

### 2. Set your LLM API key

You can either export it as an environment variable:

```bash
# For OpenAI
export OPENAI_API_KEY="sk-..."

# For Gemini
export GEMINI_API_KEY="AI..."
```

…or enter it in the app's sidebar after logging in.

### 3. Run

```bash
streamlit run app.py
```

The app opens at **http://localhost:8501**.

---

## Usage Workflow

1. **Sign up** and **log in**.
2. **Upload** a `.py` file, **paste** code, and/or **paste** an error message.
3. Click **Run Multi-Agent Debugger**.
4. The pipeline runs five agents in sequence — progress is streamed live.
5. **Review** the output:
   - Detected issues (with severity)
   - Root cause analysis
   - Side-by-side code diff
   - Explanation of the fix
   - Generated pytest tests
   - Full agent reasoning logs
6. Choose an action:
   - ✅ **Approve** — saves the fix as final.
   - ❌ **Reject** — provide feedback → agents re-run with your notes.
   - ✏️ **Modify** — edit the code yourself → your version is saved.
7. **Download** the fixed code, tests, or full JSON report.

---

## Input Handling Rules

| Input | Behavior |
|---|---|
| Code only | Analyze + fix |
| Error only | Infer possible causes (no fabricated code) |
| Both | Prioritize debugging with full context |

---

## Output Format

Every completed session produces:

```json
{
  "status": "approved | rejected | modified",
  "input_type": "code | error | both",
  "issues": [],
  "root_cause": "",
  "fixed_code": "",
  "tests": "",
  "explanation": "",
  "confidence": 0.0
}
```

---

## Tech Stack

- **Python 3.10+**
- **Streamlit** — UI framework
- **SQLite** — user storage & session history
- **bcrypt** — password hashing
- **OpenAI / Gemini** — LLM backends (configurable)

---

## Security

- Passwords hashed with **bcrypt** (salt rounds = 12)
- File uploads validated for extension, size, and encoding
- Input size capped at 100 KB
- SQL parameterised queries throughout

---

## License

MIT
