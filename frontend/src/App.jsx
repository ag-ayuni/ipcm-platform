import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import Login from "./pages/Login";

const Overview = lazy(() => import("./pages/Overview"));
const Projects = lazy(() => import("./pages/Projects"));
const Inbox = lazy(() => import("./pages/Inbox"));
const Notifications = lazy(() => import("./pages/Notifications"));
const Help = lazy(() => import("./pages/Help"));
const Profile = lazy(() => import("./pages/Profile"));
const Imports = lazy(() => import("./pages/project/Imports"));
const LookAhead = lazy(() => import("./pages/project/PlanHub").then((m) => ({ default: m.LookAhead })));
const Schedule = lazy(() => import("./pages/project/PlanHub").then((m) => ({ default: m.Schedule })));
const ToManagement = lazy(() => import("./pages/project/Constraints"));   // older addresses of Constraints Management
const ConstraintsManagement = lazy(() => import("./pages/project/ConstraintsManagement"));
const Tasks = lazy(() => import("./pages/project/Tasks"));
const ClearancePerformance = lazy(() => import("./pages/project/ClearancePerformance"));
const Journeys = lazy(() => import("./pages/project/Journeys"));
const Users = lazy(() => import("./pages/admin/Users"));
const ReferenceData = lazy(() => import("./pages/admin/ReferenceData"));
const Settings = lazy(() => import("./pages/admin/Settings"));
const DataRules = lazy(() => import("./pages/admin/DataRules"));
const AuditTrail = lazy(() => import("./pages/AuditTrail"));

function Private({ children }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <Loading />;
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname }} replace />;
  // a password set by an administrator is temporary: nothing else opens until the person chooses their own
  if (user.must_change_password && loc.pathname !== "/profile") return <Navigate to="/profile?first=1" replace />;
  return children;
}
const Admin = ({ children }) => (useAuth().user?.is_admin ? children : <Navigate to="/" replace />);
/** Older addresses (links in notifications, bookmarks) open the same view on the merged pages, filters kept. */
function Moved({ to }) {
  const { code, hz, caseId } = useParams();
  const { search, hash } = useLocation();
  const path = to.replace(":hz", hz || "4w").replace(":caseId", caseId || "");
  return <Navigate to={`/p/${code}/${path}${search}${hash}`} replace />;
}

export default function App() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Private><Layout /></Private>}>
          <Route index element={<Overview />} />
          <Route path="projects" element={<Projects />} />
          <Route path="inbox" element={<Inbox />} />
          <Route path="audit" element={<AuditTrail />} />
          <Route path="notifications" element={<Notifications />} />
          <Route path="help" element={<Help />} />
          <Route path="profile" element={<Profile />} />
          <Route path="admin/users" element={<Admin><Users /></Admin>} />
          <Route path="admin/reference-data" element={<Admin><ReferenceData /></Admin>} />
          <Route path="admin/lookups" element={<Navigate to="/admin/reference-data" replace />} />
          <Route path="admin/departments" element={<Navigate to="/admin/reference-data?tab=departments" replace />} />
          <Route path="admin/settings" element={<Admin><Settings /></Admin>} />
          <Route path="admin/data-rules" element={<Admin><DataRules /></Admin>} />
          <Route path="p/:code">
            <Route index element={<Navigate to="lookahead" replace />} />
            <Route path="planning" element={<Moved to="lookahead" />} />
            <Route path="lookahead" element={<LookAhead />} />
            <Route path="lookahead/acceptance/:caseId" element={<LookAhead fixed="acceptance" />} />
            <Route path="lookahead/:hz" element={<LookAhead />} />
            <Route path="schedule" element={<Schedule />} />
            <Route path="schedule/:view" element={<Schedule />} />
            <Route path="constraints" element={<ToManagement />} />
            <Route path="constraints-management" element={<ConstraintsManagement />} />
            <Route path="task-register" element={<Tasks />} />
            <Route path="action-plan" element={<Moved to="task-register" />} />
            <Route path="tasks" element={<Moved to="task-register" />} />
            <Route path="no-issue" element={<Moved to="lookahead/no-issue" />} />
            <Route path="actions" element={<ToManagement />} />
            <Route path="performance" element={<ClearancePerformance />} />
            <Route path="journeys" element={<Journeys />} />
            <Route path="constraints/:id" element={<ToManagement />} />
            <Route path="cpm" element={<Moved to="schedule/critical-path" />} />
            <Route path="versions" element={<Moved to="schedule/versions" />} />
            <Route path="register" element={<Moved to="schedule/activities" />} />
            <Route path="summary/:hz" element={<Moved to="lookahead/:hz" />} />
            <Route path="cases" element={<Moved to="lookahead/acceptance" />} />
            <Route path="cases/:caseId" element={<Moved to="lookahead/acceptance/:caseId" />} />
            <Route path="imports" element={<Imports />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
