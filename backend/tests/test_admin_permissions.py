from app.db.models.admin_role import AdminPermission

def test_all_permissions_is_list():
    assert isinstance(AdminPermission.ALL_PERMISSIONS, list)
    assert len(AdminPermission.ALL_PERMISSIONS) > 0

def test_export_csv_in_all_permissions():
    assert AdminPermission.EXPORT_CSV in AdminPermission.ALL_PERMISSIONS

def test_superuser_permissions_contains_all():
    sp = AdminPermission.superuser_permissions()
    for perm in AdminPermission.ALL_PERMISSIONS:
        assert perm in sp

def test_editor_permissions_subset():
    editor = set(AdminPermission.editor_permissions().split(","))
    all_perms = set(AdminPermission.ALL_PERMISSIONS)
    assert editor.issubset(all_perms)

def test_viewer_permissions_subset():
    viewer = set(AdminPermission.viewer_permissions().split(","))
    all_perms = set(AdminPermission.ALL_PERMISSIONS)
    assert viewer.issubset(all_perms)

def test_permission_string_format():
    for perm in AdminPermission.ALL_PERMISSIONS:
        assert "." in perm, f"Permission {perm} lacks dot separator"
        parts = perm.split(".")
        assert len(parts) == 2
        assert all(part.replace("_", "").isalpha() for part in parts)

def test_no_duplicate_permissions():
    assert len(AdminPermission.ALL_PERMISSIONS) == len(
        set(AdminPermission.ALL_PERMISSIONS)
    )
