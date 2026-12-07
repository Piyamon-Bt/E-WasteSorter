from conftest import HEADERS, photo_bytes, upload


def test_missing_required_views_block_analysis(client):
    data, files = upload("mobile", views=["front", "back", "left", "right"])
    r = client.post("/api/assessments/physical", data=data, files=files, headers=HEADERS)
    assert r.status_code == 422
    problems = r.json()["detail"]["slot_problems"]
    assert "Missing required view: Top edge." in problems
    assert "Missing required view: Bottom edge." in problems


def test_duplicate_slot_is_rejected(client):
    data, files = upload("laptop", views=["screen", "screen", "keyboard", "lid", "underside", "left", "right"])
    r = client.post("/api/assessments/physical", data=data, files=files, headers=HEADERS)
    assert r.status_code == 422
    assert any("Assign only one photo" in p for p in r.json()["detail"]["slot_problems"])


def test_unusable_images_request_replacement(client):
    data, files = upload("mobile")
    files[0] = ("files", ("front.jpg", photo_bytes(size=(200, 150)), "image/jpeg"))  # too small
    files[1] = ("files", ("back.jpg", photo_bytes(color=(3, 3, 3), detail=False), "image/jpeg"))  # too dark
    files[2] = ("files", ("left.jpg", b"not an image", "image/jpeg"))
    r = client.post("/api/assessments/physical", data=data, files=files, headers=HEADERS)
    assert r.status_code == 422
    issues = {i["view"]: i["problem"] for i in r.json()["detail"]["image_issues"]}
    assert "too small" in issues["front"]
    assert "too dark" in issues["back"]
    assert "could not be read" in issues["left"]


def test_extra_detail_photos_are_allowed(client):
    data, files = upload("mobile", views=["front", "back", "left", "right", "top", "bottom", "detail", "detail"])
    r = client.post("/api/assessments/physical", data=data, files=files, headers=HEADERS)
    assert r.status_code == 200


def test_mock_result_is_labelled_and_keeps_one_view_damage(client):
    data, files = upload("mobile")
    r = client.post(
        "/api/assessments/physical", data=data, files=files, headers={**HEADERS, "X-Mock-Scenario": "visible_damage"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "simulated"
    assert "not analyzed" in body["summary"]
    damage = [o for o in body["observations"] if o["kind"] == "physical_damage"]
    assert damage and damage[0]["views"] == ["front"]
    assert body["view_check"] == "slot_assignment_only"


def test_assessment_id_header_required(client):
    data, files = upload("mobile")
    r = client.post("/api/assessments/physical", data=data, files=files)
    assert r.status_code == 422


def test_follow_up_disagreement_does_not_clear_mock_risk(client):
    data, files = upload("mobile")
    phys = client.post(
        "/api/assessments/physical", data=data, files=files, headers={**HEADERS, "X-Mock-Scenario": "suspected_risk"}
    ).json()
    risk = next(o for o in phys["observations"] if o["kind"] == "suspected_safety_risk")
    import json

    r = client.post(
        "/api/assessments/follow-up",
        data={"device_type": "mobile", "observation": json.dumps(risk), "response": "disagree", "note": "It is a case", "views": ["followup"]},
        files=[("files", ("close.jpg", photo_bytes(), "image/jpeg"))],
        headers=HEADERS,
    )
    assert r.status_code == 200
    assert r.json()["outcome"] == "unresolved"


def heic_bytes(size=(800, 600)) -> bytes:
    import io

    import pillow_heif
    from PIL import Image, ImageDraw

    pillow_heif.register_heif_opener()
    image = Image.new("RGB", size, (120, 130, 140))
    draw = ImageDraw.Draw(image)
    for i in range(0, size[0], 20):
        draw.line([(i, 0), (size[0] - i, size[1])], fill=(i % 255, 40, 200), width=3)
    buf = io.BytesIO()
    image.save(buf, format="HEIF")
    return buf.getvalue()


def test_heic_photo_is_accepted_and_converted_to_jpeg(configure):
    from app.services.image_assessment import UploadedImage, check_image

    settings = configure()
    prepared, issues = check_image(UploadedImage("front", "IMG_0001.HEIC", heic_bytes()), settings)
    assert prepared is not None and not [i for i in issues if i.blocking]
    assert prepared.data[:3] == b"\xff\xd8\xff"  # JPEG, so the provider never receives HEIC


def test_heic_upload_runs_full_quality_checks(client):
    data, files = upload("mobile")
    files[0] = ("files", ("IMG_0001.HEIC", heic_bytes(), "image/heic"))
    files[1] = ("files", ("IMG_0002.HEIC", heic_bytes(size=(300, 200)), "image/heic"))  # too small
    r = client.post("/api/assessments/physical", data=data, files=files, headers=HEADERS)
    assert r.status_code == 422
    issues = {i["view"]: i["problem"] for i in r.json()["detail"]["image_issues"]}
    assert "front" not in issues
    assert "too small" in issues["back"]


def test_heic_preview_endpoint_returns_small_jpeg(client):
    r = client.post("/api/photos/preview", files={"file": ("IMG_0001.HEIC", heic_bytes(size=(2000, 1500)), "image/heic")})
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "no-store"
    from io import BytesIO

    from PIL import Image

    preview = Image.open(BytesIO(r.content))
    assert preview.format == "JPEG" and max(preview.size) <= 800


def test_preview_endpoint_rejects_non_images_and_oversized_files(client, configure):
    assert client.post("/api/photos/preview", files={"file": ("x.heic", b"not an image", "image/heic")}).status_code == 422
    configure(max_upload_mb=0.001)
    assert client.post("/api/photos/preview", files={"file": ("big.heic", b"\x00" * 5000, "image/heic")}).status_code == 422


def test_preview_endpoint_never_uses_paid_providers(configure, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.providers import openai_provider
    from app.services.usage_tracking import get_tracker

    configure(app_mode="live", openai_api_key="sk-test")
    monkeypatch.setattr(openai_provider, "create", lambda: (_ for _ in ()).throw(AssertionError("provider called")))
    r = TestClient(app).post("/api/photos/preview", files={"file": ("a.heic", heic_bytes(), "image/heic")})
    assert r.status_code == 200
    assert not get_tracker().path.exists()


def _format_bytes(fmt: str, mode: str = "RGB", **kwargs) -> bytes:
    import io

    import pillow_heif
    from PIL import Image, ImageDraw

    pillow_heif.register_heif_opener()
    image = Image.new("RGB", (800, 600), (120, 130, 140))
    draw = ImageDraw.Draw(image)
    for i in range(0, 800, 20):
        draw.line([(i, 0), (800 - i, 600)], fill=(i % 255, 40, 200), width=3)
    if mode == "I;16":  # real 16-bit range (0–65535)
        image = image.convert("L").convert("I").point(lambda v: v * 257).convert("I;16")
    elif mode != "RGB":
        image = image.convert(mode)
    buf = io.BytesIO()
    image.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


import pytest  # noqa: E402


@pytest.mark.parametrize(
    "name, fmt, mode, kwargs",
    [
        ("IMG_0001.JPG", "JPEG", "RGB", {}),
        ("photo.jpeg", "JPEG", "CMYK", {}),
        ("IMG_0002.JPG", "MPO", "RGB", {"save_all": True}),  # iPhone/camera JPEG with extra pictures
        ("screen.PNG", "PNG", "RGB", {}),
        ("cutout.png", "PNG", "RGBA", {}),
        ("palette.png", "PNG", "P", {}),
        ("scan.png", "PNG", "I;16", {}),
        ("photo.WEBP", "WEBP", "RGB", {}),
        ("cutout.webp", "WEBP", "RGBA", {}),
        ("IMG_0003.HEIC", "HEIF", "RGB", {}),
    ],
)
def test_every_supported_format_is_accepted_and_sent_as_jpeg(configure, name, fmt, mode, kwargs):
    from app.services.image_assessment import UploadedImage, check_image, make_preview

    settings = configure()
    data = _format_bytes(fmt, mode, **kwargs)
    prepared, issues = check_image(UploadedImage("front", name, data), settings)
    assert prepared is not None, issues
    assert not [i for i in issues if i.blocking]
    assert prepared.data[:3] == b"\xff\xd8\xff"
    assert make_preview(data)[:3] == b"\xff\xd8\xff"


def test_transparent_png_is_placed_on_white_not_black(configure):
    import io

    from PIL import Image

    from app.services.image_assessment import UploadedImage, check_image

    image = Image.new("RGBA", (800, 600), (0, 0, 0, 0))  # fully transparent
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    prepared, issues = check_image(UploadedImage("front", "blank.png", buf.getvalue()), configure())
    # Transparent areas become white, so it is never misreported as "too dark".
    assert not any("too dark" in i.problem for i in issues)
