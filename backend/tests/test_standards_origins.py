from django.test import override_settings

from apps.standards.origins import app_origins

BASE = dict(
    STANDARDS_APP_ORIGINS=["http://demo.localhost:4200"],
    STANDARDS_TENANT_ORIGINS=True,
    STANDARDS_CONTENT_ORIGIN="https://content.soteriaforge.online",
    ROOT_DOMAIN="soteriaforge.online",
    ADMIN_ROOT_DOMAIN="admin.soteriaforge.online",
)


@override_settings(**BASE)
def test_tenant_sites_are_added_for_its_own_launches():
    assert app_origins("acme") == [
        "http://demo.localhost:4200",
        "https://acme.soteriaforge.online",
        "https://acme.admin.soteriaforge.online",
    ]
    assert "https://acme.soteriaforge.online" not in app_origins("other")
    assert app_origins(None) == ["http://demo.localhost:4200"]


@override_settings(**BASE)
def test_content_and_platform_hosts_never_count_as_apps():
    assert "https://content.soteriaforge.online" not in app_origins("content")
    assert app_origins("files") == ["http://demo.localhost:4200"]
    assert app_origins("a.b") == ["http://demo.localhost:4200"]


@override_settings(**{**BASE, "STANDARDS_TENANT_ORIGINS": False})
def test_fixed_list_only_when_turned_off():
    assert app_origins("acme") == ["http://demo.localhost:4200"]
