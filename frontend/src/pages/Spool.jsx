import { useEffect, useState } from "react";
import { api } from "../api";

export default function Spool() {
  const [heads, setHeads] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [title, setTitle] = useState("班组日报");
  const [headId, setHeadId] = useState("head-a");
  const [pages, setPages] = useState(3);
  const [mouth, setMouth] = useState("截到帽内");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function refresh() {
    const [h, j, c] = await Promise.all([api.heads(), api.jobs(), api.pageCap()]);
    setHeads(h);
    setJobs(j);
    setMouth(c["超页口"]);
  }

  useEffect(() => {
    refresh().catch((e) => setErr(e.message));
  }, []);

  async function submit(e) {
    e.preventDefault();
    setErr("");
    setMsg("");
    try {
      await api.enqueue({ title, head_id: headId, pages: Number(pages), page_over_mode: mouth });
      setMsg("已入假脱机队列");
      await refresh();
    } catch (ex) {
      setErr(ex.message);
    }
  }

  return (
    <>
      <h2>假脱机列</h2>
      <p className="lead">作业先排队，不直接占机头。开打后才会落独占闩。</p>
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
            页数
            <input type="number" min={1} value={pages} onChange={(e) => setPages(e.target.value)} />
          </label>
          <label>
            超页选择
            <select value={mouth} onChange={(e) => setMouth(e.target.value)}>
              <option value="截到帽内">截到帽内</option>
              <option value="整笔拒绝">整笔拒绝</option>
            </select>
          </label>
          <button type="submit">入队</button>
        </form>
        <table>
          <thead>
            <tr>
              <th>编号</th>
              <th>标题</th>
              <th>机头</th>
              <th>页</th>
              <th>申报页</th>
              <th>位次</th>
              <th>状态</th>
              <th>备注</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td>{j.id}</td>
                <td>{j.title}</td>
                <td>{j.head_id}</td>
                <td>{j.pages}</td>
                <td>{j.declared_pages ?? j.pages}</td>
                <td>{j.queue_pos}</td>
                <td>{j.status}</td>
                <td>{j.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {msg && <p className="okmsg">{msg}</p>}
        {err && <p className="msg">{err}</p>}
      </div>
    </>
  );
}
