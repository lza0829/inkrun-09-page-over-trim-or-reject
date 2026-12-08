"""页帽夹具共用脚手架：起真实 API 子进程（独立临时库），走真实 HTTP 对拍。

每个夹具脚本都能独立 `python fixtures/page_cap/<name>.py` 跑：
- 用临时目录里的 INKRUN_DB，绝不碰 data/ 下真实库；
- 起 uvicorn 子进程并等健康口就绪；
- 结束时无论成败都收掉子进程。
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"

_fails: list[str] = []


def check(name: str, cond: bool, extra: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  <- {extra}" if extra and not cond else ""))
    if not cond:
        _fails.append(name)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Api:
    def __init__(self, env_extra: dict | None = None):
        self.tmp = tempfile.mkdtemp(prefix="inkrun-fixture-")
        self.db = Path(self.tmp) / "inkrun.db"
        self.port = _free_port()
        self.base = f"http://127.0.0.1:{self.port}/api"
        env = dict(os.environ)
        env["INKRUN_DB"] = str(self.db)
        env.update(env_extra or {})
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=str(BACKEND),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        atexit.register(self.stop)

    def wait_ready(self, timeout: float = 20.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("API 子进程提前退出")
            try:
                self.call("GET", "/健康")
                return
            except Exception:
                time.sleep(0.15)
        raise RuntimeError("API 子进程未在时限内就绪")

    def call(self, method: str, path: str, body=None, expect: int = 200):
        url = self.base + urllib.parse.quote(path)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            url, data=data, method=method, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                code, payload = r.status, json.loads(r.read().decode() or "null")
        except urllib.error.HTTPError as e:
            code, payload = e.code, json.loads(e.read().decode() or "null")
        if code != expect:
            raise AssertionError(f"{method} {path} 期望 {expect} 实得 {code} {payload}")
        return payload

    def kill_mid_submit(self, path: str, body, wait_started: float = 3.0) -> None:
        """发一笔提交后立刻杀掉 API：用来模拟提交飞行中进程暴死。

        必须用 SIGKILL：SIGTERM 会让 uvicorn 优雅收尾，把未提交事务照样提交，
        测不出半截列项。暴死才是要防的场景。
        """
        import threading

        def _fire():
            try:
                self.call("POST", path, body)
            except Exception:
                pass

        t = threading.Thread(target=_fire, daemon=True)
        t.start()
        time.sleep(wait_started)
        self.crash()
        t.join(timeout=5)

    def crash(self) -> None:
        """SIGKILL：不给进程优雅收尾的机会。"""
        proc = getattr(self, "proc", None)
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    def stop(self) -> None:
        proc = getattr(self, "proc", None)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

    def restart(self, env_extra: dict | None = None) -> None:
        """同一份库文件重启 API（不换临时目录）。"""
        self.stop()
        env = dict(os.environ)
        env["INKRUN_DB"] = str(self.db)
        env.update(env_extra or {})
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=str(BACKEND),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.wait_ready()

    def cleanup(self) -> None:
        self.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)


def job(api: Api, jid: int):
    return next(j for j in api.call("GET", "/作业") if j["id"] == jid)


def find_job(api: Api, title: str):
    return next((j for j in api.call("GET", "/作业") if j["title"] == title), None)


def finish(name: str) -> int:
    print("\n结果：", "全部通过" if not _fails else f"{len(_fails)} 项失败 -> {_fails}")
    sys.exit(1 if _fails else 0)
