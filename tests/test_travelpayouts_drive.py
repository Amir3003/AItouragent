"""Travelpayouts Drive verification script in <head> (partner programme check) and its CSP allowance."""

import base64
import hashlib
import re
from pathlib import Path

import security

INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"
SRC = "https://tpembars.com/NjEwOTI2.js?t=610926"


def _head(html: str) -> str:
    return html[html.index("<head>"):html.index("</head>")]


def test_drive_script_is_in_the_head_with_every_attribute_unchanged():
    head = _head(INDEX.read_text(encoding="utf-8"))
    tag = re.search(r"<script\b([^>]*)>(.*?)</script>", head[head.index("Travelpayouts Drive"):], re.S)
    attrs, body = tag.group(1), tag.group(2)
    for attr in ('nowprocket', 'data-noptimize="1"', 'data-cfasync="false"', 'data-wpfc-render="false"',
                 'seraph-accel-crit="1"', 'data-no-defer="1"', 'data-cmp-ab="2"'):
        assert attr in attrs, attr
    assert f"script.src = '{SRC}';" in body and 'script.async = 1;' in body
    assert 'script.setAttribute("data-cmp-ab","2");' in body and "document.head.appendChild(script);" in body
    assert "](" not in body and "[https" not in body                                      # no markdown-link artefacts in the URL
    assert head.count(SRC) == 1                                                              # exactly one loader


def test_served_page_carries_the_script_and_the_csp_allows_exactly_that_inline_block(client):
    r = client.get("/")
    assert r.status_code == 200 and SRC in _head(r.text)
    body = re.search(r"<script nowprocket[^>]*>(.*?)</script>", r.text, re.S).group(1)
    digest = "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"
    csp = r.headers["content-security-policy"]
    script_src = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
    assert digest in script_src and "https://tpembars.com" in script_src
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src      # still no blanket inline scripts
    assert "https://tpembars.com" in next(p for p in csp.split(";") if p.strip().startswith("connect-src"))


def test_only_the_partner_loader_is_hashed_and_other_inline_scripts_stay_blocked(tmp_path):
    page = tmp_path / "index.html"
    page.write_text("<head><script>alert(1)</script><script src='/static/app.js'></script>"
                    "<script>var s='https://tpembars.com/x.js';</script></head>", encoding="utf-8")
    hashes = security.partner_inline_script_hashes(page)
    assert len(hashes) == 1
    expected = "'sha256-" + base64.b64encode(hashlib.sha256(b"var s='https://tpembars.com/x.js';").digest()).decode() + "'"
    assert hashes == [expected]
    assert security.partner_inline_script_hashes(tmp_path / "missing.html") == []
