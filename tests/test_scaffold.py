"""Offline safety and render checks; never consume Gemini quota."""

from pathlib import Path
import socket
import ssl
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from google.genai import errors
from pydantic import ValidationError
import pytest
from streamlit.testing.v1 import AppTest

from job_detector.models.health import ConnectivityResponse
from job_detector.services.gemini import GeminiCheckError, check_connectivity, generate

ROOT = Path(__file__).resolve().parents[1]


def test_app_starts_offline_without_consent_or_cv_access():
    with patch("google.genai.Client", side_effect=AssertionError("UI must stay offline")):
        app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=45)
    assert not app.exception
    assert next(b for b in app.button if b.label == "Analyze Job").disabled
    assert not app.checkbox[0].value
    assert [field.label for field in app.text_area] == ["Job description"]
    assert any("locked" in caption.value for caption in app.caption)


@pytest.mark.parametrize("payload", [
    '{"status":"ready","image_color":"red"}',
    '{"status":"ready"}',
    '{"status":"ready","image_color":"blue","extra":"untrusted"}',
    "not JSON",
])
def test_probe_contract_rejects_invalid_responses(payload):
    with pytest.raises(ValidationError):
        ConnectivityResponse.model_validate_json(payload)


def test_empty_key_fails_before_network_access():
    with patch("google.genai.Client") as client:
        with pytest.raises(GeminiCheckError, match="missing or empty"):
            check_connectivity(" ")
        client.assert_not_called()


def test_raw_errors_are_not_exposed():
    with patch("google.genai.Client", side_effect=RuntimeError("sensitive-provider-body")):
        with pytest.raises(GeminiCheckError) as result:
            check_connectivity("fake-test-key")
    assert "sensitive-provider-body" not in str(result.value)
    assert "fake-test-key" not in str(result.value)


@pytest.mark.parametrize("cause, label", [
    (PermissionError("private details"), "outbound HTTPS permissions"),
    (socket.gaierror("private details"), "DNS"),
    (ssl.SSLError("private details"), "TLS"),
    (TimeoutError("private details"), "timed out"),
])
def test_nested_transport_failures_are_distinguished_without_leaks(cause, label):
    wrapped = RuntimeError("private details")
    wrapped.__cause__ = cause
    with patch("google.genai.Client", side_effect=wrapped):
        with pytest.raises(GeminiCheckError) as result:
            check_connectivity("fake-test-key")
    assert label in str(result.value)
    assert "private details" not in str(result.value)


@pytest.mark.parametrize("code, attempts", [(503, 2), (429, 1), (403, 1)])
def test_generation_retry_is_bounded_and_skips_quota_and_auth(code, attempts):
    error_type = errors.ServerError if code == 503 else errors.ClientError
    error = error_type(code, {"error": {"code": code, "message": "private details"}})
    with patch("google.genai.Client") as factory, patch("job_detector.services.gemini.time.sleep"):
        call = factory.return_value.__enter__.return_value.models.generate_content
        call.side_effect = error
        with pytest.raises(GeminiCheckError, match=f"HTTP {code}"):
            generate("fake", "diagnostic", ConnectivityResponse, {})
        assert call.call_count == attempts


@pytest.mark.parametrize("code", [403, 429, 503])
def test_provider_errors_keep_status_but_hide_response_body(code):
    error_type = errors.ServerError if code >= 500 else errors.ClientError
    provider_error = error_type(code, {"error": {"code": code, "message": "sensitive-provider-body"}})
    with patch("google.genai.Client", side_effect=provider_error):
        with pytest.raises(GeminiCheckError) as result:
            check_connectivity("fake-test-key")
    assert f"HTTP {code}" in str(result.value)
    assert "sensitive-provider-body" not in str(result.value)
    assert "fake-test-key" not in str(result.value)


def test_probe_validates_output_and_closes_client():
    client = MagicMock()
    client.__enter__.return_value = client
    client.models.list.return_value = [SimpleNamespace(name="models/test-flash", supported_actions=["generateContent"])]
    client.models.generate_content.return_value = SimpleNamespace(text='{"status":"ready","image_color":"blue"}')
    with patch("google.genai.Client", return_value=client):
        result = check_connectivity("fake-test-key", "test-flash")
    assert result.status == "ready"
    assert result.image_color == "blue"
    client.__exit__.assert_called_once()
