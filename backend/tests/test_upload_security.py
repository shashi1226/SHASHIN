from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image

import app.main as main


@pytest.fixture(autouse=True)
def reset_storage_accounting():
    # Each test may substitute a different upload directory.
    main._storage_used_bytes = None
    yield
    main._storage_used_bytes = None


def make_png_bytes():
    buffer = BytesIO()
    Image.new("RGB", (16, 12), (120, 80, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_raster_validator_accepts_real_png(tmp_path):
    path = tmp_path / "photo.png"
    path.write_bytes(make_png_bytes())
    width, height, image_format = main._validate_raster_image(path, ".png")
    assert (width, height, image_format) == (16, 12, "PNG")


def test_raster_validator_rejects_extension_content_mismatch(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGB", (8, 8)).save(path, format="JPEG")
    with pytest.raises(HTTPException) as error:
        main._validate_raster_image(path, ".png")
    assert error.value.status_code == 415


def test_raster_validator_rejects_invalid_image(tmp_path):
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"not an image")
    with pytest.raises(HTTPException) as error:
        main._validate_raster_image(path, ".jpg")
    assert error.value.status_code == 415


@pytest.mark.asyncio
async def test_upload_size_limit_removes_partial_file(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 8)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 1024 * 1024)
    upload = UploadFile(filename="photo.png", file=BytesIO(make_png_bytes()))
    with pytest.raises(HTTPException) as error:
        await main.process_photo_upload(upload)
    assert error.value.status_code == 413
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_successful_upload_is_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 1024 * 1024)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 1024 * 1024)
    expected = {"image": {"format": "PNG", "width": 16, "height": 12, "aspect_ratio": 1.333}, "exif": {}, "file_size_bytes": 0}
    monkeypatch.setattr(main, "inspect_photo", lambda path: dict(expected))
    upload = UploadFile(filename="camera.png", file=BytesIO(make_png_bytes()))
    result = await main.process_photo_upload(upload)
    stored = list(tmp_path.iterdir())
    assert len(stored) == 1
    assert stored[0].suffix == ".png"
    assert result["filename"] == "camera.png"
    assert result["file_size_bytes"] == len(make_png_bytes())


@pytest.mark.asyncio
async def test_failed_processing_removes_original_upload(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 1024 * 1024)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 1024 * 1024)
    def fail(_path):
        raise RuntimeError("private filesystem detail")
    monkeypatch.setattr(main, "inspect_photo", fail)
    upload = UploadFile(filename="camera.png", file=BytesIO(make_png_bytes()))
    with pytest.raises(HTTPException) as error:
        await main.process_photo_upload(upload)
    assert error.value.status_code == 500
    assert error.value.detail == "Photo processing failed. Please try another image."
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_storage_capacity_rejects_upload_and_cleans_partial_file(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    (tmp_path / "existing.bin").write_bytes(b"12345678")
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 1024)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 10)
    upload = UploadFile(filename="camera.png", file=BytesIO(make_png_bytes()))
    with pytest.raises(HTTPException) as error:
        await main.process_photo_upload(upload)
    assert error.value.status_code == 507
    assert sorted(path.name for path in tmp_path.iterdir()) == ["existing.bin"]


def test_ai_rate_limit_returns_429_after_configured_requests(monkeypatch):
    monkeypatch.setenv("AI_RATE_LIMIT_REQUESTS", "1")
    monkeypatch.setenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60")
    key = "test-user:test-ip"
    main._ai_rate_events.pop(key, None)
    main.enforce_ai_rate_limit("test-user", "test-ip")
    with pytest.raises(HTTPException) as error:
        main.enforce_ai_rate_limit("test-user", "test-ip")
    assert error.value.status_code == 429
    main._ai_rate_events.pop(key, None)


@pytest.mark.asyncio
async def test_storage_directory_is_scanned_once_not_per_chunk(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 1024 * 1024)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 2 * 1024 * 1024)
    scans = 0
    original_scan = main._stored_upload_bytes

    def counted_scan():
        nonlocal scans
        scans += 1
        return original_scan()

    monkeypatch.setattr(main, "_stored_upload_bytes", counted_scan)
    payload = b"x" * (256 * 1024)
    upload = UploadFile(filename="large.png", file=BytesIO(payload))
    destination = tmp_path / "large.bin"
    assert await main._save_upload_bounded(upload, destination) == len(payload)
    assert scans == 1
    assert destination.stat().st_size == len(payload)


@pytest.mark.asyncio
async def test_concurrent_upload_reservations_cannot_exceed_storage_cap(tmp_path, monkeypatch):
    import asyncio

    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "get_max_upload_size_bytes", lambda: 1024)
    monkeypatch.setattr(main, "get_max_storage_bytes", lambda: 100)
    payload = b"x" * 80

    async def save(name):
        upload = UploadFile(filename=name, file=BytesIO(payload))
        try:
            await main._save_upload_bounded(upload, tmp_path / name)
            return "saved"
        except HTTPException as error:
            return error.status_code

    outcomes = await asyncio.gather(save("one.bin"), save("two.bin"))
    assert outcomes.count("saved") == 1
    assert 507 in outcomes
    assert sum(path.stat().st_size for path in tmp_path.iterdir()) == 80
