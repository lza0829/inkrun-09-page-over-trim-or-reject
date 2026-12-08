"""截断档：页帽 20，page-over-jia 申报 35 页 → 截到帽内仍入列、可开打。

红线：
- 列上必须有这笔，且列上页数不超过 20；
- 截断入列的申报页数（35）必须留档，存法由实现自定，但审计读得到；
- 开打手能取到并成功开打，收口只算入列的 20 页；
- 该笔不得被整笔拒绝档的裁决污染（提交册裁决=截到帽内）。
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
        # 主路径：口档=截到帽内（种子默认）
        cap_read = api.call("GET", "/页帽")
        check("页帽旁读为 20", cap_read["页帽"] == CAP, str(cap_read))
        check("默认超页口=截到帽内", cap_read["超页口"] == "截到帽内", str(cap_read))

        resp = api.call("POST", "/作业", {"title": "page-over-jia", "head_id": "head-a", "pages": 35})
        check("截断档：超页稿仍入列", resp["入列"] is True, str(resp))
        check("截断档：裁决=截到帽内", resp["裁决"] == "截到帽内", str(resp))
        jid = resp["job"]["id"]
        check("截断档：列上页数不超过页帽", resp["job"]["pages"] <= CAP, str(resp["job"]))
        check("截断档：申报页数 35 仍留档", resp["job"]["declared_pages"] == 35, str(resp["job"]))
        check("截断档：入列页数=页帽", resp["job"]["pages"] == CAP, str(resp["job"]))

        listed = find_job(api, "page-over-jia")
        check("假脱机列上有 page-over-jia", listed is not None and listed["id"] == jid)
        check("列读页数也 <= 20", listed and listed["pages"] <= CAP, str(listed))

        # 开打手取得到
        first = api.call("GET", "/作业")
        queued = [j for j in first if j["status"] == "排队"]
        check("开打手取得到该笔", any(j["id"] == jid for j in queued))
        started = api.call("POST", f"/作业/{jid}/开打")
        check("截断稿能开打", started["status"] == "开打中", str(started))
        done = api.call("POST", f"/作业/{jid}/收口")
        check("截断稿能收口", done["status"] == "已完成", str(done))
        head = next(h for h in api.call("GET", "/机头") if h["id"] == "head-a")
        check("收口只计 20 页", head["pages_done"] == CAP, str(head))

        sub = next(s for s in api.call("GET", "/提交册") if s["title"] == "page-over-jia")
        check("提交册留截断裁决", sub["verdict"] == "截到帽内" and sub["job_id"] == jid, str(sub))
        check("提交册记申报 35 / 帽 20", sub["declared_pages"] == 35 and sub["page_cap"] == CAP, str(sub))

        seam = api.call("GET", "/合缝")
        check("合缝一致", seam["一致"] is True, str(seam["问题"]))
        check("合缝旁读页帽 20", seam["页帽"] == CAP, str(seam))
    finally:
        api.cleanup()
    finish("trim_to_hat")


if __name__ == "__main__":
    main()
