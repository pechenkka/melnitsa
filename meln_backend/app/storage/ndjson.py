from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re

from app.settings import AppSettings

_PART_RE = re.compile(
    r"^(?P<prefix>.+)-(?P<date>\d{8})\.part-(?P<index>\d{4})\.ndjson$"
)

def remove_old_ndjson_files(
    data_dir: Path,
    retention_days: int,
    *,
    now: datetime | None = None,
) -> list[Path]:
    if retention_days <= 0:
        return []

    if now is None:
        now = datetime.now(timezone.utc)

    cutoff = now - timedelta(days=retention_days)
    removed: list[Path] = []

    try:
        candidates = list(data_dir.glob("*.ndjson"))
    except OSError:
        return removed

    for path in candidates:
        try:
            mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        except OSError:
            continue
        if mtime >= cutoff:
            continue
        try:
            path.unlink()
        except OSError:
            continue
        removed.append(path)

    return removed

@dataclass(frozen=True)
class NdjsonRotation:
    prefix: str
    rotate_bytes: int

    def target_path(self, data_dir: Path) -> Path:
        if self.rotate_bytes > 0:
            return _select_bytes_rotated_path(data_dir, self.prefix, self.rotate_bytes)
        return _dated_path(data_dir, self.prefix)

def append_ndjson_record(
    data_dir: Path,
    prefix: str,
    record: dict[str, object],
    settings: AppSettings,
) -> bool:
    if not ensure_ndjson_dir(data_dir):
        return False

    rotation = NdjsonRotation(prefix=prefix, rotate_bytes=settings.ndjson_rotate_bytes)
    try:
        line = json.dumps(record, ensure_ascii=False)
    except (TypeError, ValueError):
        return False

    path = rotation.target_path(data_dir)
    try:
        with _open_ndjson_file(path) as handle:
            handle.write(line + "\n")
        try:
            path.chmod(0o600)
        except OSError:
            pass
    except OSError:
        return False
    if settings.ndjson_retention_days > 0:
        try:
            remove_old_ndjson_files(data_dir, settings.ndjson_retention_days)
        except Exception:
            pass
    return True

def ensure_ndjson_dir(data_dir: Path) -> bool:
    try:
        data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    except OSError:
        return False

    try:
        data_dir.chmod(0o700)
    except OSError:
        pass

    return _is_dir_writable(data_dir)

def _open_ndjson_file(path: Path):
    flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
    fd = os.open(path, flags, 0o600)
    return os.fdopen(fd, "a", encoding="utf-8")

def _is_dir_writable(data_dir: Path) -> bool:
    test_path = data_dir / ".ndjson-write-test"
    try:
        fd = os.open(test_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except OSError:
        return False
    else:
        os.close(fd)
        try:
            test_path.unlink()
        except OSError:
            pass
    return True

def _sanitize_prefix(prefix: str) -> str:
    sanitized = re.sub(r"[^a-zA-Z0-9_-]", "", prefix)
    return sanitized or "data"

def _dated_path(data_dir: Path, prefix: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    safe_prefix = _sanitize_prefix(prefix)
    return data_dir / f"{safe_prefix}-{stamp}.ndjson"

def _select_bytes_rotated_path(data_dir: Path, prefix: str, rotate_bytes: int) -> Path:
    prefix = _sanitize_prefix(prefix)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    base = data_dir / f"{prefix}-{stamp}.part-0001.ndjson"
    if not base.exists():
        return base
    if _path_size(base) < rotate_bytes:
        return base

    latest_part = _latest_part_path(data_dir, prefix, stamp)
    if latest_part is None:
        return base
    if _path_size(latest_part) < rotate_bytes:
        return latest_part

    next_index = (_part_index(latest_part.name) or 0) + 1
    return data_dir / f"{prefix}-{stamp}.part-{next_index:04d}.ndjson"

def _latest_part_path(data_dir: Path, prefix: str, stamp: str) -> Path | None:
    latest_index = -1
    latest_path: Path | None = None
    for path in data_dir.glob(f"{prefix}-{stamp}.part-*.ndjson"):
        index = _part_index(path.name)
        if index is None:
            continue
        if index > latest_index:
            latest_index = index
            latest_path = path
    return latest_path

def _part_index(filename: str) -> int | None:
    match = _PART_RE.match(filename)
    if not match:
        return None
    try:
        return int(match.group("index"))
    except ValueError:
        return None

def _path_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0
