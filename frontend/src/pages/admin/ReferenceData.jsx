import { Building, Database, Network, Timer } from "lucide-react";
import { useUrlFilters } from "../../hooks";
import DepartmentMap from "./DepartmentMap";
import Departments from "./Departments";
import Lookups from "./Lookups";
import WorkflowSettings from "./WorkflowSettings";

export const REF_TABS = [
  ["lists", "Lookup lists", Database, "Dropdown values of every form, for every project"],
  ["departments", "Departments", Building, "Departments, their other names and their people"],
  ["mapping", "Constraint departments", Network, "Which department each look-ahead constraint column goes to"],
  ["workflow", "Workflow & reminders", Timer, "Deadlines, reminders and escalations"],
];

/** Administration → Reference data: every lookup and configurable reference value in one place. */
export default function ReferenceData() {
  const f = useUrlFilters(["tab"]);
  const tab = REF_TABS.some(([k]) => k === f.values.tab) ? f.values.tab : "lists";
  const go = (k) => f.setMany({ tab: k === "lists" ? "" : k, group: "", list: "", q: "", show: "", find: "" });
  return (
    <>
      <div className="pagehead">
        <p className="lead m-0">All reference data in one place — the lookup lists, the departments and how constraints reach them, and the workflow deadlines. Changes apply to every project at once.</p>
      </div>
      <div className="tabs mb-3" role="tablist">
        {REF_TABS.map(([k, l, Icon, hint]) => <button key={k} role="tab" aria-selected={tab === k} title={hint} className={tab === k ? "on" : ""} onClick={() => go(k)}><Icon size={15} /> {l}</button>)}
      </div>
      {tab === "lists" && <Lookups onDepartments={() => go("departments")} />}
      {tab === "departments" && <Departments onMapping={() => go("mapping")} />}
      {tab === "mapping" && <DepartmentMap />}
      {tab === "workflow" && <WorkflowSettings />}
    </>
  );
}
