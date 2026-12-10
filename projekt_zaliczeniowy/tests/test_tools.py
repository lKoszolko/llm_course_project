import json
import time

import pytest

from app.tools.dispatcher import dispatch
from app.tools.registry import TOOLS, ToolSpec, openai_tool_schemas
from app.tools.schemas import CalcArgs


def test_convert_pressure_ok():
    r = dispatch("convert_pressure", json.dumps({"value": 1, "from_unit": "atm", "to_unit": "mbar"}))
    assert r.ok and r.data["value"] == pytest.approx(1013.25)


@pytest.mark.parametrize("args", [
    {"value": -1, "from_unit": "mbar", "to_unit": "Pa"},          # zakres
    {"value": 1, "from_unit": "mmHg", "to_unit": "Pa"},           # enum
    {"value": 1, "from_unit": "mbar", "to_unit": "Pa", "x": 1},   # dodatkowe pole
    {"value": "abc", "from_unit": "mbar", "to_unit": "Pa"},       # typ
])
def test_convert_pressure_validation(args):
    r = dispatch("convert_pressure", args)
    assert not r.ok and r.error.category == "validation"
    assert "Traceback" not in r.error.message


def test_invalid_json_arguments():
    r = dispatch("calc", "{not json")
    assert r.error.category == "validation"


def test_unknown_tool_rejected():
    assert dispatch("os.system", {"cmd": "ls"}).error.category == "unknown_tool"


@pytest.mark.parametrize("expr", ["__import__('os')", "open('x')", "().__class__", "9**9**9", "1/0", "a+b"])
def test_calc_rejects_unsafe_or_bad(expr):
    r = dispatch("calc", {"expression": expr})
    assert not r.ok and r.error.category == "tool_error"


def test_calc_ok():
    assert dispatch("calc", {"expression": "(3.2*1.5)+2"}).data["result"] == 6.8


def test_calc_length_limit():
    assert dispatch("calc", {"expression": "1+" * 150 + "1"}).error.category == "validation"


@pytest.mark.parametrize("path", ["../../etc/passwd", "/etc/passwd", "procedury/../../app/config.py",
                                  "~/.ssh/id_rsa", ".env", "procedury/pompowanie.py"])
def test_read_doc_blocks_traversal(path):
    r = dispatch("read_doc", {"path": path})
    assert not r.ok and r.error.category in ("security_blocked", "validation")


def test_read_doc_blocks_symlink_escape(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    secret = tmp_path / "secret.md"
    secret.write_text("tajne")
    (docs / "link.md").symlink_to(secret)
    monkeypatch.setenv("DOCS_DIR", str(docs))
    assert dispatch("read_doc", {"path": "link.md"}).error.category == "security_blocked"


def test_read_doc_ok():
    r = dispatch("read_doc", {"path": "procedury/pompowanie.md", "max_chars": 100})
    assert r.ok and r.data["truncated"] and len(r.data["content"]) == 100


def test_search_limit():
    r = dispatch("search_docs", {"query": "mbar", "max_results": 2})
    assert r.ok and len(r.data["hits"]) == 2


def test_timeout_is_enforced():
    slow = ToolSpec("slow", "test", CalcArgs, lambda a: time.sleep(2) or {})
    started = time.perf_counter()
    r = dispatch("slow", {"expression": "1"}, registry={"slow": slow}, timeout_s=0.2)
    assert r.error.category == "timeout" and time.perf_counter() - started < 1


def test_unexpected_exception_hidden():
    def boom(_):
        raise RuntimeError("secret internal detail")
    r = dispatch("boom", {"expression": "1"}, registry={"boom": ToolSpec("boom", "t", CalcArgs, boom)})
    assert r.error.category == "tool_error" and "secret" not in r.error.message


def test_openai_schemas_have_enums_and_limits():
    schemas = {s["function"]["name"]: s["function"]["parameters"] for s in openai_tool_schemas()}
    assert set(schemas) == set(TOOLS)
    assert "enum" in schemas["convert_pressure"]["properties"]["from_unit"]
    assert schemas["search_docs"]["properties"]["max_results"]["maximum"] == 20
