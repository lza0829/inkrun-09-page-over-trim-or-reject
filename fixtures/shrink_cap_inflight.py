"""提交飞行中改页帽：不得与口档对打。

做法：API 以 INKRUN_FAULT_HOLD_AFTER_CAP_DECISION_MS 起跑——提交在「口档与页帽已
钉死、尚在落库飞行中」处停顿。此时夹具用另一个 HTTP 请求把页帽从 20 改到 25。
断言：
- 飞行中那笔按提交入口钉死的 20 页帽裁决（35 页 → 截到 20），不被新帽 25 带走；
- 改帽本身成功落库，后续新提交按 25 页帽裁决；
- 改帽不改超页口，口档与页帽各记各的，不互相对打。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "page_cap"))
from _harness import Api, check, find_job, finish  # noqa: E402

OLD_CAP = 20
NEW_CAP = 25


def main() -> None:
    api = Api(env_extra={"INKRUN_FAULT_HOLD_AFTER_CAP_DECISION_MS": "1200"})
    try:
        api.wait_ready()
        check("初始页帽 20", api.call("GET", "/页帽")["页帽"] == OLD_CAP)

        # 在后台发飞行中提交，本次调用会在钉死后停 1.2s
        import threading

        result: dict = {}

        def _fire():
            try:
                result["resp"] = api.call("POST", "/作业", {"title": "page-over-jia", "head_id": "head-a", "pages": 35})
            except Exception as e:  # pragma: no cover
                result["err"] = str(e)

        t = threading.Thread(target=_fire, daemon=True)
        t.start()
        import time

        time.sleep(0.35)  # 已进入飞行停窗
        # 飞行中改帽：另一个请求
        api.call("PUT", "/页帽", {"page_cap": NEW_CAP})
        check("飞行中改帽已落库", api.call("GET", "/页帽")["页帽"] == NEW_CAP, str(api.call("GET", "/页帽")))
        check("改帽不动超页口", api.call("GET", "/页帽")["超页口"] == "截到帽内")
        t.join(timeout=10)
        check("飞行中提交完成", "resp" in result and "err" not in result, str(result))

        # 钉死页帽 20：截到 20，不被新帽 25 带走
        resp = result["resp"]
        check("飞行提交按钉死帽 20 裁决", resp["页帽"] == OLD_CAP, str(resp))
        check("飞行提交截到 20 页", resp["job"]["pages"] == OLD_CAP, str(resp["job"]))
        check("飞行提交页帽留档=20", resp["job"]["cap_used"] == OLD_CAP, str(resp["job"]))
        sub = next(s for s in api.call("GET", "/提交册") if s["title"] == "page-over-jia")
        check("提交册抄下钉死帽 20", sub["page_cap"] == OLD_CAP, str(sub))

        # 后续新提交按新帽 25：35 页仍超 → 截到 25
        later = api.call("POST", "/作业", {"title": "page-over-yi", "head_id": "head-b", "pages": 35})
        check("新提交按新帽 25 裁决", later["页帽"] == NEW_CAP, str(later))
        check("新提交截到 25 页", later["job"]["pages"] == NEW_CAP, str(later["job"]))
        check("新提交页帽留档=25", later["job"]["cap_used"] == NEW_CAP, str(later["job"]))

        # 旧笔页数不受新帽回溯改写
        old = find_job(api, "page-over-jia")
        check("旧笔页数仍 20，不被回溯改写", old["pages"] == OLD_CAP, str(old))
        check("旧笔申报 35 仍留档", old["declared_pages"] == 35, str(old))

        seam = api.call("GET", "/合缝")
        check("改帽飞行后合缝一致", seam["一致"] is True, str(seam["问题"]))
        check("合缝旁读页帽=25", seam["页帽"] == NEW_CAP, str(seam))
    finally:
        api.cleanup()
    finish("shrink_cap_inflight")


if __name__ == "__main__":
    main()
