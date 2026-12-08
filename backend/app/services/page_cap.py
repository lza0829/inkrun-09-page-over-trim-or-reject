"""超页裁决总线：按提交时钉住的口档，把裁决交给唯一一个实现。

- 截到帽内档 → page_cap_trim.adjudicate；截断入列，列上页数不超过页帽。
- 整笔拒绝档 → page_cap_reject.adjudicate；超页单不落 jobs 行，列上没有、开打手取不到。
两档互斥：一次提交只走一个实现，截断入列与整笔拒绝永远不会串。
"""
from __future__ import annotations

from app.services import page_cap_reject, page_cap_trim

MOUTH_TRIM = page_cap_trim.MOUTH
MOUTH_REJECT = page_cap_reject.MOUTH
MOUTHS = (MOUTH_TRIM, MOUTH_REJECT)

_IMPLS = {
    MOUTH_TRIM: page_cap_trim.adjudicate,
    MOUTH_REJECT: page_cap_reject.adjudicate,
}


def is_valid_mouth(mouth: str | None) -> bool:
    return mouth in MOUTHS


def adjudicate(declared_pages: int, page_cap: int, mouth: str) -> dict:
    """唯一裁决入口。非法口档直接拒，绝不猜一个默认档去入列。"""
    if mouth not in _IMPLS:
        raise ValueError(f"超页口只认{MOUTH_TRIM}/{MOUTH_REJECT}，收到{mouth!r}")
    if declared_pages < 1:
        raise ValueError("申报页数至少 1 页")
    result = _IMPLS[mouth](declared_pages, page_cap)
    result["口档"] = mouth
    return result
