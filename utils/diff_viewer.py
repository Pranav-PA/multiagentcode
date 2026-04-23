"""
Utility functions for generating and rendering side-by-side / unified diffs
of original vs. fixed code for the Streamlit UI.
"""

from __future__ import annotations

import difflib
import html as html_mod
from typing import Optional


def generate_diff(
    original: str,
    fixed: str,
    filename: str = "code.py",
    context_lines: int = 5,
) -> str:
    """
    Return a unified-diff string comparing *original* and *fixed*.
    """
    orig_lines = original.splitlines(keepends=True)
    fix_lines = fixed.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        fix_lines,
        fromfile=f"original/{filename}",
        tofile=f"fixed/{filename}",
        n=context_lines,
    )
    return "".join(diff)


def render_diff_html(
    original: str,
    fixed: str,
    filename: str = "code.py",
) -> str:
    """
    Return an HTML table showing a side-by-side diff.
    Safe for embedding in ``st.markdown(… , unsafe_allow_html=True)``.
    """
    orig_lines = original.splitlines()
    fix_lines = fixed.splitlines()

    differ = difflib.HtmlDiff(tabsize=4, wrapcolumn=80)
    table_html = differ.make_table(
        orig_lines,
        fix_lines,
        fromdesc="Original Code",
        todesc="Fixed Code",
        context=True,
        numlines=5,
    )

    # Wrap in a styled container
    styled = f"""
    <style>
        .diff-container {{
            overflow-x: auto;
            border: 1px solid #444;
            border-radius: 8px;
            margin: 0.5rem 0;
        }}
        .diff-container table {{
            font-family: 'Courier New', Courier, monospace;
            font-size: 0.82rem;
            border-collapse: collapse;
            width: 100%;
        }}
        .diff-container td {{
            padding: 2px 8px;
            white-space: pre-wrap;
            word-wrap: break-word;
        }}
        .diff-container .diff_add {{
            background-color: #1a3a1a;
        }}
        .diff-container .diff_sub {{
            background-color: #3a1a1a;
        }}
        .diff-container .diff_chg {{
            background-color: #3a3a1a;
        }}
        .diff-container th {{
            background-color: #262730;
            color: #fafafa;
            padding: 6px 8px;
            text-align: left;
        }}
    </style>
    <div class="diff-container">
        {table_html}
    </div>
    """
    return styled


def generate_inline_diff(original: str, fixed: str) -> list[dict]:
    """
    Return a list of dicts describing each line for inline rendering:
      {{"type": "unchanged"|"added"|"removed"|"changed", "original": str, "fixed": str, "line_no": int}}
    """
    orig_lines = original.splitlines()
    fix_lines = fixed.splitlines()
    sm = difflib.SequenceMatcher(None, orig_lines, fix_lines)
    result: list[dict] = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k, line in enumerate(orig_lines[i1:i2]):
                result.append({
                    "type": "unchanged",
                    "original": line,
                    "fixed": line,
                    "orig_line": i1 + k + 1,
                    "fix_line": j1 + k + 1,
                })
        elif tag == "replace":
            max_len = max(i2 - i1, j2 - j1)
            for k in range(max_len):
                o = orig_lines[i1 + k] if i1 + k < i2 else ""
                f = fix_lines[j1 + k] if j1 + k < j2 else ""
                result.append({
                    "type": "changed",
                    "original": o,
                    "fixed": f,
                    "orig_line": (i1 + k + 1) if i1 + k < i2 else None,
                    "fix_line": (j1 + k + 1) if j1 + k < j2 else None,
                })
        elif tag == "delete":
            for k, line in enumerate(orig_lines[i1:i2]):
                result.append({
                    "type": "removed",
                    "original": line,
                    "fixed": "",
                    "orig_line": i1 + k + 1,
                    "fix_line": None,
                })
        elif tag == "insert":
            for k, line in enumerate(fix_lines[j1:j2]):
                result.append({
                    "type": "added",
                    "original": "",
                    "fixed": line,
                    "orig_line": None,
                    "fix_line": j1 + k + 1,
                })
    return result
