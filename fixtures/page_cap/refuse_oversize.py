"""拒绝档：页帽 20，page-over-yi 申报 35 页 → 整笔拒绝，列上不出现、开打手取不到。

红线：
- 假脱机列里没有这笔（不是半截稿、不是 20 页的截断稿）；
- 开打手取不到（作业列表里查无此号）；
- 提交册留一笔整笔拒绝裁决供审计；
- 裁决不得带任何截断痕迹（不得出现截断入列的列项）。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import Api, check, find_job, finish  # noqa: E402

CAP = 20


def main() -> None:
    api = Api()
    try:
        api.wait_ready()
        cap_read = api.call("GET", "/页帽")
        check("页帽旁读为 20", cap_read["页帽"] == CAP, str(cap_read))
        api.call("PUT", "/页帽/超页口", {"page_over_mode": "整笔拒绝"})
        cap_read = api.call("GET", "/页帽")
        check("超页口已拨到整笔拒绝", cap_read["超页口"] == "整笔拒绝", str(cap_read))
        preview = cap_read["对照稿_35页"]["整笔拒绝"]
        check("旁读预演：拒绝档不入列", preview["入列"] is False, str(preview))

        resp = api.call("POST", "/作业", {"title": "page-over-yi", "head_id": "head-b", "pages": 35})
        check("拒绝档：不入列", resp["入列"] is False, str(resp))
        check("拒绝档：裁决=整笔拒绝", resp["裁决"] == "整笔拒绝", str(resp))
        check("拒绝档：无 job 行回执", resp["job"] is None, str(resp))

        jobs = api.call("GET", "/作业")
        check("假脱机列上没有 page-over-yi", find_job(api, "page-over-yi") is None, str(jobs))
        check("作业列表里没有 35 页超页稿", all(j["pages"] <= CAP for j in jobs), str(jobs))
        check("拒绝后没有凭空造作业", len(jobs) == 0, str(jobs))

        # 开打手取不到：拿一个不存在的号去开打必须被拒
        try:
            api.call("POST", "/作业/1/开打", expect=400)
            ok = True
        except AssertionError:
            ok = False
        check("开打手取不到被拒单", ok and find_job(api, "page-over-yi") is None)

        sub = next(s for s in api.call("GET", "/提交册") if s["title"] == "page-over-yi")
        check("提交册留整笔拒绝裁决", sub["verdict"] == "整笔拒绝", str(sub))
        check("拒绝裁决不挂作业号", sub["job_id"] is None, str(sub))
        check("提交册记申报 35 / 帽 20", sub["declared_pages"] == 35 and sub["page_cap"] == CAP, str(sub))

        seam = api.call("GET", "/合缝")
        check("合缝一致", seam["一致"] is True, str(seam["问题"]))
        check("合缝旁读超页口=整笔拒绝", seam["超页口"] == "整笔拒绝", str(seam))
    finally:
        api.cleanup()
    finish("refuse_oversize")


if __name__ == "__main__":
    main()
