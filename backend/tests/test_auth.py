"""认证接口测试：登录、会话、锁号与改密。"""

from fastapi.testclient import TestClient

from app.models import User


def test_me_requires_login(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "未登录或登录已过期"


def test_login_me_and_logout(client: TestClient, teacher: User) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert response.status_code == 200
    assert response.json()["username"] == "teacher"
    assert "wb_session" in response.cookies

    me_response = client.get("/api/v1/auth/me")
    assert me_response.status_code == 200
    assert me_response.json()["display_name"] == "测试教师"

    logout_response = client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_with_wrong_password(client: TestClient, teacher: User) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "用户名或密码错误"


def test_login_lockout_after_max_failures(client: TestClient, teacher: User) -> None:
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "teacher", "password": "wrong-password"},
        )
    assert response.status_code == 429
    assert "已锁定" in response.json()["detail"]

    correct = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert correct.status_code == 429


def test_change_password(client: TestClient, teacher: User) -> None:
    login_response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert login_response.status_code == 200

    wrong_current = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "bad", "new_password": "new-password-1"},
    )
    assert wrong_current.status_code == 400
    assert wrong_current.json()["detail"] == "当前密码不正确"

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "teacher123", "new_password": "new-password-1"},
    )
    assert changed.status_code == 200
    assert changed.json()["message"] == "密码已更新"

    client.post("/api/v1/auth/logout")
    old_login = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "new-password-1"},
    )
    assert new_login.status_code == 200
