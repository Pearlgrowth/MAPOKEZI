import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useT, type LabelKey } from "../i18n";
import { DISPLAY_LINK_ROLES, navFor } from "../roles";
import LangToggle from "./LangToggle";
import { useToast } from "./Toast";

export default function Header() {
  const { t } = useT();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  if (!user) return null;
  // Go to the login page first, so the next person isn't sent back to the previous user's screen.
  const signOut = () => { navigate("/", { replace: true }); toast.clear(); logout(); };
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-11 items-center border-b-2 px-1 ${isActive ? "border-petrol font-semibold text-petrol" : "border-transparent text-ink hover:text-petrol"}`;

  return (
    <header className="flex flex-wrap items-center gap-x-8 gap-y-2 border-b border-line bg-surface px-6">
      <div className="py-2 leading-tight">
        <div className="font-semibold">Mapokezi</div>
        <div className="text-small text-ink-muted">{t("hospital")}</div>
      </div>
      <nav aria-label={t("nav_main")} className="flex gap-6">
        {navFor(user.role).map((n) => (
          <NavLink key={n.to} to={n.to} className={linkClass}>{t(n.label)}</NavLink>
        ))}
        {DISPLAY_LINK_ROLES.includes(user.role) && (
          <a href="/display" target="_blank" rel="noopener noreferrer" className={linkClass({ isActive: false })}>
            {t("nav_display")} ↗
          </a>
        )}
      </nav>
      <div className="ml-auto flex items-center gap-4 py-2">
        <LangToggle />
        <div className="text-right leading-tight">
          <div className="font-medium">{user.name}</div>
          <div className="text-small text-ink-muted">{t(`role_${user.role}` as LabelKey)}</div>
        </div>
        <button type="button" onClick={signOut} className="min-h-11 rounded-md border border-line px-3 hover:bg-petrol-tint">
          {t("logout")}
        </button>
      </div>
    </header>
  );
}
