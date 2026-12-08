import { useEffect, useState } from "react";
import { api } from "../api";

const MOUTHS = ["截到帽内", "整笔拒绝"];

export default function PageCap() {
  const [read, setRead] = useState(null);
  const [capInput, setCapInput] = useState(20);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function refresh() {
    const r = await api.pageCap();
    setRead(r);
    setCapInput(r["页帽"]);
  }

  useEffect(() => {
    refresh().catch((e) => setErr(e.message));
  }, []);

  async function 拨口(next) {
    setErr("");
    setMsg("");
    if (!read || next === read["超页口"]) return;
    try {
      await api.setMouth(next);
      setMsg(`超页口已拨到${next}`);
      await refresh();
    } catch (ex) {
      setErr(ex.message);
    }
  }

  async function 改帽() {
    setErr("");
    setMsg("");
    try {
      await api.setPageCap(Number(capInput));
      setMsg(`页帽已改为 ${capInput}`);
      await refresh();
    } catch (ex) {
      setErr(ex.message);
    }
  }

  const preview35 = read?.["对照稿_35页"];

  return (
    <>
      <h2>页帽旁读 · 20</h2>
      <p className="lead">
        旁读只报页帽数与当前超页口，并预演两档对 35 页超页稿的裁决。旁读不代替提交册上的超页选择，也不代替开打手。
      </p>

      <div className="panel">
        {read && (
          <table>
            <tbody>
              <tr>
                <th>页帽</th>
                <td data-testid="页帽">{read["页帽"]}</td>
              </tr>
              <tr>
                <th>当前超页口</th>
                <td data-testid="超页口">{read["超页口"]}</td>
              </tr>
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>35 页对照稿预演（两档）</h3>
        {preview35 && (
          <table>
            <thead>
              <tr>
                <th>档</th>
                <th>裁决</th>
                <th>入列</th>
                <th>列上页数</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              {MOUTHS.map((m) => (
                <tr key={m}>
                  <td>{m}</td>
                  <td>{preview35[m]["裁决"]}</td>
                  <td>{preview35[m]["入列"] ? "是" : "否"}</td>
                  <td>{preview35[m]["入列"] ? preview35[m]["入列页数"] : "—（列上不出现）"}</td>
                  <td>{preview35[m]["说明"]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>超页口（旁读上的拨档，不改页帽）</h3>
        <div className="row">
          <label>
            超页口
            <select data-testid="超页口选择" value={read?.["超页口"] ?? "截到帽内"} onChange={(e) => 拨口(e.target.value)}>
              {MOUTHS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="muted">拨口只改口径，不动页帽数字；页帽数字另有独立入口。</p>
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>页帽数字</h3>
        <div className="row">
          <label>
            页帽
            <input type="number" min={1} value={capInput} onChange={(e) => setCapInput(e.target.value)} />
          </label>
          <button type="button" className="ghost" onClick={改帽} data-testid="改页帽">
            改页帽
          </button>
        </div>
        <p className="muted">提交飞行中改页帽按提交入口一次钉死，不会改写飞行中那笔的裁决。</p>
      </div>

      {msg && <p className="okmsg">{msg}</p>}
      {err && <p className="msg">{err}</p>}
    </>
  );
}
