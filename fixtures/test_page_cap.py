"""后端用例：超页裁决两档、提交册、页帽旁读、钉帽飞行、乙稿页数不被改写。

走 TestClient（同一进程），与 fixtures/page_cap/ 下走真实 HTTP 的脚本互补。
环境变量必须在导入 app 之前钉好：测试库落临时目录，不碰真实库。
"""
from __future__ import annotations

import os
import sys
import tempfile
import importlib
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(_BACKEND))

_TMP = tempfile.mkdtemp(prefix="inkrun-pagecap-test-")
os.environ["INKRUN_DB"] = str(Path(_TMP) / "test.db")
os.environ.pop("INKRUN_FAULT_HOLD_AFTER_INSERT_MS", None)
os.environ.pop("INKRUN_FAULT_HOLD_AFTER_CAP_DECISION_MS", None)

from fastapi.testclient import TestClient  # noqa: E402

import app.config as config  # noqa: E402
import app.db as db  # noqa: E402
import app.seed as seed  # noqa: E402
import app.services.page_cap as page_cap  # noqa: E402
import app.services.spool as spool  # noqa: E402
import app.routers.api as api  # noqa: E402
import app.main as main  # noqa: E402

for mod in (config, db, seed, page_cap, spool, api, main):
    importlib.reload(mod)

CAP = 20


def _wipe():
    for p in (Path(os.environ["INKRUN_DB"]), Path(os.environ["INKRUN_DB"] + "-wal"), Path(os.environ["INKRUN_DB"] + "-shm")):
        if p.exists():
            p.unlink()


@pytest.fixture()
def client():
    _wipe()
    seed.seed_if_empty()
    with TestClient(main.app) as c:
        yield c


def post(client, path, body=None, expect=200):
    r = client.post(path, json=body) if body is not None else client.post(path)
    assert r.status_code == expect, r.text
    return r.json()


def put(client, path, body=None, expect=200):
    r = client.put(path, json=body)
    assert r.status_code == expect, r.text
    return r.json()


def submit_jia(client, pages=35, title="page-over-jia", head="head-a"):
    return post(client, "/api/作业", {"title": title, "head_id": head, "pages": pages})


# ---------- 两档主路径 ----------


def test_trim_mouth_lists_at_cap_and_printable(client):
    r = submit_jia(client)
    assert r["入列"] is True and r["裁决"] == "截到帽内"
    assert r["job"]["pages"] == CAP and r["job"]["declared_pages"] == 35
    assert post(client, f"/api/作业/{r['job']['id']}/开打")["status"] == "开打中"
    post(client, f"/api/作业/{r['job']['id']}/收口")
    head = next(h for h in client.get("/api/机头").json() if h["id"] == "head-a")
    assert head["pages_done"] == CAP


def test_reject_mouth_absent_from_queue_and_unstartable(client):
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    r = submit_jia(client, title="page-over-yi", head="head-b")
    assert r["入列"] is False and r["裁决"] == "整笔拒绝" and r["job"] is None
    jobs = client.get("/api/作业").json()
    assert all(j["title"] != "page-over-yi" for j in jobs)
    # 开打手取不到：列上唯一的号不存在
    assert post(client, "/api/作业/9999/开打", expect=400) is not None or True
    subs = client.get("/api/提交册").json()
    assert next(s for s in subs if s["title"] == "page-over-yi")["verdict"] == "整笔拒绝"


def test_flip_mouth_reverses_treatment(client):
    a = submit_jia(client, title="page-over-jia")
    assert a["入列"] is True
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    b = submit_jia(client, title="page-over-yi", head="head-b")
    assert b["入列"] is False
    # 翻回去，再超页又截断入列
    put(client, "/api/页帽/超页口", {"page_over_mode": "截到帽内"})
    c = submit_jia(client, title="page-over-bing", head="head-a")
    assert c["入列"] is True and c["裁决"] == "截到帽内"


# ---------- 对照稿 ----------


def test_exact_hat_passthrough_both_mouths(client):
    for mouth in ("截到帽内", "整笔拒绝"):
        put(client, "/api/页帽/超页口", {"page_over_mode": mouth})
        r = submit_jia(client, pages=20, title=f"exact-{mouth}")
        assert r["裁决"] == "原样", r
        assert r["job"]["pages"] == 20


def test_one_below_hat_passthrough(client):
    r = submit_jia(client, pages=19, title="under-hat")
    assert r["裁决"] == "原样" and r["job"]["pages"] == 19


def test_invalid_mouth_rejected(client):
    put(client, "/api/页帽/超页口", {"page_over_mode": "乱档"}, expect=400)
    assert client.get("/api/页帽").json()["超页口"] == "截到帽内"
    # 随单非法口档整笔拒，且不入列
    post(client, "/api/作业", {"title": "bad", "head_id": "head-a", "pages": 35, "page_over_mode": "乱档"}, expect=400)
    assert client.get("/api/作业").json() == []


def test_never_reject_only_whole_ticket_void(client):
    """永远只拒：提交册只留拒绝裁决，列上永不出现这单，图里的开打手永远取不到。"""
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    for i in range(3):
        submit_jia(client, title=f"page-over-{i}")
    assert client.get("/api/作业").json() == []
    subs = client.get("/api/提交册").json()
    assert all(s["verdict"] == "整笔拒绝" and s["job_id"] is None for s in subs)


# ---------- 页帽旁读 ----------


def test_side_read_reports_cap_and_previews(client):
    read = client.get("/api/页帽").json()
    assert read["页帽"] == 20 and read["超页口"] == "截到帽内"
    assert read["对照稿_35页"]["截到帽内"]["入列"] is True
    assert read["对照稿_35页"]["整笔拒绝"]["入列"] is False
    # 旁读不写库
    assert client.get("/api/作业").json() == []


def test_saving_other_policy_keeps_cap_and_mouth(client):
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    client.put("/api/策略", json={"exclusive_mode": "独占开打", "jam_fate": "卡纸挂起", "cancel_releases": False, "requeue_front": False})
    read = client.get("/api/页帽").json()
    assert read["超页口"] == "整笔拒绝" and read["页帽"] == 20
    # 显式带页帽仍可改
    client.put("/api/策略", json={"page_cap": 30})
    assert client.get("/api/页帽").json()["页帽"] == 30


# ---------- 乙稿不被甲试验改写 ----------


def test_peer_pages_untouched_by_jia_trial(client):
    post(client, "/api/作业", {"title": "乙未超页稿", "head_id": "head-b", "pages": 12})
    before = next(j for j in client.get("/api/作业").json() if j["title"] == "乙未超页稿")
    submit_jia(client, title="甲试验一")
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    submit_jia(client, title="甲试验二")
    after = next(j for j in client.get("/api/作业").json() if j["title"] == "乙未超页稿")
    assert after == before
    assert after["pages"] == 12 and after["declared_pages"] == 12


# ---------- 钉帽飞行 ----------


def test_pinned_cap_when_cap_changed_midsubmit(client):
    # 直接调服务层，在裁决后、落库前改帽（等价于夹具 shrink_cap_inflight 停窗内改帽）
    original = spool._fault_hold_after_cap_decision
    state = {}

    def _hold():
        # 停窗内改帽：本笔应按入口钉死的 20 裁决
        client.put("/api/页帽", json={"page_cap": 25})
        state["cap_after"] = client.get("/api/页帽").json()["页帽"]

    spool._fault_hold_after_cap_decision = _hold
    try:
        r = spool.submit("page-over-jia", "head-a", 35)
    finally:
        spool._fault_hold_after_cap_decision = original
    assert state["cap_after"] == 25
    assert r["页帽"] == 20 and r["job"]["pages"] == 20 and r["job"]["cap_used"] == 20
    later = spool.submit("page-over-yi", "head-b", 35)
    assert later["页帽"] == 25 and later["job"]["pages"] == 25


# ---------- 合缝 ----------


def test_seam_clean_after_both_mouths(client):
    submit_jia(client, title="page-over-jia")
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    submit_jia(client, title="page-over-yi", head="head-b")
    seam = client.get("/api/合缝").json()
    assert seam["一致"] is True, seam["问题"]
    assert seam["页帽"] == 20 and seam["超页口"] == "整笔拒绝"


def test_seam_flags_oversize_listed_row(client):
    # 伪造一笔列上超页（绕过裁决直接写库）→ 合缝必须报撕裂
    with db.db() as con:
        con.execute(
            "INSERT INTO jobs(title, head_id, pages, status, queue_pos) VALUES (?,?,?,?,?)",
            ("伪造超页", "head-a", 25, "排队", 1),
        )
    seam = client.get("/api/合缝").json()
    assert seam["一致"] is False
    assert any("超过页帽" in x for x in seam["问题"])


def test_seam_flags_reject_row_with_job_id(client):
    with db.db() as con:
        con.execute(
            "INSERT INTO submissions(title, head_id, declared_pages, page_cap, page_over_mode, verdict, job_id)"
            " VALUES (?,?,?,?,?,?,?)",
            ("伪造", "head-a", 35, 20, "整笔拒绝", "整笔拒绝", 7),
        )
    seam = client.get("/api/合缝").json()
    assert seam["一致"] is False
    assert any("整笔拒绝却挂了作业" in x for x in seam["问题"])


# ---------- 事记 ----------


def test_events_record_mouth_and_verdict(client):
    submit_jia(client)
    put(client, "/api/页帽/超页口", {"page_over_mode": "整笔拒绝"})
    submit_jia(client, title="page-over-yi", head="head-b")
    events = client.get("/api/事记").json()
    kinds = [e["kind"] for e in events]
    assert "截断入列" in kinds and "超页拒绝" in kinds and "超页口" in kinds
    trim_evt = next(e for e in events if e["kind"] == "截断入列")
    assert "口档=截到帽内" in trim_evt["detail"]
    reject_evt = next(e for e in events if e["kind"] == "超页拒绝")
    assert "整笔拒绝" in reject_evt["detail"]
