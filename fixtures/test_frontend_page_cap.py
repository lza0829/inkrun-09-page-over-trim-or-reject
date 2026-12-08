"""前端对拍先红：超页入口必须落在提交册旁，页帽旁读与开打手不得冒充它。

缺关键控件时联调不开跑，直接红。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "frontend" / "src" / "pages"


def _read(name: str) -> str:
    p = PAGES / name
    assert p.exists(), f"缺页面文件 {name}，对拍先红"
    return p.read_text(encoding="utf-8")


def test_submit_page_has_mouth_selector_next_to_ledger():
    src = _read("Submit.jsx")
    assert 'data-testid="超页选择"' in src, "提交册旁缺超页选择控件，对拍先红"
    assert "截到帽内" in src and "整笔拒绝" in src, "超页选择缺两档，对拍先红"
    assert "提交账" in src, "缺提交账，对拍先红"


def test_page_cap_page_is_side_read_only():
    src = _read("PageCap.jsx")
    assert 'data-testid="页帽"' in src, "缺页帽旁读，对拍先红"
    assert 'data-testid="超页口"' in src, "缺超页口旁读，对拍先红"
    # 旁读页不得直接入列（入口在提交册旁）
    assert "api.enqueue" not in src, "页帽旁读不得冒充提交入口"


def test_starter_shows_cap_and_declared_pages():
    src = _read("StartPrint.jsx")
    assert "申报页" in src, "开打手缺申报页列，对拍先红"
    assert "pageCap" in src, "开打手缺页帽旁读，对拍先红"


def test_verify_shows_cap_and_mouth():
    src = _read("Verify.jsx")
    assert "页帽" in src and "超页口" in src, "合缝缺页帽/超页口对读，对拍先红"
