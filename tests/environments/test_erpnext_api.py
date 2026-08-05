"""Smoke tests for ERPNext API connectivity.

Usage:  pytest tests/test_erpnext_api.py -v
"""

import json
import os
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

BASE_URL = os.environ.get("ERPNEXT_URL", "").strip("'\"").rstrip("/")
_raw = os.environ.get("ERPNEXT_EXTRA_HTTP_HEADERS", "").strip("'\"")
HEADERS = {"Content-Type": "application/json", **(json.loads(_raw) if _raw else {})}

pytestmark = pytest.mark.skipif(not BASE_URL, reason="ERPNEXT_URL not set")


def _get(path: str) -> requests.Response:
    resp = requests.get(f"{BASE_URL}{path}", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp


def test_ping():
    data = _get("/api/method/ping").json()
    assert "message" in data


def test_logged_in_user():
    data = _get("/api/method/frappe.auth.get_logged_user").json()
    assert "message" in data


def test_list_sales_orders():
    data = _get("/api/resource/Sales Order?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)


def test_list_customers():
    data = _get("/api/resource/Customer?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)


def test_list_items():
    data = _get("/api/resource/Item?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)


def test_list_suppliers():
    data = _get("/api/resource/Supplier?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)


def test_list_purchase_orders():
    data = _get("/api/resource/Purchase Order?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)


def test_list_employees():
    data = _get("/api/resource/Employee?limit_page_length=5").json()
    assert isinstance(data.get("data"), list)
