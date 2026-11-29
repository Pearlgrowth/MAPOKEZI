import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useT, type LabelKey } from "../i18n";
import { DISPLAY_LINK_ROLES, navFor } from "../roles";
import LangToggle from "./LangToggle";
import Logo from "./Logo";
import { useToast } from "./Toast";

export default function Header() {
  const { t } = useT();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  if (!user) return null;
  // Go to the login page first, so the next person isn't sent back to the previous user's screen.
  const signOut = () => { navigate("/", { replace: true }); toast.clear(); logout(); };
  // Active tab marked by a gold accent rule under it (the only accent in the chrome).
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `relative flex min-h-14 items-center px-1 text-small font-medium transition-colors ${
      isActive
        ? "text-petrol after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:rounded-full after:bg-accent"
        : "text-ink-muted hover:text-ink"
    }`;

  return (
    <header className="sticky top-0 z-20 flex flex-wrap items-center gap-x-8 gap-y-1 border-b border-line bg-surface/95 px-6 backdrop-blur">
      <div className="flex items-center gap-3 py-2.5">
        <Logo />
        <span className="hidden border-l border-line pl-3 text-small text-ink-muted lg:block">{t("hospital")}</span>
      </div>
      <nav aria-label={t("nav_main")} className="flex flex-wrap gap-6">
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
          <div className="text-small font-semibold text-ink">{user.name}</div>
          <div className="text-small text-ink-muted">{t(`role_${user.role}` as LabelKey)}</div>
        </div>
        <button
          type="button"
          onClick={signOut}
          className="min-h-10 rounded-md border border-line px-3 text-small font-medium text-ink-muted transition-colors hover:border-petrol hover:text-petrol"
        >
          {t("logout")}
        </button>
      </div>
    </header>
  );
}
