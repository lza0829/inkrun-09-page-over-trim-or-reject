"""超页口「截到帽内」档：超页稿截到页帽仍入列，列上页数不超过页帽且能开打。

本档只裁「超页」；恰好等于页帽或不足页帽的稿原样入列，一个字都不改。
截断后的存法由本档自定：申报页数原样抄进 declared_pages，入列页数按页帽截断。
"""
from __future__ import annotations

MOUTH = "截到帽内"
VERDICT_PASS = "原样"
VERDICT_TRIM = "截到帽内"


def adjudicate(declared_pages: int, page_cap: int) -> dict:
    """返回裁决：是否入列、入列页数。纯函数，不碰库、不记事件。"""
    if declared_pages <= page_cap:
        return {
            "裁决": VERDICT_PASS,
            "入列": True,
            "入列页数": declared_pages,
            "说明": f"申报{declared_pages}页未超页帽{page_cap}，原样入列",
        }
    return {
        "裁决": VERDICT_TRIM,
        "入列": True,
        "入列页数": page_cap,
        "说明": f"申报{declared_pages}页超页帽{page_cap}，截到帽内入列",
    }
