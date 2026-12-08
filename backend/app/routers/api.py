from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services import spool

router = APIRouter()


class EnqueueBody(BaseModel):
    title: str = Field(..., min_length=1)
    head_id: str
    pages: int = 1
    # 提交册旁超页口：随单钉档。不传则听页帽旁读上的当前口档。
    page_over_mode: str | None = None


class PolicyBody(BaseModel):
    exclusive_mode: str | None = "独占开打"
    jam_fate: str | None = "卡纸挂起"
    cancel_releases: bool | None = True
    requeue_front: bool | None = False
    page_cap: int | None = None
    page_over_mode: str | None = None


class MouthBody(BaseModel):
    page_over_mode: str


class PageCapBody(BaseModel):
    page_cap: int


class JamBody(BaseModel):
    jammed: bool
    note: str = ""


@router.get("/机头")
def api_heads():
    return spool.list_heads()


@router.get("/作业")
def api_jobs():
    return spool.list_jobs()


@router.get("/独占")
def api_locks():
    return spool.list_locks()


@router.get("/纸道")
def api_paper():
    return spool.get_paper()


@router.get("/策略")
def api_policy():
    return spool.get_policy()


@router.put("/策略")
def api_save_policy(body: PolicyBody):
    # 只把真正上送的字段交给裁决层，缺省字段沿用库内现值（各页保存互不冲销）。
    try:
        return spool.save_policy(body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/页帽")
def api_page_cap():
    return spool.page_cap_side_read()


@router.put("/页帽/超页口")
def api_set_mouth(body: MouthBody):
    try:
        return spool.set_page_over_mode(body.page_over_mode)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.put("/页帽")
def api_set_page_cap(body: PageCapBody):
    try:
        return spool.set_page_cap(body.page_cap)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/提交册")
def api_submissions():
    return spool.list_submissions()


@router.post("/作业")
def api_enqueue(body: EnqueueBody):
    try:
        return spool.submit(body.title, body.head_id, body.pages, body.page_over_mode)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/作业/{job_id}/开打")
def api_start(job_id: int):
    try:
        return spool.start_print(job_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/作业/{job_id}/收口")
def api_finish(job_id: int):
    try:
        return spool.finish_print(job_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/作业/{job_id}/取消")
def api_cancel(job_id: int):
    try:
        return spool.cancel_job(job_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/作业/{job_id}/重排队")
def api_requeue(job_id: int):
    try:
        return spool.requeue_job(job_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/纸道/卡纸")
def api_jam(body: JamBody):
    return spool.set_jam(body.jammed, body.note)


@router.get("/合缝")
def api_verify():
    return spool.verify_seam()


@router.get("/事记")
def api_events():
    return spool.list_events()
