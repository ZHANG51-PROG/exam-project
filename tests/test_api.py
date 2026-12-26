from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.main import app


async def test_upload_and_list_recordings(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v1/recordings",
            files={"file": ("a.wav", b"fake-audio", "audio/wav")},
        )
        assert response.status_code == 201
        assert response.json()["status"] == "pending"

        listing = await client.get("/v1/recordings")
        assert listing.status_code == 200
        assert listing.json()["total"] == 1


async def test_upload_rejects_bad_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v1/recordings",
            files={"file": ("a.txt", b"fake-audio", "text/plain")},
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "bad_request"


async def test_task_not_found_uses_error_body():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/v1/tasks/missing")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"

