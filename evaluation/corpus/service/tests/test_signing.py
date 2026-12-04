import pytest

from payhook import signing

SECRET = "whsec_unit"
BODY = b'{"id":"evt_1"}'
NOW = 1_709_649_000


def fixed(now=NOW):
    return lambda: now


def test_sign_produces_timestamp_and_v1():
    header = signing.sign(SECRET, BODY, timestamp=NOW)
    assert header.startswith(f"t={NOW},v1=")
    assert len(header.split("v1=")[1]) == 64


def test_verify_accepts_valid_signature():
    header = signing.sign(SECRET, BODY, timestamp=NOW)
    assert signing.verify(SECRET, BODY, header, now=fixed()) == NOW


def test_verify_rejects_missing_header():
    with pytest.raises(signing.SignatureError, match="missing signature header"):
        signing.verify(SECRET, BODY, None, now=fixed())


def test_verify_rejects_wrong_secret():
    header = signing.sign("whsec_other", BODY, timestamp=NOW)
    with pytest.raises(signing.SignatureError, match="mismatch"):
        signing.verify(SECRET, BODY, header, now=fixed())


def test_verify_rejects_tampered_body():
    header = signing.sign(SECRET, BODY, timestamp=NOW)
    with pytest.raises(signing.SignatureError, match="mismatch"):
        signing.verify(SECRET, BODY + b" ", header, now=fixed())


def test_verify_rejects_old_timestamp():
    header = signing.sign(SECRET, BODY, timestamp=NOW - 301)
    with pytest.raises(signing.SignatureError, match="tolerance"):
        signing.verify(SECRET, BODY, header, tolerance_seconds=300, now=fixed())


def test_verify_rejects_future_timestamp():
    header = signing.sign(SECRET, BODY, timestamp=NOW + 301)
    with pytest.raises(signing.SignatureError, match="tolerance"):
        signing.verify(SECRET, BODY, header, tolerance_seconds=300, now=fixed())


def test_verify_accepts_timestamp_at_tolerance_edge():
    header = signing.sign(SECRET, BODY, timestamp=NOW - 300)
    assert signing.verify(SECRET, BODY, header, tolerance_seconds=300, now=fixed()) == NOW - 300


def test_verify_accepts_any_of_several_signatures():
    good = signing.compute_signature(SECRET, NOW, BODY)
    header = f"t={NOW},v1={'0' * 64},v1={good}"
    assert signing.verify(SECRET, BODY, header, now=fixed()) == NOW


def test_parse_header_requires_timestamp():
    with pytest.raises(signing.SignatureError, match="missing timestamp"):
        signing.parse_header("v1=abc")


def test_parse_header_requires_v1():
    with pytest.raises(signing.SignatureError, match="missing v1"):
        signing.parse_header("t=12")


def test_parse_header_rejects_non_numeric_timestamp():
    with pytest.raises(signing.SignatureError, match="malformed"):
        signing.parse_header("t=yesterday,v1=abc")
