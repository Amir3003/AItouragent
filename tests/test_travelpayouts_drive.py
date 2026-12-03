"""The Travelpayouts Drive pop-under script is gone: no tpembars.com loader in the page and no CSP allowance for it."""

from pathlib import Path

import security

STATIC = Path(__file__).resolve().parent.parent / "static"


def test_index_html_has_no_partner_script_and_no_inline_script():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "tpembars" not in html and "Travelpayouts Drive" not in html
    head = html[html.index("<head>"):html.index("</head>")]
    assert "<script" not in head                                    # nothing is injected from the head any more


def test_served_page_and_csp_do_not_mention_tpembars(client):
    r = client.get("/")
    assert r.status_code == 200 and "tpembars" not in r.text
    csp = r.headers["content-security-policy"]
    assert "tpembars" not in csp
    script_src = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
    assert script_src.strip() == "script-src 'self' https://unpkg.com"
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src and "sha256-" not in script_src


def test_csp_builder_has_no_partner_hosts():
    assert "tpembars" not in security.build_csp()
    assert not hasattr(security, "partner_inline_script_hashes")
