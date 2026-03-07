from unittest.mock import patch, MagicMock

from app.main import _bootstrap_admin

def test_bootstrap_runs_with_defaults():
    app = MagicMock()
    app.state.db_engine = MagicMock()
    with patch.dict("os.environ", {}, clear=True):
        _bootstrap_admin(app)

def test_bootstrap_skips_without_engine():
    app = MagicMock()
    app.state = MagicMock(spec=[])
    with patch.dict(
        "os.environ",
        {
            "ADMIN_BOOTSTRAP_USERNAME": "admin",
            "ADMIN_BOOTSTRAP_PASSWORD": "Pass123!",
        },
    ):
        _bootstrap_admin(app)
