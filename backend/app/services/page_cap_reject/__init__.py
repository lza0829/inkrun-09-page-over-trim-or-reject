"""超页口「整笔拒绝」档：超页稿整单作废，假脱机列里不出现，开打手取不到。

本档只拒「超页」；恰好等于页帽或不足页帽的稿原样入列。
拒绝不落 jobs 行（否则列上会出现半截稿），只在提交册留一笔裁决供审计。
"""
from __future__ import annotations

MOUTH = "整笔拒绝"
VERDICT_PASS = "原样"
VERDICT_REJECT = "整笔拒绝"


def adjudicate(declared_pages: int, page_cap: int) -> dict:
    if declared_pages <= page_cap:
        return {
            "裁决": VERDICT_PASS,
            "入列": True,
            "入列页数": declared_pages,
            "说明": f"申报{declared_pages}页未超页帽{page_cap}，原样入列",
        }
    return {
        "裁决": VERDICT_REJECT,
        "入列": False,
        "入列页数": None,
        "说明": f"申报{declared_pages}页超页帽{page_cap}，整笔拒绝，单已作废",
    }
