from app.core.middleware import _REQUEST_ID_RE

def test_request_id_regex_accepts_valid():
    assert _REQUEST_ID_RE.match("abc-123") is not None
    assert _REQUEST_ID_RE.match("550e8400-e29b-41d4-a716-446655440000") is not None
    assert _REQUEST_ID_RE.match("req_abc.123_xyz") is not None

def test_request_id_regex_rejects_injection():
    assert _REQUEST_ID_RE.match("<script>alert(1)</script>") is None
    assert _REQUEST_ID_RE.match("id\nX-Header: inject") is None
    assert _REQUEST_ID_RE.match("") is None
    assert _REQUEST_ID_RE.match("a" * 200) is None

def test_request_id_regex_rejects_special_chars():
    assert _REQUEST_ID_RE.match("id with spaces") is None
    assert _REQUEST_ID_RE.match("id;drop table") is None
    assert _REQUEST_ID_RE.match("id\x00null") is None
