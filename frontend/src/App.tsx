import { Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import Login from "./pages/Login";
import Inbox from "./pages/Inbox";
import RequestDetail from "./pages/RequestDetail";
import CheckIn from "./pages/CheckIn";
import Counter from "./pages/Counter";
import DisplayBoard from "./pages/DisplayBoard";
import Dashboard from "./pages/Dashboard";
import AuditLog from "./pages/AuditLog";
import { getRole, getToken } from "./api/client";

const links = [
  ["/inbox", "Inbox"],
  ["/checkin", "Check-in"],
  ["/counter", "Counter"],
  ["/dashboard", "Dashboard"],
  ["/audit", "Audit log"],
  ["/display", "Display board"],
] as const;

export default function App() {
  const { pathname } = useLocation();
  // The waiting-room TV gets a full-screen page with no staff navigation.
  if (pathname === "/display") return <DisplayBoard />;
  if (!getToken() && pathname !== "/") return <Navigate to="/" replace />;
  const role = getRole();
  const visibleLinks = links.filter(([to]) => role === "admin" ||
    (role === "reception" && ["/inbox", "/checkin"].includes(to)) ||
    (role === "counter" && to === "/counter") ||
    (role === "nurse" && ["/inbox", "/checkin"].includes(to)));

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
        {/* Role-filtered navigation; the server still enforces each permission. */}
      <nav className="flex gap-4 border-b bg-white px-6 py-3">
        <span className="font-bold">Mapokezi</span>
        {visibleLinks.map(([to, label]) => (
          <NavLink key={to} to={to} className={({ isActive }) => (isActive ? "font-semibold underline" : "")}>
            {label}
          </NavLink>
        ))}
      </nav>
      <main className="p-6">
        <Routes>
          <Route path="/" element={<Login />} />
          <Route path="/inbox" element={<Inbox />} />
          <Route path="/requests/:id" element={<RequestDetail />} />
          <Route path="/checkin" element={<CheckIn />} />
          <Route path="/counter" element={<Counter />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/audit" element={<AuditLog />} />
        </Routes>
      </main>
    </div>
  );
}
