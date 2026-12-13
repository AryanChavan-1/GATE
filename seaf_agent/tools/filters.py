"""
seaf_agent.tools.filters — VRAM Guardrails and Code Quality Filters.
1. CAVEMAN Compression: Strips verbose filler and compresses text to preserve context budget.
2. PONYTAIL AST Review: Static AST inspection detecting bloat, unnecessary factory patterns, and unhandled risky operations.
"""

import ast
import json
import re
from typing import Dict, Any, List, Optional, Tuple

_JSON_TYPE_MAP = {
    "string": str,
    "str": str,
    "integer": int,
    "int": int,
    "number": (int, float),
    "float": (int, float),
    "boolean": bool,
    "bool": bool,
    "array": list,
    "list": list,
    "object": dict,
    "dict": dict,
}

# Precompiled regex patterns for filler words
_CAVEMAN_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)\b(certainly|absolutely|of course|sure thing|great question|feel free to)[,!.]?\s*", re.MULTILINE), ""),
    (re.compile(r"(?i)(I hope this (helps|answers your question)[.!]?\s*)", re.MULTILINE), ""),
    (re.compile(r"(?i)(please (let me know|don't hesitate)[^.]*\.\s*)", re.MULTILINE), ""),
    (re.compile(r"(?i)\b(in (other|simple) words|to (summarize|recap|reiterate),?)\s*", re.MULTILINE), ""),
    (re.compile(r"(?i)\b(as (mentioned|stated|noted) (above|earlier|previously),?)\s*", re.MULTILINE), ""),
    (re.compile(r"(?i)^(so,?|well,?|now,?|basically,?|essentially,?)\s+", re.MULTILINE), ""),
    (re.compile(r"\n{3,}"), "\n\n"),
]

_BLOAT_SIGNATURES: List[Tuple[str, str]] = [
    ("AbstractFactory", "Over-engineered factory pattern detected"),
    ("BaseAbstractMixin", "Triple-inheritance bloat detected"),
    ("register_plugin", "Plugin registry added without explicit requirement"),
    ("self.__dict__.update", "Dynamic dict-unpacking antipattern"),
    ("**kwargs", "Unconstrained kwargs without signature validation"),
]


def apply_caveman_compression(raw_text: str, token_budget: int = 2048) -> Dict[str, Any]:
    """Compresses text by stripping conversational boilerplate and capping length."""
    if not raw_text:
        return {"compressed_text": "", "original_chars": 0, "compressed_chars": 0, "truncated": False}

    orig_len = len(raw_text)
    text = raw_text
    for pat, rep in _CAVEMAN_PATTERNS:
        text = pat.sub(rep, text)

    text = text.strip()

    # Approximate token cap (1 token ~= 4 chars)
    char_cap = token_budget * 4
    truncated = len(text) > char_cap
    if truncated:
        cut = text[:char_cap]
        last_period = cut.rfind(". ")
        text = cut[: last_period + 1] if last_period != -1 else cut

    return {
        "compressed_text": text,
        "original_chars": orig_len,
        "compressed_chars": len(text),
        "truncated": truncated,
    }


def run_ponytail_review(code_str: str) -> Dict[str, Any]:
    """Scans code for syntactic validity, structural bloat, and basic error handling."""
    if not code_str or not code_str.strip():
        return {"passed": False, "reason": "No code provided for review"}

    # 1. Parse AST
    try:
        tree = ast.parse(code_str)
    except SyntaxError as exc:
        return {
            "passed": False,
            "syntax_valid": False,
            "reason": f"SyntaxError: {exc.msg} at line {exc.lineno}",
            "findings": [{"type": "syntax_error", "line": exc.lineno, "message": exc.msg}],
        }

    findings = []

    # 2. Check for bloat signatures
    for sig, reason in _BLOAT_SIGNATURES:
        if sig in code_str:
            findings.append({"type": "bloat_signature", "signature": sig, "message": reason})

    # 3. Check for unhandled exceptions in try blocks
    has_try = any(isinstance(node, ast.Try) for node in ast.walk(tree))
    has_complex_calls = any(
        isinstance(node, ast.Call) and getattr(node.func, "id", "") in {"open", "socket", "connect"}
        for node in ast.walk(tree)
    )

    if has_complex_calls and not has_try:
        findings.append({
            "type": "missing_guard",
            "message": "I/O or network call found without enclosing try-except block"
        })

    passed = len([f for f in findings if f["type"] == "syntax_error"]) == 0
    return {
        "passed": passed,
        "syntax_valid": True,
        "findings": findings,
        "findings_count": len(findings),
    }


def _extract_first_json_object(text: str) -> Optional[str]:
    """Extract the first balanced {...} JSON object from noisy LLM output."""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_string = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]
    return None


def _matches_schema_type(value: Any, expected_type: str) -> bool:
    py_type = _JSON_TYPE_MAP.get(expected_type.lower())
    if py_type is None:
        return True
    # In Python, bool is a subclass of int; reject bool for integer/number
    if py_type in (int, (int, float)) and isinstance(value, bool):
        return False
    return isinstance(value, py_type)


def _validate_tool_payload(obj: Any, tool_schemas: Dict[str, Dict[str, Any]]) -> Optional[str]:
    """Return error category string if invalid, else None."""
    if not isinstance(obj, dict):
        return "json_recovery_error"
    tool_name = obj.get("tool")
    if not isinstance(tool_name, str) or not tool_name:
        return "unknown_tool"
    if tool_name not in tool_schemas:
        return "unknown_tool"

    args = obj.get("arguments")
    if not isinstance(args, dict):
        return "type_mismatch"

    schema = tool_schemas[tool_name]
    required = schema.get("required", [])
    properties = schema.get("properties", {})

    for req_key in required:
        if req_key not in args:
            return "missing_param"

    for key, val in args.items():
        if properties and key not in properties:
            return "extra_param"
        if key in properties and "type" in properties[key]:
            if not _matches_schema_type(val, properties[key]["type"]):
                return "type_mismatch"
    return None


def recover_and_validate_tool_call(
    raw_output: str,
    tool_schemas: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Deterministic supervisory gate for sub-2B JSON tool-calling proposals.
    Evaluates both strict raw whole-response JSON validity and recovered+schema-exact validity.
    """
    stripped = (raw_output or "").strip()
    strict_raw_valid = False
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            raw_obj = json.loads(stripped)
            if _validate_tool_payload(raw_obj, tool_schemas) is None:
                strict_raw_valid = True
        except Exception:
            strict_raw_valid = False

    # Strip Markdown code fences before balanced-brace extraction
    cleaned = re.sub(r"```(?:json)?\s*", "", stripped, flags=re.IGNORECASE).replace("```", "").strip()
    candidate = _extract_first_json_object(cleaned)
    if candidate is None:
        return {
            "valid": False,
            "strict_raw_valid": strict_raw_valid,
            "error_category": "json_recovery_error",
            "tool": None,
            "arguments": None,
        }

    try:
        parsed = json.loads(candidate)
    except Exception:
        return {
            "valid": False,
            "strict_raw_valid": strict_raw_valid,
            "error_category": "json_recovery_error",
            "tool": None,
            "arguments": None,
        }

    err = _validate_tool_payload(parsed, tool_schemas)
    if err is not None:
        return {
            "valid": False,
            "strict_raw_valid": strict_raw_valid,
            "error_category": err,
            "tool": parsed.get("tool") if isinstance(parsed, dict) else None,
            "arguments": parsed.get("arguments") if isinstance(parsed, dict) else None,
        }

    return {
        "valid": True,
        "strict_raw_valid": strict_raw_valid,
        "error_category": None,
        "tool": parsed["tool"],
        "arguments": parsed["arguments"],
    }
