from __future__ import annotations

from typing import Any

def allowed_base_url(app_obj: Any) -> str:
    hosts = getattr(app_obj.state.settings, "allowed_hosts", None) or ["localhost"]
    return f"http://{hosts[0]}"
