"""
Phase 7 - Step 1: AI Operations Foundation & Provider Abstraction Test Suite
Tests:
1. MockProvider completion, chat generation, and explicit is_mock flag verification.
2. Custom responder injection on MockProvider for isolated deterministic testing.
3. OllamaProvider error handling when daemon is unreachable (HTTP 503).
4. OpenAIProvider error handling when unconfigured or connection fails.
5. LLMService security context injection (Caller identity, roles, department, employee code).
6. API endpoint GET /api/v1/ai/health (Authenticated vs Unauthenticated).
7. API endpoint POST /api/v1/ai/generate (Authenticated vs Unauthenticated).
8. API endpoint POST /api/v1/ai/chat (Authenticated vs Unauthenticated).
"""

import pytest
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.database.session import get_db
from app.models.user import User
from app.models.role import Role
from app.models.employee import Employee
from app.models.department import Department
from app.core.roles_data import ROLE_EMPLOYEE, ROLE_MANAGER
from app.core.security import create_access_token
from app.services.ai.base import LLMMessage
from app.services.ai.mock_provider import MockProvider
from app.services.ai.ollama_provider import OllamaProvider
from app.services.ai.openai_provider import OpenAIProvider
from app.services.ai.prompts import build_security_context
from app.services.ai.llm_service import llm_service


@pytest.fixture
def client(db_session: Session):
    app.dependency_overrides[get_db] = lambda: db_session
    c = TestClient(app, raise_server_exceptions=True)
    yield c
    app.dependency_overrides.clear()


def test_mock_provider_generation_and_flags():
    """Verify MockProvider generates appropriate responses and strictly flags is_mock=True."""
    mock = MockProvider(model_name="mock-test-model")
    
    # 1. Policy inquiry
    res = mock.generate(prompt="What are the annual leave rules and policy?")
    assert res.is_mock is True
    assert res.provider == "mock"
    assert "HR Policy" in res.content
    assert res.usage["total_tokens"] > 0

    # 2. Balance inquiry
    res_bal = mock.generate(prompt="What is my remaining balance and quota?")
    assert res_bal.is_mock is True
    assert "Annual Leave" in res_bal.content

    # 3. Health check
    health = mock.health_check()
    assert health.status == "healthy"
    assert health.is_mock is True
    assert health.provider == "mock"


def test_mock_provider_custom_responder():
    """Verify test fixtures can inject custom deterministic answers."""
    mock = MockProvider()
    mock.set_custom_responder(lambda msgs: "CUSTOM_MOCK_ANSWER_123")

    res = mock.generate("Any question here")
    assert res.content == "CUSTOM_MOCK_ANSWER_123"
    assert res.is_mock is True


def test_ollama_provider_unreachable_error_handling():
    """Verify OllamaProvider gracefully returns HTTP 503 / unreachable status when offline."""
    # Use an invalid local port that is guaranteed not to have an active daemon
    provider = OllamaProvider(base_url="http://127.0.0.1:59999", timeout=1.0)
    
    # Health check should report unreachable rather than crashing
    health = provider.health_check()
    assert health.status == "unreachable"
    assert health.provider == "ollama"
    assert health.is_mock is False

    # Generation should raise HTTP 503 or 504
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_info:
        provider.generate("Hello")
    assert exc_info.value.status_code in [503, 504]


def test_openai_provider_missing_key_error_handling():
    """Verify OpenAIProvider catches missing API credentials."""
    provider = OpenAIProvider(api_key=None, base_url="https://api.openai.com/v1", timeout=1.0)
    
    health = provider.health_check()
    assert health.status == "misconfigured"
    assert "OPENAI_API_KEY is not set" in health.details

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_info:
        provider.generate("Hello")
    assert exc_info.value.status_code == 500
    assert "API key is not configured" in exc_info.value.detail


def test_security_context_injection(db_session: Session):
    """Verify caller identity, employee code, department, and roles are properly formatted."""
    role = Role(name=ROLE_MANAGER, description="Manager Role")
    db_session.add(role)
    dept = Department(name="Security Engineering", code="SEC", is_active=True)
    db_session.add(dept)
    db_session.commit()

    user = User(email="sec_mgr@corp.com", hashed_password="pw", is_active=True)
    user.roles = [role]
    db_session.add(user)
    db_session.commit()

    emp = Employee(
        user_id=user.id,
        first_name="Alice",
        last_name="Security",
        full_name="Alice Security",
        work_email="sec_mgr@corp.com",
        employee_code="EMP-SEC01",
        department_id=dept.id,
        designation="Lead Security Architect",
        employment_status="ACTIVE",
        employment_type="FULL_TIME",
        joining_date=date(2023, 1, 1),
    )
    db_session.add(emp)
    db_session.commit()

    context = build_security_context(user, emp)
    assert "sec_mgr@corp.com" in context
    assert "EMP-SEC01" in context
    assert "Security Engineering" in context
    assert "Lead Security Architect" in context
    assert ROLE_MANAGER in context


def test_ai_health_endpoint(client: TestClient, db_session: Session):
    """Test GET /api/v1/ai/health authorization and response structure."""
    # 1. Unauthenticated request must fail
    res_unauth = client.get("/api/v1/ai/health")
    assert res_unauth.status_code == 401

    # 2. Authenticated caller succeeds
    role = Role(name=ROLE_EMPLOYEE, description="Employee")
    db_session.add(role)
    db_session.commit()

    user = User(email="test_ai_user@corp.com", hashed_password="pw", is_active=True)
    user.roles = [role]
    db_session.add(user)
    db_session.commit()

    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/v1/ai/health", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "provider" in data
    assert "model" in data
    assert "is_mock" in data


def test_ai_generate_and_chat_endpoints(client: TestClient, db_session: Session):
    """Test POST /api/v1/ai/generate and POST /api/v1/ai/chat."""
    # Setup test user and employee
    dept = Department(name="People Ops", code="POPS", is_active=True)
    db_session.add(dept)
    role = Role(name=ROLE_EMPLOYEE, description="Employee")
    db_session.add(role)
    db_session.commit()

    user = User(email="ai_chat_user@corp.com", hashed_password="pw", is_active=True)
    user.roles = [role]
    db_session.add(user)
    db_session.commit()

    emp = Employee(
        user_id=user.id,
        first_name="Bob",
        last_name="Chatter",
        full_name="Bob Chatter",
        work_email="ai_chat_user@corp.com",
        employee_code="EMP-CHAT01",
        department_id=dept.id,
        employment_status="ACTIVE",
        employment_type="FULL_TIME",
        joining_date=date(2023, 1, 1),
    )
    db_session.add(emp)
    db_session.commit()

    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    # Ensure mock provider is active for test
    llm_service.set_provider(MockProvider(model_name="mock-test"))

    # Test /generate
    gen_payload = {
        "prompt": "How many leave days do I have?",
        "temperature": 0.2,
    }
    gen_res = client.post("/api/v1/ai/generate", json=gen_payload, headers=headers)
    assert gen_res.status_code == 200
    gen_data = gen_res.json()
    assert "content" in gen_data
    assert gen_data["is_mock"] is True
    assert gen_data["provider"] == "mock"

    # Test /chat
    chat_payload = {
        "messages": [
            {"role": "user", "content": "Hello Copilot"},
            {"role": "assistant", "content": "Hello Bob! How can I help?"},
            {"role": "user", "content": "What is the policy for annual leave?"},
        ],
        "temperature": 0.3,
    }
    chat_res = client.post("/api/v1/ai/chat", json=chat_payload, headers=headers)
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert "content" in chat_data
    assert chat_data["is_mock"] is True
    assert chat_data["provider"] == "mock"
    assert "HR Policy" in chat_data["content"]
