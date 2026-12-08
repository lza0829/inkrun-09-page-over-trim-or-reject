from __future__ import annotations
import os
import time
from app.db import db, rows, one, log
from app.services import page_cap


def list_heads():
    with db() as con:
        return rows(con, "SELECT * FROM heads ORDER BY id")


def list_jobs():
    with db() as con:
        return rows(con, "SELECT * FROM jobs ORDER BY queue_pos, id")


def list_locks():
    with db() as con:
        return rows(
            con,
            """SELECT l.head_id, l.job_id, l.held, l.since, h.name AS head_name, h.state AS head_state
               FROM locks l JOIN heads h ON h.id = l.head_id ORDER BY l.head_id""",
        )


def get_paper():
    with db() as con:
        return one(con, "SELECT * FROM paper_path WHERE id = 1")


def get_policy():
    with db() as con:
        return one(con, "SELECT * FROM policy WHERE id = 1")


def save_policy(body: dict):
    with db() as con:
        current = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        # 只拨显式上送的字段；缺省沿用现值，其它页保存策略不得带翻页帽与超页口。
        cap_raw = body.get("page_cap")
        cap = int(current.get("page_cap") or 20) if cap_raw is None else int(cap_raw)
        if cap < 1:
            raise ValueError("页帽至少 1 页")
        mouth = body.get("page_over_mode")
        if mouth is None:
            mouth = current.get("page_over_mode") or page_cap.MOUTH_TRIM
        if not page_cap.is_valid_mouth(mouth):
            raise ValueError(f"超页口只认{page_cap.MOUTH_TRIM}/{page_cap.MOUTH_REJECT}，收到{mouth!r}")
        con.execute(
            """UPDATE policy SET exclusive_mode=?, jam_fate=?, cancel_releases=?, requeue_front=?,
               page_cap=?, page_over_mode=? WHERE id=1""",
            (
                body.get("exclusive_mode", current.get("exclusive_mode", "独占开打")),
                body.get("jam_fate", current.get("jam_fate", "卡纸挂起")),
                1 if body.get("cancel_releases", bool(current.get("cancel_releases", 1))) else 0,
                1 if body.get("requeue_front", bool(current.get("requeue_front", 0))) else 0,
                cap,
                mouth,
            ),
        )
        log(con, "策略", f"假脱机策略已保存（页帽={cap}，超页口={mouth}）")
        return one(con, "SELECT * FROM policy WHERE id = 1")


def set_page_over_mode(mouth: str):
    """页帽旁读上的超页口：只拨口档，不改页帽本身。非法口档整笔拒。"""
    if not page_cap.is_valid_mouth(mouth):
        raise ValueError(f"超页口只认{page_cap.MOUTH_TRIM}/{page_cap.MOUTH_REJECT}，收到{mouth!r}")
    with db() as con:
        current = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        before = current.get("page_over_mode")
        if before != mouth:
            con.execute("UPDATE policy SET page_over_mode=? WHERE id=1", (mouth,))
            log(con, "超页口", f"超页口拨到{mouth}（原{before}）")
        return one(con, "SELECT * FROM policy WHERE id = 1")


def set_page_cap(cap: int):
    """页帽旁读：只改页帽数字。提交飞行中改帽不得与口档对打（提交入口一次钉死）。"""
    cap = int(cap)
    if cap < 1:
        raise ValueError("页帽至少 1 页")
    with db() as con:
        current = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        before = int(current.get("page_cap") or 20)
        if before != cap:
            con.execute("UPDATE policy SET page_cap=? WHERE id=1", (cap,))
            log(con, "页帽", f"页帽拨到{cap}（原{before}）")
        return one(con, "SELECT * FROM policy WHERE id = 1")


def page_cap_side_read():
    """页帽旁读：页帽数、当前超页口、两档各自对 35 页超页稿的裁决（纯旁读，不写库）。"""
    with db() as con:
        policy = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        cap = int(policy.get("page_cap") or 20)
        mouth = policy.get("page_over_mode") or page_cap.MOUTH_TRIM
        previews = {}
        for m in page_cap.MOUTHS:
            previews[m] = page_cap.adjudicate(35, cap, m)
        return {
            "页帽": cap,
            "超页口": mouth,
            "档位说明": {
                page_cap.MOUTH_TRIM: "超页截到帽内仍入列，列上有且页数不超过页帽，能开打",
                page_cap.MOUTH_REJECT: "超页整笔拒绝，列上不出现，开打手取不到",
            },
            "对照稿_35页": previews,
        }


def list_submissions(limit: int = 60):
    """提交册：每一笔申报（入列或拒绝）连同所用口档与裁决。"""
    with db() as con:
        return rows(con, "SELECT * FROM submissions ORDER BY id DESC LIMIT ?", (limit,))


def submit(title: str, head_id: str, pages: int, mouth: str | None = None):
    """提交册入列：口档可随单指定；不传则听页帽旁读上的当前口档。"""
    with db() as con:
        return _submit_conn(con, title, head_id, pages, mouth=mouth)


def _fault_hold_after_insert(con) -> None:
    """夹具钩子：把事务停在「作业已插入、尚未提交」的飞行中。

    只有 fixtures/crash_mid_pagecap_submit.py 会置这枚环境变量。此时 jobs 行
    已在连接的内存/WAL 里但尚未 COMMIT；进程被杀后整笔回滚，列上不得出现半截列项。
    """
    ms = os.environ.get("INKRUN_FAULT_HOLD_AFTER_INSERT_MS")
    if not ms:
        return
    time.sleep(int(ms) / 1000.0)


def _fault_hold_after_cap_decision() -> None:
    """夹具钩子：裁决已按钉死页帽与口档算出、落库前停顿。

    只有 fixtures/shrink_cap_inflight.py 会置这枚环境变量。停窗内改页帽不得
    反过来改写本笔的裁决（本笔页帽与口档在入口处已读成局部值）。
    """
    ms = os.environ.get("INKRUN_FAULT_HOLD_AFTER_CAP_DECISION_MS")
    if not ms:
        return
    time.sleep(int(ms) / 1000.0)


def _submit_conn(con, title: str, head_id: str, pages: int, mouth: str | None):
    """单事务：裁决与入列同一提交，妖折时要么整笔落库、要么整笔不见。

    裁决口档在进入本函数时一次钉死（显式口档 > 库内当前口档），
    落库的 submissions 行抄下所用口档，事记也抄同一口档，三处对读不串。
    """
    head = one(con, "SELECT * FROM heads WHERE id=?", (head_id,))
    if not head:
        raise ValueError("机头不存在")
    policy = one(con, "SELECT * FROM policy WHERE id = 1") or {}
    page_cap_value = int(policy.get("page_cap") or 20)
    pinned_mouth = mouth if mouth is not None else (policy.get("page_over_mode") or page_cap.MOUTH_TRIM)
    if not page_cap.is_valid_mouth(pinned_mouth):
        raise ValueError(f"超页口只认{page_cap.MOUTH_TRIM}/{page_cap.MOUTH_REJECT}，收到{pinned_mouth!r}")
    declared = max(1, int(pages))
    verdict = page_cap.adjudicate(declared, page_cap_value, pinned_mouth)
    # 夹具钩子：口档与页帽已钉死、落库前停顿。飞行中改帽不得改写本笔裁决。
    _fault_hold_after_cap_decision()

    if not verdict["入列"]:
        # 整笔拒绝：不落 jobs 行，列上没有半截稿；提交册留裁决供审计。
        con.execute(
            """INSERT INTO submissions(title, head_id, declared_pages, page_cap, page_over_mode, verdict, job_id, note)
               VALUES (?,?,?,?,?,?,?,?)""",
            (title, head_id, declared, page_cap_value, pinned_mouth, verdict["裁决"], None, verdict["说明"]),
        )
        log(con, "超页拒绝", f"《{title}》申报{declared}页超页帽{page_cap_value} · 口档={pinned_mouth} · 整笔拒绝")
        return {
            "入列": False,
            "口档": pinned_mouth,
            "裁决": verdict["裁决"],
            "申报页数": declared,
            "页帽": page_cap_value,
            "说明": verdict["说明"],
            "job": None,
        }

    listed_pages = int(verdict["入列页数"])
    mx = one(con, "SELECT COALESCE(MAX(queue_pos),0) AS m FROM jobs WHERE status IN ('排队','挂起')")
    pos = int(mx["m"]) + 1
    cur = con.execute(
        "INSERT INTO jobs(title, head_id, pages, status, queue_pos, declared_pages, cap_used)"
        " VALUES (?,?,?,?,?,?,?)",
        (title, head_id, listed_pages, "排队", pos, declared, page_cap_value),
    )
    jid = cur.lastrowid
    # 夹具钩子：命中时事务停在插入后、提交前；进程被杀 → 整笔回滚，不留半截列项。
    _fault_hold_after_insert(con)
    con.execute(
        """INSERT INTO submissions(title, head_id, declared_pages, page_cap, page_over_mode, verdict, job_id, note)
           VALUES (?,?,?,?,?,?,?,?)""",
        (title, head_id, declared, page_cap_value, pinned_mouth, verdict["裁决"], jid, verdict["说明"]),
    )
    if verdict["裁决"] == "截到帽内":
        log(con, "截断入列", f"作业#{jid}《{title}》申报{declared}页截到{listed_pages}页入列 · 口档={pinned_mouth}")
    else:
        log(con, "入队", f"作业#{jid}《{title}》进假脱机，位次 {pos} · 页数={listed_pages}")
    return {
        "入列": True,
        "口档": pinned_mouth,
        "裁决": verdict["裁决"],
        "申报页数": declared,
        "入列页数": listed_pages,
        "页帽": page_cap_value,
        "说明": verdict["说明"],
        "job": one(con, "SELECT * FROM jobs WHERE id=?", (jid,)),
    }


def start_print(job_id: int):
    with db() as con:
        job = one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("作业不存在")
        if job["status"] not in ("排队", "挂起"):
            raise ValueError(f"作业状态为{job['status']}，不能开打")
        policy = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        cap_now = int(policy.get("page_cap") or 20)
        if job["pages"] > cap_now:
            # 列上页数不得超过页帽：超页稿只能截断入列，不允许原样开打。
            raise ValueError(f"作业页数{job['pages']}超过页帽{cap_now}，不能开打")
        paper = one(con, "SELECT * FROM paper_path WHERE id=1")
        if paper and paper["jammed"]:
            raise ValueError("纸道卡纸，禁止开打")
        lock = one(con, "SELECT * FROM locks WHERE head_id=?", (job["head_id"],))
        if lock and lock["held"] and lock["job_id"] not in (None, job_id):
            raise ValueError("机头已被其它作业独占")
        con.execute(
            "UPDATE locks SET job_id=?, held=1, since=datetime('now') WHERE head_id=?",
            (job_id, job["head_id"]),
        )
        con.execute("UPDATE heads SET state=? WHERE id=?", ("开打中", job["head_id"]))
        con.execute(
            "UPDATE jobs SET status=?, queue_pos=0, note=? WHERE id=?",
            ("开打中", "机头独占已落闩", job_id),
        )
        con.execute(
            "UPDATE paper_path SET sheet_in_path=1, note=? WHERE id=1",
            ("纸道有张在途",),
        )
        log(con, "开打", f"作业#{job_id} 独占机头 {job['head_id']}")
        return one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))


def finish_print(job_id: int):
    with db() as con:
        job = one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("作业不存在")
        if job["status"] != "开打中":
            raise ValueError("仅开打中作业可收口")
        paper = one(con, "SELECT * FROM paper_path WHERE id=1")
        if paper and paper["jammed"]:
            raise ValueError("卡纸未清，不能收口成功")
        con.execute(
            "UPDATE jobs SET status=?, note=? WHERE id=?",
            ("已完成", "假脱机收口", job_id),
        )
        con.execute(
            "UPDATE heads SET state=?, pages_done=pages_done+? WHERE id=?",
            ("空闲", job["pages"], job["head_id"]),
        )
        con.execute(
            "UPDATE locks SET job_id=NULL, held=0, since=NULL WHERE head_id=?",
            (job["head_id"],),
        )
        con.execute(
            "UPDATE paper_path SET sheet_in_path=0, note=? WHERE id=1",
            ("纸道清空",),
        )
        log(con, "收口", f"作业#{job_id} 完成，释放独占")
        return one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))


def set_jam(jammed: bool, note: str = ""):
    with db() as con:
        policy = one(con, "SELECT * FROM policy WHERE id=1")
        con.execute(
            "UPDATE paper_path SET jammed=?, note=? WHERE id=1",
            (1 if jammed else 0, note or ("卡纸检出" if jammed else "卡纸已清")),
        )
        if jammed:
            active = rows(con, "SELECT * FROM jobs WHERE status='开打中'")
            fate = (policy or {}).get("jam_fate") or "卡纸挂起"
            for j in active:
                if fate == "卡纸作废":
                    con.execute(
                        "UPDATE jobs SET status=?, note=? WHERE id=?",
                        ("已作废", "卡纸作废", j["id"]),
                    )
                    con.execute(
                        "UPDATE locks SET job_id=NULL, held=0, since=NULL WHERE head_id=?",
                        (j["head_id"],),
                    )
                    con.execute("UPDATE heads SET state=? WHERE id=?", ("空闲", j["head_id"]))
                else:
                    con.execute(
                        "UPDATE jobs SET status=?, note=? WHERE id=?",
                        ("挂起", "卡纸挂起待清", j["id"]),
                    )
                    con.execute("UPDATE heads SET state=? WHERE id=?", ("卡纸", j["head_id"]))
            log(con, "卡纸", f"纸道卡纸 · 命运={fate}")
        else:
            for h in rows(con, "SELECT * FROM heads WHERE state='卡纸'"):
                lock = one(con, "SELECT * FROM locks WHERE head_id=?", (h["id"],))
                if lock and lock["held"]:
                    con.execute("UPDATE heads SET state=? WHERE id=?", ("开打中", h["id"]))
                else:
                    con.execute("UPDATE heads SET state=? WHERE id=?", ("空闲", h["id"]))
            log(con, "清卡", "纸道卡纸已清除")
        return one(con, "SELECT * FROM paper_path WHERE id=1")


def cancel_job(job_id: int):
    with db() as con:
        job = one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("作业不存在")
        if job["status"] in ("已完成", "已取消", "已作废"):
            raise ValueError("终态作业不能取消")
        policy = one(con, "SELECT * FROM policy WHERE id=1")
        release = bool((policy or {}).get("cancel_releases", 1))
        con.execute(
            "UPDATE jobs SET status=?, note=? WHERE id=?",
            ("已取消", "操作员取消", job_id),
        )
        if release or job["status"] == "开打中":
            con.execute(
                "UPDATE locks SET job_id=NULL, held=0, since=NULL WHERE head_id=? AND (job_id=? OR held=1)",
                (job["head_id"], job_id),
            )
            con.execute("UPDATE heads SET state=? WHERE id=?", ("空闲", job["head_id"]))
            con.execute(
                "UPDATE paper_path SET sheet_in_path=0, note=? WHERE id=1",
                ("取消后纸道清空",),
            )
        log(con, "取消", f"作业#{job_id} 已取消 · 释放独占={1 if release else 0}")
        return one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))


def requeue_job(job_id: int):
    with db() as con:
        job = one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job:
            raise ValueError("作业不存在")
        if job["status"] not in ("挂起", "已取消", "已作废"):
            raise ValueError("仅挂起/取消/作废可重排队")
        policy = one(con, "SELECT * FROM policy WHERE id=1")
        front = bool((policy or {}).get("requeue_front", 0))
        if front:
            con.execute("UPDATE jobs SET queue_pos = queue_pos + 1 WHERE status='排队'")
            pos = 1
        else:
            mx = one(con, "SELECT COALESCE(MAX(queue_pos),0) AS m FROM jobs WHERE status='排队'")
            pos = int(mx["m"]) + 1
        con.execute(
            "UPDATE jobs SET status=?, queue_pos=?, note=? WHERE id=?",
            ("排队", pos, "重排队入列", job_id),
        )
        lock = one(con, "SELECT * FROM locks WHERE head_id=? AND job_id=?", (job["head_id"], job_id))
        if lock and lock["held"]:
            con.execute(
                "UPDATE locks SET job_id=NULL, held=0, since=NULL WHERE head_id=?",
                (job["head_id"],),
            )
            con.execute("UPDATE heads SET state=? WHERE id=?", ("空闲", job["head_id"]))
        log(con, "重排", f"作业#{job_id} 重回假脱机 · 位次={pos} · 插队={1 if front else 0}")
        return one(con, "SELECT * FROM jobs WHERE id=?", (job_id,))


def verify_seam():
    with db() as con:
        jobs = rows(con, "SELECT * FROM jobs ORDER BY id")
        locks = list_locks() if False else rows(
            con,
            """SELECT l.head_id, l.job_id, l.held, h.state AS head_state
               FROM locks l JOIN heads h ON h.id = l.head_id""",
        )
        paper = one(con, "SELECT * FROM paper_path WHERE id=1")
        issues = []
        for lk in locks:
            if lk["held"] and lk["job_id"]:
                j = one(con, "SELECT * FROM jobs WHERE id=?", (lk["job_id"],))
                if not j:
                    issues.append(f"独占闩挂着不存在的作业#{lk['job_id']}")
                elif j["status"] not in ("开打中", "挂起"):
                    issues.append(f"机头 {lk['head_id']} 仍占作业#{lk['job_id']}，但作业已是{j['status']}")
                if lk["head_state"] == "空闲":
                    issues.append(f"机头 {lk['head_id']} 闩仍占，态却是空闲")
            if not lk["held"] and lk["head_state"] == "开打中":
                issues.append(f"机头 {lk['head_id']} 无闩却显示开打中")
        printing = [j for j in jobs if j["status"] == "开打中"]
        if printing and paper and not paper["sheet_in_path"] and not paper["jammed"]:
            issues.append("有开打中作业，纸道却无在途张")
        policy = one(con, "SELECT * FROM policy WHERE id = 1") or {}
        cap = int(policy.get("page_cap") or 20)
        mouth = policy.get("page_over_mode")
        if not page_cap.is_valid_mouth(mouth):
            issues.append(f"超页口值非法：{mouth!r}，截断入列与整笔拒绝两档串了")
        # 截断入列与整笔拒绝不得串：列上每笔页数不得超过页帽，超页申报不得原样在列。
        for j in jobs:
            if j["status"] in ("排队", "挂起", "开打中") and j["pages"] > cap:
                issues.append(
                    f"作业#{j['id']} 列上页数{j['pages']}超过页帽{cap}，截断入列与整笔拒绝串了"
                )
        # 提交册裁决与列对读：被拒单不得有 jobs 行；入列单必须能按 job_id 找到。
        for s in rows(con, "SELECT * FROM submissions ORDER BY id"):
            if s["verdict"] == "整笔拒绝" and s["job_id"] is not None:
                issues.append(f"提交册#{s['id']} 裁决整笔拒绝却挂了作业#{s['job_id']}")
            if s["verdict"] != "整笔拒绝" and s["job_id"] is not None:
                found = one(con, "SELECT id FROM jobs WHERE id=?", (s["job_id"],))
                if not found:
                    issues.append(f"提交册#{s['id']} 称已入列，作业#{s['job_id']} 却不在列上")
        return {
            "一致": len(issues) == 0,
            "问题": issues,
            "作业数": len(jobs),
            "开打中": len(printing),
            "纸道卡纸": bool(paper and paper["jammed"]),
            "页帽": cap,
            "超页口": mouth,
        }


def list_events(limit: int = 80):
    with db() as con:
        return rows(con, "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))
