# 印程（inkrun）

假脱机作业队列 · 机头独占开打 · 卡纸/取消/重排队命运控制台 · 页帽与超页两档口。

页帽旁读报页帽数（默认 20）与当前超页口；提交册旁的超页选择随单钉档：

- **截到帽内**：超页稿截到页帽仍入列，列上页数不超过页帽、开打手取得到。
- **整笔拒绝**：超页稿列上不出现、开打手取不到，只在提交册留一笔拒绝裁决。

两档互斥，一次提交只走一档；恰好等于页帽的对照稿两档都原样入列。

- 前端 http://127.0.0.1:9000
- API http://127.0.0.1:14000

```bash
docker compose up -d --build
```

## 夹具

`fixtures/` 下均可独立运行（起真实 API 子进程、临时库，不碰 `data/`）：

```bash
python fixtures/page_cap/trim_to_hat.py
python fixtures/page_cap/refuse_oversize.py
python fixtures/page_cap/exact_hat_passthrough.py
python fixtures/page_cap/peer_pages_untouched.py
python fixtures/crash_mid_pagecap_submit.py     # 提交飞行中 SIGKILL，重启后不得半截列项
python fixtures/shrink_cap_inflight.py           # 提交飞行中改页帽，不得与口档对打
python -m pytest fixtures/                       # TestClient 用例 + 前端对拍先红
```

