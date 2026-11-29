// App shell navigation: a brand-coloured rail on wide screens, a top bar on narrow ones.
// The rail is where the colour theme shows; content stays on quiet paper.
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useT, type LabelKey } from "../i18n";
import { DISPLAY_LINK_ROLES, navFor } from "../roles";
import { THEMES, useTheme } from "../theme";
import LangToggle from "./LangToggle";
import { useToast } from "./Toast";

/** Small ticket-stub mark: the product's one shape, reused as its logo. */
export function BrandMark({ className = "" }: { className?: string }) {
  return (
    <span aria-hidden className={`ticket-mark inline-block h-7 w-10 shrink-0 rounded-[4px] bg-ticket ${className}`} />
  );
}

function ThemeToggle() {
  const { t } = useT();
  const { theme, setTheme } = useTheme();
  return (
    <div role="group" aria-label={t("theme")} className="inline-flex gap-1 rounded-md bg-brand-dark p-1">
      {THEMES.map((th) => (
        <button key={th} type="button" aria-pressed={theme === th} onClick={() => setTheme(th)}
          className={`flex min-h-8 items-center gap-1.5 rounded-[6px] px-2 text-small font-medium ${theme === th ? "bg-white text-brand-dark" : "text-on-brand-muted hover:bg-brand-dark hover:text-white"}`}>
          <span aria-hidden className={`size-3 rounded-full ring-2 ring-white/70 ${th === "slate" ? "bg-[#1f3a5f]" : "bg-[#4b3a8c]"}`} />
          {t(`theme_${th}` as LabelKey)}
        </button>
      ))}
    </div>
  );
}

export default function Header() {
  const { t } = useT();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  if (!user) return null;
  // Go to the login page first, so the next person isn't sent back to the previous user's screen.
  const signOut = () => { navigate("/", { replace: true }); toast.clear(); logout(); };
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-11 items-center rounded-md px-3 font-medium transition-colors ${isActive ? "bg-white text-brand-dark" : "text-on-brand-muted hover:bg-brand-dark hover:text-white"}`;

  return (
    <header className="flex flex-wrap items-center gap-x-6 gap-y-3 bg-brand px-4 py-3 text-white xl:flex-col xl:flex-nowrap xl:items-stretch xl:sticky xl:top-0 xl:h-screen xl:w-64 xl:shrink-0 xl:gap-6 xl:px-4 xl:py-6">
      <div className="flex items-center gap-3 px-2">
        <BrandMark />
        <div className="leading-tight">
          <div className="text-section font-bold tracking-tight">Mapokezi</div>
          <div className="text-small text-on-brand-muted">{t("hospital")}</div>
        </div>
      </div>

      <nav aria-label={t("nav_main")} className="flex flex-wrap gap-1 xl:flex-col">
        {navFor(user.role).map((n) => (
          <NavLink key={n.to} to={n.to} className={linkClass}>{t(n.label)}</NavLink>
        ))}
        {DISPLAY_LINK_ROLES.includes(user.role) && (
          <a href="/display" target="_blank" rel="noopener noreferrer" className={`${linkClass({ isActive: false })} xl:mt-2`}>
            {t("nav_display")} ↗
          </a>
        )}
      </nav>

      <div className="ml-auto flex flex-wrap items-center gap-3 xl:mt-auto xl:ml-0 xl:flex-col xl:items-stretch xl:border-t xl:border-white/15 xl:pt-4">
        <div className="flex flex-wrap items-center gap-2">
          <LangToggle onDark />
          <ThemeToggle />
        </div>
        <div className="flex items-center justify-between gap-3 rounded-md bg-brand-dark px-3 py-2">
          <div className="min-w-0 leading-tight">
            <div className="truncate font-semibold">{user.name}</div>
            <div className="text-small text-on-brand-muted">{t(`role_${user.role}` as LabelKey)}</div>
          </div>
          <button type="button" onClick={signOut}
            className="min-h-9 shrink-0 rounded-md border border-on-brand-muted/60 px-3 text-small font-medium hover:bg-white hover:text-brand-dark">
            {t("logout")}
          </button>
        </div>
      </div>
    </header>
  );
}
