import json
from pathlib import Path

from app.storage.ndjson import (
    _sanitize_prefix,
    _dated_path,
    ensure_ndjson_dir,
    append_ndjson_record,
)
from app.settings import AppSettings

def test_sanitize_prefix_removes_slashes():
    assert _sanitize_prefix("../../etc/passwd") == "etcpasswd"
    assert _sanitize_prefix("../") == "data"
    assert _sanitize_prefix("leads") == "leads"
    assert _sanitize_prefix("my-prefix_01") == "my-prefix_01"

def test_sanitize_prefix_empty_fallback():
    assert _sanitize_prefix("") == "data"
    assert _sanitize_prefix("///") == "data"

def test_dated_path_uses_safe_prefix():
    path = _dated_path(Path("/tmp"), "../../evil")
    assert ".." not in str(path)
    assert path.parent == Path("/tmp")

def test_ensure_ndjson_dir_creates(tmp_path):
    target = tmp_path / "sub" / "dir"
    assert ensure_ndjson_dir(target) is True
    assert target.is_dir()

def test_append_ndjson_record_writes(tmp_path):
    settings = AppSettings(ndjson_dir=str(tmp_path), ndjson_retention_days=0)
    record = {"email": "test@test.com", "type": "contact"}
    result = append_ndjson_record(tmp_path, "leads", record, settings)
    assert result is True

    files = list(tmp_path.glob("*.ndjson"))
    assert len(files) == 1
    content = files[0].read_text()
    data = json.loads(content.strip())
    assert data["email"] == "test@test.com"

def test_append_ndjson_record_invalid_json(tmp_path):
    settings = AppSettings(ndjson_dir=str(tmp_path), ndjson_retention_days=0)

    record = {"bad": object()}
    result = append_ndjson_record(tmp_path, "leads", record, settings)
    assert result is False
