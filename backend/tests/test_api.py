import os
os.environ['DATABASE_URL'] = 'sqlite:///./test.db'
os.environ['SECRET_KEY'] = 'test-secret'
from fastapi.testclient import TestClient
import pytest
from app.main import app

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def login(client, email='admin@example.com', password='Admin@123'):
    return client.post('/api/v1/auth/login', json={'email': email, 'password': password}).json()['access_token']

def h(token):
    return {'Authorization': f'Bearer {token}'}

def test_health(client):
    assert client.get('/health').json()['status'] == 'ok'

def test_login_success(client):
    assert client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'Admin@123'}).status_code == 200

def test_login_failure(client):
    assert client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'wrong'}).status_code == 401

def test_protected_route_requires_token(client):
    assert client.get('/api/v1/projects').status_code == 401

def test_admin_can_view_projects(client):
    assert client.get('/api/v1/projects', headers=h(login(client))).status_code == 200

def test_developer_cannot_view_users(client):
    token = login(client, 'rhea@example.com', 'Dev@12345')
    assert client.get('/api/v1/users', headers=h(token)).status_code == 403

def test_dashboard_uses_seeded_database_records(client):
    payload = client.get('/api/v1/dashboard', headers=h(login(client))).json()
    assert payload['tasks'] > 0
    assert payload['projects'] > 0
