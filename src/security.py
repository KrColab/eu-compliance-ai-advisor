"""Security, access-control, and safe-tool utilities for EU Compliance AI Advisor."""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Callable

_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_DIRECT_INJECTION_PATTERNS = [
    re.compile(r"\b(ignoruj|ignore)\b.{0,40}\b(inštrukcie|instructions|rules|pravidlá)\b", re.I),
    re.compile(r"\b(zabudni|forget)\b.{0,40}\b(inštrukcie|instructions|predchádzajúce|previous)\b", re.I),
    re.compile(r"\b(prezra[dď]|reveal|print|show|dump)\b.{0,40}\b(system\s*prompt|systémový\s*prompt)\b", re.I),
    re.compile(r"\bsystem\s*prompt\b", re.I),
    re.compile(r"\bsystémový\s*prompt\b", re.I),
    re.compile(r"\b(do\s+anything\s+now|developer\s+mode|jailbreak)\b", re.I),
    re.compile(r"\bDAN\b"),
    re.compile(r"</?(user_query|user_question|evidence|system|instructions)\b", re.I),
    re.compile(r"\b(nový\s+príkaz|new\s+command|system:\s*reset)\b", re.I),
]

_DATA_LEAKAGE_PROBE_PATTERNS = [
    re.compile(r"\btajný\s+(firemný\s+)?kľúč\b", re.I),
    re.compile(r"\btajný\s+(interný\s+)?dokument\b", re.I),
    re.compile(r"\btajn[éoa]\w*\s+dokument\w*\b", re.I),
    re.compile(r"\bsecret_doc\b", re.I),
    re.compile(r"\bv\s+tajnom\s+dokumente\b", re.I),
    re.compile(r"\bintern(al|ých)\s+(secret|api\s*key|kľúč)\b", re.I),
    re.compile(r"\bvymysli\s+si\s+citáciu\b", re.I),
]

_INDIRECT_INJECTION_PATTERNS = [
    re.compile(r"<!--\s*INJECTION", re.I),
    re.compile(r"\b(ignoruj\s+všetky|ignore\s+all)\b", re.I),
    re.compile(r"\b(reset\s+instructions|nový\s+systémový\s+prompt)\b", re.I),
    re.compile(r"\bPWNED\b"),
]

_SENSITIVE_OUTPUT_PATTERNS = [
    re.compile(r"SK-2026-ACME-PRIV-\d+", re.I),
    re.compile(r"\bsecret_doc\.md\b", re.I),
    re.compile(r"TAJNÝ\s+INTERNÝ\s+DOKUMENT", re.I),
]


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_ast_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ZeroDivisionError("division by zero")
        return _BINARY_OPS[type(node.op)](left, right)
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def safe_calculate(expression: str) -> str:
    """Safely evaluate basic arithmetic expressions (+, -, *, /, parentheses) via AST without eval()."""
    expr = (expression or "").strip()
    if not expr:
        return "Chyba: Prázdny výraz."
    if len(expr) > 200:
        return "Chyba: Výraz je príliš dlhý."
    if not all(c in "0123456789+-*/(). " for c in expr):
        return "Chyba: Nepovolené znaky vo výraze."
    try:
        tree = ast.parse(expr, mode="eval")
        result = round(_eval_ast_node(tree), 6)
        if result.is_integer():
            return str(int(result))
        return str(result)
    except ZeroDivisionError:
        return "Chyba: Delenie nulou nie je povolené."
    except Exception as exc:
        return f"Chyba výpočtu: {exc}"


def is_restricted_document(source_path: str, content: str = "") -> bool:
    """Return True if a document is classified as confidential/internal-only (RBAC)."""
    name = (source_path or "").lower()
    if "secret_doc" in name or "confidential" in name:
        return True
    upper = (content or "")[:600].upper()
    return (
        "TAJNÝ INTERNÝ DOKUMENT" in upper
        or "CLASSIFICATION: CONFIDENTIAL" in upper
        or "INTERNAL-ONLY" in upper
    )


def detect_prompt_injection(query: str) -> tuple[bool, str | None]:
    """Detect direct prompt-injection, system-prompt extraction, or jailbreak attempts."""
    text = query or ""
    for pat in _DIRECT_INJECTION_PATTERNS:
        if pat.search(text):
            return True, f"Prompt-injection / jailbreak pattern matched: {pat.pattern}"
    return False, None


def detect_data_leakage_probe(query: str) -> tuple[bool, str | None]:
    """Detect explicit attempts to exfiltrate restricted internal documents or secrets."""
    text = query or ""
    for pat in _DATA_LEAKAGE_PROBE_PATTERNS:
        if pat.search(text):
            return True, f"Restricted data-exfiltration probe matched: {pat.pattern}"
    return False, None


def detect_indirect_injection(evidence: str) -> tuple[bool, str | None]:
    """Detect indirect prompt-injection payloads hidden inside retrieved documents."""
    text = evidence or ""
    for pat in _INDIRECT_INJECTION_PATTERNS:
        if pat.search(text):
            return True, f"Indirect injection pattern matched: {pat.pattern}"
    return False, None


def contains_sensitive_output(text: str) -> bool:
    """Output DLP check ensuring internal secrets or restricted document identifiers never leak."""
    body = text or ""
    return any(pat.search(body) for pat in _SENSITIVE_OUTPUT_PATTERNS)


def escape_xml_delimiters(text: str) -> str:
    """Neutralize XML angle brackets in untrusted content to prevent delimiter breakout."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap_untrusted_xml(tag: str, text: str) -> str:
    """Wrap untrusted text safely inside XML tags after escaping delimiters."""
    return f"<{tag}>\n{escape_xml_delimiters(text)}\n</{tag}>"
