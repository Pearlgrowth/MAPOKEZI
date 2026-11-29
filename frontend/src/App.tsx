import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Header from "./components/Header";
import { useT } from "./i18n";
import { canOpen, homeFor } from "./roles";
import AuditLog from "./pages/AuditLog";
import Camps from "./pages/Camps";
import CheckIn from "./pages/CheckIn";
import ComponentsPreview from "./pages/ComponentsPreview";
import Counter from "./pages/Counter";
import Dashboard from "./pages/Dashboard";
import DisplayBoard from "./pages/DisplayBoard";
import Inbox from "./pages/Inbox";
import Login from "./pages/Login";
import RequestDetail from "./pages/RequestDetail";
import Results from "./pages/Results";
import Transfers from "./pages/Transfers";

/** Not logged in -> login (remembering where they were going). Wrong role -> their own home. */
function Guard({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  if (!user) return <Navigate to="/" replace state={{ from: pathname }} />;
  if (!canOpen(user.role, pathname)) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

function NoScreens() {
  const { t } = useT();
  return <p className="max-w-prose text-ink-muted">{t("no_screens")}</p>;
}

export default function App() {
  const { user } = useAuth();
  const { pathname } = useLocation();

  // Waiting-room TV: public on the hospital network, full screen, no staff header.
  if (pathname === "/display") return <DisplayBoard />;

  if (!user) {
    if (import.meta.env.DEV && pathname === "/dev/components") return <main className="p-6"><ComponentsPreview /></main>;
    return (
      <Routes>
        <Route path="/" element={<Login />} />
        <Route path="*" element={<Navigate to="/" replace state={{ from: pathname }} />} />
      </Routes>
    );
  }

  return (
    <div className="min-h-screen xl:flex">
      <Header />
      <main className="min-w-0 flex-1 px-4 py-6 sm:px-8 xl:px-10 xl:py-8">
        <Routes>
          <Route path="/" element={<Navigate to={homeFor(user.role)} replace />} />
          <Route path="/inbox" element={<Guard><Inbox /></Guard>} />
          <Route path="/requests/:id" element={<Guard><RequestDetail /></Guard>} />
          <Route path="/checkin" element={<Guard><CheckIn /></Guard>} />
          <Route path="/counter" element={<Guard><Counter /></Guard>} />
          <Route path="/dashboard" element={<Guard><Dashboard /></Guard>} />
          <Route path="/audit" element={<Guard><AuditLog /></Guard>} />
          <Route path="/results" element={<Guard><Results /></Guard>} />
          <Route path="/camps" element={<Guard><Camps /></Guard>} />
          <Route path="/transfers" element={<Guard><Transfers /></Guard>} />
          <Route path="/no-screens" element={<NoScreens />} />
          {import.meta.env.DEV && <Route path="/dev/components" element={<ComponentsPreview />} />}
          <Route path="*" element={<Navigate to={homeFor(user.role)} replace />} />
        </Routes>
      </main>
    </div>
  );
}
