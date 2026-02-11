"""Smoke tests for ServiceNow API connectivity.

Usage:  pytest tests/test_servicenow_api.py -v
"""

import json
import os
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

BASE_URL = os.environ.get("SERVICENOW_INSTANCE_URL", "").strip("'\"").rstrip("/")
_raw = os.environ.get("SERVICENOW_EXTRA_HTTP_HEADERS", "").strip("'\"")
HEADERS = {"Content-Type": "application/json", **(json.loads(_raw) if _raw else {})}

pytestmark = pytest.mark.skipif(not BASE_URL, reason="SERVICENOW_INSTANCE_URL not set")


def _get(path: str) -> requests.Response:
    resp = requests.get(f"{BASE_URL}{path}", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp


def test_instance_info():
    _get("/api/now/table/sys_properties?sysparm_query=name=instance_name&sysparm_limit=1")


def test_current_user():
    _get("/api/now/table/sys_user?sysparm_query=user_name=admin&sysparm_limit=1")


def test_list_incidents():
    data = _get("/api/now/table/incident?sysparm_limit=5").json()
    assert isinstance(data.get("result"), list)


def test_list_users():
    data = _get("/api/now/table/sys_user?sysparm_limit=5").json()
    assert isinstance(data.get("result"), list)


def test_list_catalog_items():
    data = _get("/api/now/table/sc_cat_item?sysparm_limit=5").json()
    assert isinstance(data.get("result"), list)


def test_list_change_requests():
    data = _get("/api/now/table/change_request?sysparm_limit=5").json()
    assert isinstance(data.get("result"), list)


def test_list_knowledge_articles():
    data = _get("/api/now/table/kb_knowledge?sysparm_limit=5").json()
    assert isinstance(data.get("result"), list)
