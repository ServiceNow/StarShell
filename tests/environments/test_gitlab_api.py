"""Smoke tests for GitLab API connectivity.

Usage:  pytest tests/test_gitlab_api.py -v
"""

import json
import os
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

BASE_URL = os.environ.get("GITLAB_BASE_URL", "").strip("'\"").rstrip("/")
_raw = os.environ.get("GITLAB_EXTRA_HTTP_HEADERS", "").strip("'\"")
HEADERS = {"Content-Type": "application/json", **(json.loads(_raw) if _raw else {})}

pytestmark = pytest.mark.skipif(not BASE_URL, reason="GITLAB_BASE_URL not set")


def _get(path: str) -> requests.Response:
    resp = requests.get(f"{BASE_URL}{path}", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp


def test_version():
    data = _get("/api/v4/version").json()
    assert "version" in data


def test_current_user():
    data = _get("/api/v4/user").json()
    assert "username" in data


def test_list_projects():
    data = _get("/api/v4/projects?per_page=5&order_by=id").json()
    assert isinstance(data, list)


def test_list_groups():
    data = _get("/api/v4/groups?per_page=5").json()
    assert isinstance(data, list)


def test_list_users():
    data = _get("/api/v4/users?per_page=5").json()
    assert isinstance(data, list)


def test_list_issues():
    data = _get("/api/v4/issues?per_page=5&state=opened").json()
    assert isinstance(data, list)


def test_list_merge_requests():
    data = _get("/api/v4/merge_requests?per_page=5&state=opened").json()
    assert isinstance(data, list)
