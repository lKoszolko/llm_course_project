"""Implementacje narzędzi. Dostają już zwalidowane argumenty."""
from __future__ import annotations

import ast
import math
import operator
from typing import Any, Callable

from app.config import get_settings
from app.guardrails.paths import safe_resolve
from app.tools.errors import ToolFailure
from app.tools.schemas import CalcArgs, ConvertPressureArgs, ListDocsArgs, ReadDocArgs, SearchDocsArgs

# Współczynniki przeliczenia na paskale
_TO_PA: dict[str, float] = {
    "Pa": 1.0, "hPa": 100.0, "kPa": 1000.0, "mbar": 100.0, "bar": 1e5,
    "Torr": 101325.0 / 760.0, "atm": 101325.0, "psi": 6894.757293168,
}


def convert_pressure(args: ConvertPressureArgs) -> dict[str, Any]:
    result = args.value * _TO_PA[args.from_unit] / _TO_PA[args.to_unit]
    return {"value": result, "unit": args.to_unit, "formatted": f"{result:.4g} {args.to_unit}"}


_BIN_OPS: dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
}
_UNARY_OPS: dict[type, Callable[[float], float]] = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt, "log10": math.log10, "ln": math.log, "exp": math.exp,
    "abs": abs, "round": round, "min": min, "max": max,
}
_CONSTS = {"pi": math.pi, "e": math.e}
_MAX_EXPONENT = 100
_MAX_MAGNITUDE = 1e100


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval_node(node.left), _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ToolFailure(f"wykładnik większy niż {_MAX_EXPONENT}")
        result = _BIN_OPS[type(node.op)](left, right)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        result = _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS
          and not node.keywords and len(node.args) <= 2):
        result = _FUNCS[node.func.id](*[_eval_node(a) for a in node.args])
    else:
        raise ToolFailure(f"niedozwolony element wyrażenia: {type(node).__name__}")
    if isinstance(result, complex) or abs(result) > _MAX_MAGNITUDE:
        raise ToolFailure("wynik poza dozwolonym zakresem")
    return result


def calc(args: CalcArgs) -> dict[str, Any]:
    expr = args.expression.replace("^", "**").replace(",", ".")
    try:
        tree = ast.parse(expr, mode="eval")
        value = _eval_node(tree)
    except ToolFailure:
        raise
    except ZeroDivisionError:
        raise ToolFailure("dzielenie przez zero") from None
    except (SyntaxError, ValueError, TypeError, OverflowError) as exc:
        raise ToolFailure(f"niepoprawne wyrażenie ({type(exc).__name__})") from None
    if isinstance(value, float):
        value = float(f"{value:.12g}")
    return {"expression": args.expression, "result": value}


def _iter_doc_files() -> list[str]:
    s = get_settings()
    base = s.docs_dir.resolve()
    files = [p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in s.allowed_doc_extensions
             and not any(part.startswith(".") for part in p.relative_to(base).parts)]
    return sorted(p.relative_to(base).as_posix() for p in files)


def list_docs(args: ListDocsArgs) -> dict[str, Any]:
    return {"files": _iter_doc_files()}


def search_docs(args: SearchDocsArgs) -> dict[str, Any]:
    s = get_settings()
    needle = args.query.lower()
    hits: list[dict[str, Any]] = []
    for rel in _iter_doc_files():
        path = safe_resolve(s.docs_dir, rel, s.allowed_doc_extensions)
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if needle in line.lower():
                hits.append({"path": rel, "line": no, "text": line.strip()[:200]})
                if len(hits) >= args.max_results:
                    return {"query": args.query, "hits": hits, "truncated": True}
    return {"query": args.query, "hits": hits, "truncated": False}


def read_doc(args: ReadDocArgs) -> dict[str, Any]:
    s = get_settings()
    path = safe_resolve(s.docs_dir, args.path, s.allowed_doc_extensions)
    if not path.is_file():
        raise ToolFailure(f"plik '{args.path}' nie istnieje")
    text = path.read_text(encoding="utf-8")
    return {"path": args.path, "content": text[: args.max_chars], "truncated": len(text) > args.max_chars}
