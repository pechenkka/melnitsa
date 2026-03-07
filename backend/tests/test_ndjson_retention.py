from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

from app.storage.ndjson import remove_old_ndjson_files

def _touch(path: Path, *, mtime: datetime) -> None:
    path.write_text("data", encoding="utf-8")
    timestamp = mtime.timestamp()
    os.utime(path, (timestamp, timestamp))

def test_remove_old_ndjson_files_removes_only_expired(tmp_path: Path) -> None:
    now = datetime(2024, 2, 1, tzinfo=timezone.utc)
    keep = tmp_path / "keep.ndjson"
    expired = tmp_path / "expired.ndjson"
    other = tmp_path / "notes.txt"

    _touch(keep, mtime=now - timedelta(days=5))
    _touch(expired, mtime=now - timedelta(days=45))
    _touch(other, mtime=now - timedelta(days=60))

    removed = remove_old_ndjson_files(tmp_path, 30, now=now)

    assert expired in removed
    assert keep.exists()
    assert other.exists()
    assert not expired.exists()

def test_remove_old_ndjson_files_disabled_when_zero(tmp_path: Path) -> None:
    now = datetime(2024, 2, 1, tzinfo=timezone.utc)
    expired = tmp_path / "expired.ndjson"
    _touch(expired, mtime=now - timedelta(days=60))

    removed = remove_old_ndjson_files(tmp_path, 0, now=now)

    assert removed == []
    assert expired.exists()
