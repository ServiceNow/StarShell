"""Unit tests for the api_call agent tool.

Usage:  pytest tests/agents/test_api_call.py -v
"""

from unittest.mock import MagicMock, patch

from starshell.agents import DEFAULT_MAX_CHARS
from starshell.agents.api_call import _do_api_call, _make_api_call


def _mock_response(status_code=200, json_body=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    if json_body is not None:
        resp.json.return_value = json_body
        resp.text = ""
    else:
        resp.json.side_effect = ValueError("no json")
        resp.text = text
    return resp


@patch("starshell.agents.api_call.requests.request")
def test_builds_url_and_injects_headers(mock_request):
    mock_request.return_value = _mock_response(json_body={"ok": True})

    _do_api_call(
        base_url="https://example.com",
        headers={"Content-Type": "application/json", "Authorization": "Bearer tok"},
        method="get",
        path="/api/now/table/incident",
        query={"sysparm_limit": 5},
    )

    args, kwargs = mock_request.call_args
    assert args[0] == "GET"
    assert args[1] == "https://example.com/api/now/table/incident"
    assert kwargs["headers"] == {"Content-Type": "application/json", "Authorization": "Bearer tok"}
    assert kwargs["params"] == {"sysparm_limit": 5}
    assert kwargs["timeout"] == 30


@patch("starshell.agents.api_call.requests.request")
def test_passes_body_as_json(mock_request):
    mock_request.return_value = _mock_response(json_body={"sys_id": "abc123"})

    body = {"short_description": "example"}
    result = _do_api_call(
        base_url="https://example.com",
        headers={},
        method="post",
        path="/api/now/table/incident",
        body=body,
    )

    assert mock_request.call_args.kwargs["json"] == body
    assert "[200]" in result
    assert "abc123" in result


@patch("starshell.agents.api_call.requests.request")
def test_falls_back_to_text_when_not_json(mock_request):
    mock_request.return_value = _mock_response(status_code=204, json_body=None, text="")

    result = _do_api_call("https://example.com", {}, "delete", "/api/now/table/incident/abc")

    assert result.startswith("[204]")
    assert "empty body" in result


@patch("starshell.agents.api_call.requests.request")
def test_truncates_large_responses(mock_request):
    huge = {"data": "x" * (DEFAULT_MAX_CHARS * 2)}
    mock_request.return_value = _mock_response(json_body=huge)

    result = _do_api_call("https://example.com", {}, "get", "/api/now/table/incident")

    assert "TRUNCATED" in result
    assert len(result) < len(str(huge))


@patch("starshell.agents.api_call.requests.request")
def test_request_exception_is_caught(mock_request):
    import requests

    mock_request.side_effect = requests.ConnectionError("boom")

    result = _do_api_call("https://example.com", {}, "get", "/api/now/table/incident")

    assert result.startswith("[error]")
    assert "boom" in result


def test_make_api_call_binds_domain_and_returns_function_tool():
    with patch("starshell.agents.api_call.load_domain") as mock_load_domain:
        mock_load_domain.return_value = MagicMock(
            instance_url="https://sn.example.com",
            extra_headers={"Authorization": "Basic xyz"},
        )
        tool = _make_api_call("servicenow")

    assert tool.name == "api_call"
    assert set(tool.params_json_schema["properties"]) == {"method", "path", "body", "query"}
