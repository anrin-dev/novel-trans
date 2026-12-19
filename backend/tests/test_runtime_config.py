from app.core.config import cors_origins
from app.main import health


def test_health_reports_selected_provider_and_model(monkeypatch):
    monkeypatch.setenv("INFERENCE_PROVIDER", "openai_compat")
    monkeypatch.setenv("CLOUD_MODEL", "cloud-test-model")

    assert health() == {
        "status": "ok",
        "provider": "openai_compat",
        "model": "cloud-test-model",
    }


def test_cors_origins_reads_comma_separated_environment(monkeypatch):
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "https://noveltrans.vercel.app, https://preview.example.com/",
    )

    assert cors_origins() == [
        "https://noveltrans.vercel.app",
        "https://preview.example.com",
    ]
