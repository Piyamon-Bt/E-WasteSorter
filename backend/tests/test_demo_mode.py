"""Public demo mode: always mock, keys dropped, so a visitor can never trigger a paid call."""

from app.config import Settings


def test_demo_mode_forces_mock_and_drops_keys():
    s = Settings(demo_mode=True, app_mode="live", openai_api_key="sk-test", google_maps_api_key="g-test", _env_file=None)
    assert s.app_mode == "mock" and s.is_mock
    assert s.openai_api_key == "" and s.google_maps_api_key == ""


def test_live_mode_is_unchanged_without_demo():
    s = Settings(app_mode="live", openai_api_key="sk-test", _env_file=None)
    assert s.app_mode == "live" and s.openai_api_key == "sk-test"


def test_health_reports_demo_flag(client):
    assert client.get("/api/health").json()["demo"] is False
