import pytest

from ecotracker.detection import (
    DemoDetector,
    DetectionContext,
    DetectionError,
    GeminiDetector,
    build_detector,
    parse_identification_text,
)


def test_parse_json_reply_with_fences():
    text = '```json\n{"common_name": "Tiger", "scientific_name": "Panthera tigris", ' \
           '"confidence": 91}\n```'
    result = parse_identification_text(text)
    assert result.common_name == "Tiger"
    assert result.confidence == pytest.approx(0.91)


def test_parse_legacy_key_value_reply():
    result = parse_identification_text(
        "Common Name: Barn Owl\nScientific Name: Tyto alba\nConfidence: 88%")
    assert (result.scientific_name, result.confidence) == ("Tyto alba", pytest.approx(0.88))


def test_parse_unknown_reply():
    assert not parse_identification_text(
        "Common Name: Unknown\nScientific Name: Unknown\nConfidence: 0%").is_known


def test_parse_garbage_raises():
    with pytest.raises(DetectionError):
        parse_identification_text("I cannot help with that.")


def test_demo_detector_is_deterministic(registry):
    detector = DemoDetector(registry)
    first = detector.identify(b"abc", "image/jpeg")
    assert first == detector.identify(b"abc", "image/jpeg")
    assert 0.55 <= first.confidence <= 0.95
    assert first.is_known


def test_context_description():
    from datetime import datetime

    text = DetectionContext(1.5, 2.5, datetime(2026, 3, 1)).describe()
    assert "1.5000" in text and "March 2026" in text
    assert DetectionContext().describe() == ""


class _FakeResponse:
    def __init__(self, text=None, parsed=None):
        self.text = text
        self.parsed = parsed


class _FakeModels:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def generate_content(self, **kwargs):
        self.kwargs = kwargs
        return self.response


class _FakeClient:
    def __init__(self, response):
        self.models = _FakeModels(response)


def test_gemini_detector_uses_structured_output():
    client = _FakeClient(_FakeResponse(text='{"is_animal": true, "common_name": "Koala", '
                                            '"scientific_name": "Phascolarctos cinereus", '
                                            '"confidence": 0.97}'))
    detector = GeminiDetector(api_key="", client=client, model="test-model")
    result = detector.identify(b"\xff\xd8", "image/jpeg", DetectionContext(-27.5, 153.0))
    assert result.common_name == "Koala"
    config = client.models.kwargs["config"]
    assert config.response_mime_type == "application/json"
    assert client.models.kwargs["model"] == "test-model"
    assert "latitude -27.5000" in client.models.kwargs["contents"][1]
    assert detector.name == "gemini:test-model"


def test_gemini_detector_empty_response_raises():
    detector = GeminiDetector(api_key="", client=_FakeClient(_FakeResponse(text="")))
    with pytest.raises(DetectionError, match="empty"):
        detector.identify(b"x", "image/jpeg")


def test_build_detector_modes(settings, registry):
    assert build_detector(settings, registry).name == "demo"
    auto = settings.model_copy(update={"detector": "auto"})
    assert build_detector(auto, registry, api_key="k").name.startswith("gemini:")
    with pytest.raises(ValueError):
        build_detector(settings.model_copy(update={"detector": "gemini"}), registry)
    with pytest.raises(ValueError):
        build_detector(settings.model_copy(update={"detector": "nope"}), registry)
