"""
Verification test suite for Pair 1, Part 2: Supabase integration for CrimeGraph AI.

Tests:
1. /api/health without a token -> 200
2. /api/cases (GET & POST) without a token -> 401
3. /api/cases with invalid token -> 401
4. Live Supabase test with User 1:
   - Create test case with logged-in user token -> 201 and case row in Supabase
   - Query cases with User 1 token -> case appears in list
5. Live Supabase isolation test with User 2:
   - Query cases with User 2 token -> User 1's case is NOT returned (RLS enforced)
"""

import os
import sys
from pathlib import Path

# Add project root to sys.path
root_dir = str(Path(__file__).resolve().parent.parent)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db import supabase

client = TestClient(app)


def test_health_without_token():
    """Call /api/health without a token: expect 200."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    print("\n[TEST RESULT] GET /api/health without token:", response.status_code, data)


def test_cases_without_token():
    """Call /api/cases without a token: expect 401."""
    # GET
    response_get = client.get("/api/cases")
    assert response_get.status_code == 401
    print("\n[TEST RESULT] GET /api/cases without token:", response_get.status_code, response_get.json())

    # POST
    payload = {
        "case_code": "CASE-TEST-001",
        "title": "Unauthenticated Case Attempt",
        "location": "Sector 4",
        "incident_date": "2026-11-05",
    }
    response_post = client.post("/api/cases", json=payload)
    assert response_post.status_code == 401
    print("\n[TEST RESULT] POST /api/cases without token:", response_post.status_code, response_post.json())


def test_cases_with_invalid_token():
    """Call /api/cases with an invalid token: expect 401."""
    response = client.get(
        "/api/cases",
        headers={"Authorization": "Bearer malformed_or_expired_jwt_token_123"},
    )
    assert response.status_code == 401
    print("\n[TEST RESULT] GET /api/cases with invalid token:", response.status_code, response.json())


def run_live_supabase_tests(user1_token: str, user2_token: str):
    """
    Executes live verification with real Supabase user tokens:
    - User 1 creates a case -> 201
    - User 1 retrieves cases -> case is present
    - User 2 retrieves cases -> case is isolated / NOT visible
    """
    case_code = f"TEST-RLS-{os.urandom(4).hex().upper()}"
    payload = {
        "case_code": case_code,
        "title": "Live RLS Verification Incident",
        "location": "Metropolitan Vault 7",
        "incident_date": "2026-11-05",
    }

    # 1. User 1 creates case
    res1 = client.post(
        "/api/cases",
        json=payload,
        headers={"Authorization": f"Bearer {user1_token}"},
    )
    print("\n[LIVE TEST] User 1 creates case:", res1.status_code, res1.json())
    assert res1.status_code == 201
    created_case = res1.json()

    # 2. User 1 lists cases
    res1_list = client.get(
        "/api/cases",
        headers={"Authorization": f"Bearer {user1_token}"},
    )
    print("\n[LIVE TEST] User 1 lists cases:", res1_list.status_code, len(res1_list.json()), "cases found")
    assert res1_list.status_code == 200
    assert any(c["id"] == created_case["id"] for c in res1_list.json())

    # 3. User 2 lists cases (should NOT see User 1's case)
    res2_list = client.get(
        "/api/cases",
        headers={"Authorization": f"Bearer {user2_token}"},
    )
    print("\n[LIVE TEST] User 2 lists cases:", res2_list.status_code, len(res2_list.json()), "cases found")
    assert res2_list.status_code == 200
    assert not any(c["id"] == created_case["id"] for c in res2_list.json())
    print("\n[RLS CONFIRMED] User 2 cannot see User 1's case! Full data isolation verified.")


if __name__ == "__main__":
    test_health_without_token()
    test_cases_without_token()
    test_cases_with_invalid_token()
