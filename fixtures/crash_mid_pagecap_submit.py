"""提交飞行中杀 API：重启后不得半截列项。

做法：
1. API 以 INKRUN_FAULT_HOLD_AFTER_INSERT_MS 起跑，提交事务会停在「jobs 行已插入、
   尚未 COMMIT」的飞行中；
2. 夹具发一笔 35 页截断提交后立刻杀掉 API 进程；
3. 同一份库文件重启 API（不再开故障钩子）；
4. 断言：列上要么整笔在（页数<=20、申报 35 留档、提交册有裁决），要么整笔不在，
   不存在「jobs 有行但提交册没裁决」或「页数半截」的半截列项。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "page_cap"))
from _harness import Api, check, finish  # noqa: E402

CAP = 20
TITLE = "page-over-crash"


def main() -> None:
    api = Api(env_extra={"INKRUN_FAULT_HOLD_AFTER_INSERT_MS": "1200"})
    try:
        api.wait_ready()
        api.call("PUT", "/页帽/超页口", {"page_over_mode": "截到帽内"})
        # 飞行中发提交，0.4s 后（钩子停 1.2s 未完）SIGKILL 暴死
        api.kill_mid_submit("/作业", {"title": TITLE, "head_id": "head-a", "pages": 35}, wait_started=0.4)
        check("杀进程前 API 已死", api.proc.poll() is not None)

        # 同一份库文件重启（不开故障钩子）
        api.restart()
        jobs = api.call("GET", "/作业")
        subs = api.call("GET", "/提交册")

        rows = [j for j in jobs if j["title"] == TITLE]
        sub_rows = [s for s in subs if s["title"] == TITLE]
        if rows:
            # 整笔在：必须页数合规、申报留档、提交册同步有裁决
            j = rows[0]
            check("重启后整笔在：只有一笔", len(rows) == 1, str(rows))
            check("重启后整笔在：页数不超过页帽", j["pages"] <= CAP, str(j))
            check("重启后整笔在：申报 35 留档", j["declared_pages"] == 35, str(j))
            check(
                "重启后整笔在：提交册有对应裁决",
                len(sub_rows) == 1 and sub_rows[0]["job_id"] == j["id"],
                f"{sub_rows} {j}",
            )
        else:
            check("重启后整笔不在", True)
            # 整笔不在：不得留一截提交册裁决挂着不存在的作业
            check("重启后整笔不在：提交册无悬挂裁决", not sub_rows, str(sub_rows))

        # 共性红线：不存在「jobs 有行、提交册无裁决」的半截列项
        job_ids = {j["id"] for j in jobs}
        sub_job_ids = {s["job_id"] for s in subs if s["job_id"] is not None}
        check("无半截列项：jobs 每笔都有提交册裁决", job_ids <= sub_job_ids, f"jobs={job_ids} subs={sub_job_ids}")
        check("无半截列项：每笔列项页数不超页帽", all(j["pages"] <= CAP for j in jobs), str(jobs))

        seam = api.call("GET", "/合缝")
        check("重启后合缝一致", seam["一致"] is True, str(seam["问题"]))
    finally:
        api.cleanup()
    finish("crash_mid_pagecap_submit")


if __name__ == "__main__":
    main()
