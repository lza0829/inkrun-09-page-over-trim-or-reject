"""乙未超页稿页数禁被甲试验改写。

红线：
- 乙在 head-b 入一笔未超页稿（例如 12 页）；
- 甲在 head-a 做 35 页超页试验（截断档入列）；
- 乙稿页数、申报页数、所在列位一律原样，不得被甲的截断或拒绝试验改写；
- 一档试验完改口，乙稿仍原样；合缝一致。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import Api, check, find_job, finish  # noqa: E402

BING_PAGES = 12


def snapshot_bing(api: Api) -> dict:
    j = find_job(api, "乙未超页稿")
    assert j is not None, "乙稿必须一直在列"
    return {"pages": j["pages"], "declared": j["declared_pages"], "status": j["status"], "id": j["id"]}


def main() -> None:
    api = Api()
    try:
        api.wait_ready()
        api.call("POST", "/作业", {"title": "乙未超页稿", "head_id": "head-b", "pages": BING_PAGES})
        before = snapshot_bing(api)
        check("乙稿原样入列 12 页", before["pages"] == BING_PAGES, str(before))

        # 甲试验一：截断档，35 页超页稿
        api.call("POST", "/作业", {"title": "甲试验一", "head_id": "head-a", "pages": 35})
        mid = snapshot_bing(api)
        check("截断试验后乙稿页数不变", mid["pages"] == BING_PAGES, str(mid))
        check("截断试验后乙申报页数不变", mid["declared"] == BING_PAGES, str(mid))
        check("截断试验后乙仍在排队", mid["status"] == "排队", str(mid))

        # 甲试验二：改口为整笔拒绝，再交 35 页
        api.call("PUT", "/页帽/超页口", {"page_over_mode": "整笔拒绝"})
        api.call("POST", "/作业", {"title": "甲试验二", "head_id": "head-a", "pages": 35})
        after = snapshot_bing(api)
        check("改口后乙稿页数不变", after["pages"] == BING_PAGES, str(after))
        check("改口后乙申报页数不变", after["declared"] == BING_PAGES, str(after))
        check("改口后乙仍在排队", after["status"] == "排队", str(after))
        check("乙稿自始末同号同位", before["id"] == after["id"], f"{before} vs {after}")

        seam = api.call("GET", "/合缝")
        check("两轮试验后合缝一致", seam["一致"] is True, str(seam["问题"]))
        jobs = api.call("GET", "/作业")
        check("甲试验二的拒单不在列上", find_job(api, "甲试验二") is None, str(jobs))
        check("列上有乙稿与甲试验一（截断稿）", find_job(api, "甲试验一") is not None)
    finally:
        api.cleanup()
    finish("peer_pages_untouched")


if __name__ == "__main__":
    main()
