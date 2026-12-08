"""恰好等于页帽的对照稿：两档都原样入列。

红线（对照稿不得被超页裁决误伤）：
- 申报 20 页（page-over-jia 的截断值）在截断档原样入列，页数仍 20；
- 同一份 20 页稿在拒绝档也原样入列，页数仍 20；
- 两档都不留「截到帽内」或「整笔拒绝」裁决，是「原样」；
- 两档下都能开打。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import Api, check, find_job, finish  # noqa: E402

CAP = 20


def submit_and_check(api: Api, title: str, mouth: str) -> int:
    if mouth != "截到帽内":
        api.call("PUT", "/页帽/超页口", {"page_over_mode": mouth})
    resp = api.call("POST", "/作业", {"title": title, "head_id": "head-a", "pages": CAP})
    check(f"{mouth}档：恰好等于页帽原样入列", resp["入列"] is True, str(resp))
    check(f"{mouth}档：裁决=原样", resp["裁决"] == "原样", str(resp))
    check(f"{mouth}档：页数保持 20", resp["job"]["pages"] == CAP, str(resp["job"]))
    jid = resp["job"]["id"]
    api.call("POST", f"/作业/{jid}/开打")
    api.call("POST", f"/作业/{jid}/收口")
    return jid


def main() -> None:
    api = Api()
    try:
        api.wait_ready()
        cap_read = api.call("GET", "/页帽")
        check("页帽旁读为 20", cap_read["页帽"] == CAP, str(cap_read))
        check("旁读预演截断档：20 页原样", cap_read["对照稿_35页"]["截到帽内"]["入列"] is True)

        jid_trim = submit_and_check(api, "exact-hat-trim", "截到帽内")
        jid_rej = submit_and_check(api, "exact-hat-reject", "整笔拒绝")

        sub_trim = next(s for s in api.call("GET", "/提交册") if s["title"] == "exact-hat-trim")
        sub_rej = next(s for s in api.call("GET", "/提交册") if s["title"] == "exact-hat-reject")
        check("截断档提交册裁决=原样", sub_trim["verdict"] == "原样", str(sub_trim))
        check("拒绝档提交册裁决=原样", sub_rej["verdict"] == "原样", str(sub_rej))
        check("对照稿无截到帽内痕迹", "截到帽内" not in {sub_trim["verdict"], sub_rej["verdict"]})
        check("对照稿无整笔拒绝痕迹", "整笔拒绝" not in {sub_trim["verdict"], sub_rej["verdict"]})

        seam = api.call("GET", "/合缝")
        check("两档对照稿后合缝一致", seam["一致"] is True, str(seam["问题"]))
        check("两笔均在列", find_job(api, "exact-hat-trim") is not None and find_job(api, "exact-hat-reject") is not None)
        check("两笔都已收口", all(
            next(j for j in api.call("GET", "/作业") if j["id"] == x)["status"] == "已完成"
            for x in (jid_trim, jid_rej)
        ))
    finally:
        api.cleanup()
    finish("exact_hat_passthrough")


if __name__ == "__main__":
    main()
