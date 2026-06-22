"""MCPTools._parse_result — defensive parsing (avoids DT-04). No live server."""

from agentic_framework.interop.adapters.mcp import MCPTools
from agentic_framework.interop.ports import ToolError


class _R:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Block:
    def __init__(self, type_, text):
        self.type = type_
        self.text = text


def test_structured_content_unwrap_result_key():
    r = _R(structuredContent={"result": [1, 2, 3]})
    assert MCPTools._parse_result("rank_results", r) == [1, 2, 3]


def test_structured_content_dict_passthrough():
    r = _R(structuredContent={"results": [], "total": 0})
    assert MCPTools._parse_result("search_database", r) == {"results": [], "total": 0}


def test_text_json_content():
    r = _R(structuredContent=None, content=[_Block("text", '{"total": 2}')])
    assert MCPTools._parse_result("search_database", r) == {"total": 2}


def test_is_error_raises():
    try:
        MCPTools._parse_result("search_database", _R(isError=True))
        assert False, "expected ToolError"
    except ToolError:
        pass


def test_malformed_json_raises():
    r = _R(structuredContent=None, content=[_Block("text", "{not json")])
    try:
        MCPTools._parse_result("search_database", r)
        assert False, "expected ToolError"
    except ToolError:
        pass


def test_no_content_raises():
    try:
        MCPTools._parse_result("search_database", _R(structuredContent=None, content=[]))
        assert False, "expected ToolError"
    except ToolError:
        pass


if __name__ == "__main__":
    test_structured_content_unwrap_result_key()
    test_structured_content_dict_passthrough()
    test_text_json_content()
    test_is_error_raises()
    test_malformed_json_raises()
    test_no_content_raises()
    print("test_mcp_shape OK")
