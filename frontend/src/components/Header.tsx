import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useT, type LabelKey } from "../i18n";
import { DISPLAY_LINK_ROLES, navFor } from "../roles";
import Icon, { type IconName } from "./Icon";
import LangToggle from "./LangToggle";
import Logo from "./Logo";
import { useToast } from "./Toast";

const NAV_ICONS: Record<string, IconName> = {
  "/inbox": "inbox",
  "/checkin": "ticket",
  "/counter": "bell",
  "/dashboard": "grid",
  "/audit": "clipboard",
  "/results": "flask",
  "/camps": "tent",
  "/transfers": "transfer",
};

export default function Header() {
  const { t } = useT();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  if (!user) return null;
  // Go to the login page first, so the next person isn't sent back to the previous user's screen.
  const signOut = () => { navigate("/", { replace: true }); toast.clear(); logout(); };
  // Active tab: teal text with a gold accent rule under it (the only accent in the chrome).
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `relative flex min-h-12 shrink-0 whitespace-nowrap items-center gap-2 rounded-t-md px-3 text-small font-medium transition-colors ${
      isActive
        ? "text-petrol after:absolute after:inset-x-2 after:-bottom-px after:h-[3px] after:rounded-full after:bg-accent"
        : "text-ink-muted hover:bg-petrol-tint/60 hover:text-ink"
    }`;

  return (
    <header className="sticky top-0 z-20 shadow-card">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 bg-petrol-dark px-3 py-2 text-white sm:gap-x-6 sm:px-6 sm:py-2.5">
        <div className="flex items-center gap-3">
          <Logo size={32} tone="light" />
          <span className="hidden border-l border-white/20 pl-3 text-small text-petrol-tint lg:block">{t("hospital")}</span>
        </div>
        <div className="ml-auto flex items-center gap-2.5 sm:gap-4">
          <LangToggle />
          <div className="flex items-center gap-2.5 sm:gap-3">
            <span aria-hidden className="hidden size-9 place-items-center rounded-full bg-white/10 text-small font-semibold text-board-code sm:grid">
              {user.name.trim().charAt(0).toUpperCase()}
            </span>
            <div className="hidden text-right leading-tight sm:block sm:text-left">
              <div className="text-small font-semibold text-white">{user.name}</div>
              <div className="text-small text-petrol-tint">{t(`role_${user.role}` as LabelKey)}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={signOut}
            className="inline-flex min-h-10 items-center gap-2 rounded-md border border-white/25 px-2.5 text-small font-medium text-white transition-colors hover:border-white/60 hover:bg-white/10 sm:px-3"
          >
            <Icon name="logout" size={16} />
            <span className="sr-only sm:not-sr-only">{t("logout")}</span>
          </button>
        </div>
      </div>
      <nav aria-label={t("nav_main")} className="flex flex-nowrap gap-1 overflow-x-auto border-b border-line bg-surface px-2 sm:flex-wrap sm:px-4">
        {navFor(user.role).map((n) => (
          <NavLink key={n.to} to={n.to} className={linkClass}>
            {NAV_ICONS[n.to] && <Icon name={NAV_ICONS[n.to]} size={17} />}
            {t(n.label)}
          </NavLink>
        ))}
        {DISPLAY_LINK_ROLES.includes(user.role) && (
          <a href="/display" target="_blank" rel="noopener noreferrer" className={`${linkClass({ isActive: false })} lg:ml-auto`}>
            <Icon name="monitor" size={17} />
            {t("nav_display")} ↗
          </a>
        )}
      </nav>
    </header>
  );
}
