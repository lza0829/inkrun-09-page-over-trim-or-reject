import { useEffect, useState } from "react";
import { api } from "../api";

const MOUTHS = ["截到帽内", "整笔拒绝"];

export default function Submit() {
  const [heads, setHeads] = useState([]);
  const [capRead, setCapRead] = useState(null);
  const [subs, setSubs] = useState([]);
  const [title, setTitle] = useState("page-over-jia");
  const [headId, setHeadId] = useState("head-a");
  const [pages, setPages] = useState(35);
  const [mouth, setMouth] = useState("截到帽内");
  const [receipt, setReceipt] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function refresh() {
    const [h, c, s] = await Promise.all([api.heads(), api.pageCap(), api.submissions()]);
    setHeads(h);
    setCapRead(c);
    setSubs(s);
    setMouth(c["超页口"]);
  }

  useEffect(() => {
    refresh().catch((e) => setErr(e.message));
  }, []);

  async function submit(e) {
    e.preventDefault();
    setErr("");
    setMsg("");
    setReceipt(null);
    try {
      const r = await api.enqueue({ title, head_id: headId, pages: Number(pages), page_over_mode: mouth });
      setReceipt(r);
      setMsg(
        r["入列"]
          ? `已入列 · 裁决=${r["裁决"]} · 列上页数=${r["入列页数"]}（申报 ${r["申报页数"]}，页帽 ${r["页帽"]}）`
          : `整笔拒绝 · 申报 ${r["申报页数"]} 页超页帽 ${r["页帽"]}，列上不出现`,
      );
      await refresh();
    } catch (ex) {
      setErr(ex.message);
    }
  }

  return (
    <>
      <h2>提交册 · 超页选择</h2>
      <p className="lead">
        提交册旁的超页选择随单钉档：截到帽内让超页稿截到帽内仍入列、列上页数不超过页帽；整笔拒绝让超页稿列上不出现、开打手取不到。
        两档互斥，一次提交只走一档，截断入列与整笔拒绝不会串。
      </p>

      <div className="panel">
        <form className="row" onSubmit={submit}>
          <label>
            标题
            <input value={title} onChange={(e) => setTitle(e.target.value)} required />
          </label>
          <label>
            机头
            <select value={headId} onChange={(e) => setHeadId(e.target.value)}>
              {heads.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            申报页数
            <input type="number" min={1} value={pages} onChange={(e) => setPages(e.target.value)} />
          </label>
          <label>
            超页选择（区别于页帽旁读与开打手）
            <select data-testid="超页选择" value={mouth} onChange={(e) => setMouth(e.target.value)}>
              {MOUTHS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" data-testid="提交">
            提交
          </button>
        </form>
        {capRead && (
          <p className="muted">
            当前页帽 {capRead["页帽"]} · 旁读口档 {capRead["超页口"]} · 本单以所选超页选择为准。
          </p>
        )}
      </div>

      {receipt && (
        <div className="panel" data-testid="提交回执">
          <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>提交回执</h3>
          <table>
            <tbody>
              <tr>
                <th>裁决</th>
                <td data-testid="回执裁决">{receipt["裁决"]}</td>
              </tr>
              <tr>
                <th>入列</th>
                <td>{receipt["入列"] ? "是" : "否"}</td>
              </tr>
              <tr>
                <th>申报页数</th>
                <td>{receipt["申报页数"]}</td>
              </tr>
              <tr>
                <th>列上页数</th>
                <td data-testid="回执列上页数">{receipt["入列"] ? receipt["入列页数"] : "—（列上不出现）"}</td>
              </tr>
              <tr>
                <th>页帽</th>
                <td>{receipt["页帽"]}</td>
              </tr>
              <tr>
                <th>所用口档</th>
                <td>{receipt["口档"]}</td>
              </tr>
            </tbody>
          </table>
          <p className="muted">{receipt["说明"]}</p>
        </div>
      )}

      {msg && <p className="okmsg">{msg}</p>}
      {err && <p className="msg">{err}</p>}

      <div className="panel">
        <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>提交账</h3>
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>时间</th>
              <th>标题</th>
              <th>申报</th>
              <th>页帽</th>
              <th>所用口档</th>
              <th>裁决</th>
              <th>作业号</th>
            </tr>
          </thead>
          <tbody>
            {subs.map((s) => (
              <tr key={s.id}>
                <td>{s.id}</td>
                <td>{s.at}</td>
                <td>{s.title}</td>
                <td>{s.declared_pages}</td>
                <td>{s.page_cap}</td>
                <td>{s.page_over_mode}</td>
                <td>
                  <span className={`tag ${s.verdict === "整笔拒绝" ? "bad" : s.verdict === "截到帽内" ? "warn" : "ok"}`}>
                    {s.verdict}
                  </span>
                </td>
                <td>{s.job_id ?? "—（不在列上）"}</td>
              </tr>
            ))}
            {!subs.length && (
              <tr>
                <td colSpan={8}>暂无提交记录</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
