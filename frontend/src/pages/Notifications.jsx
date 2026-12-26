import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { useToast } from "../auth";
import { Card, FilterBar, Pagination, Pill } from "../components/ui";
import { useScope, useUrlFilters } from "../hooks";
import { ScopeNote } from "../components/ui";
import { ago, clean } from "../utils";

export default function Notifications() {
  const f = useUrlFilters(["level", "unread", "page", "page_size"]);
  const qc = useQueryClient();
  const sc = useScope();
  const { data } = useQuery({ queryKey: ["notifications", f.values, sc.code], enabled: sc.ready, queryFn: () => api.get("/notifications/", { params: clean({ ...f.values, project: sc.param }) }).then((r) => r.data) });
  const toast = useToast();
  const read = async (ids) => {
    try { await api.post("/notifications/", ids ? { ids } : { project: sc.param }); qc.invalidateQueries({ queryKey: ["notifications"] }); if (!ids) toast("All your notifications are marked as read.", "ok", { title: "Marked as read" }); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  return (
    <>
      <div className="pagehead"><h2>{data ? `${data.unread} unread notification${data.unread === 1 ? "" : "s"}` : "Notifications"}</h2><ScopeNote sc={sc} /></div>
      <p className="lead">Workflow events sent to you: submissions, approvals, returns, decisions and imports.</p>
      <Card flush>
        <FilterBar f={f} search="Search is not available here" filters={[{ key: "level", label: "Any level", options: [["info", "Info"], ["success", "Success"], ["warning", "Warning"], ["danger", "Danger"]] }, { key: "unread", label: "Read and unread", options: [["1", "Unread only"]] }]}
          extra={<button className="btn" onClick={() => read()}>Mark all read</button>} />
        {(data?.results || []).map((n) => (
          <div key={n.id} className={`pop-item ${n.is_read ? "" : "unread"}`}>
            <Bell color={`var(--${n.level === "danger" ? "bad" : n.level === "warning" ? "warn" : n.level === "success" ? "ok" : "brand"})`} />
            <span className="grow"><b>{n.title}</b> <Pill tone={n.level === "danger" ? "bad" : n.level === "warning" ? "warn" : n.level === "success" ? "ok" : "brand"}>{n.level}</Pill><br /><span className="small muted">{n.body}</span><br /><span className="small muted">{n.project ? n.project + " · " : ""}{ago(n.at)}</span></span>
            <span className="row">{n.link && <Link className="btn sm" to={n.link} onClick={() => read([n.id])}>Open</Link>}{!n.is_read && <button className="btn sm ghost" onClick={() => read([n.id])}>Mark read</button>}</span>
          </div>
        ))}
        <Pagination data={data} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(s) => f.set("page_size", s)} />
      </Card>
    </>
  );
}
