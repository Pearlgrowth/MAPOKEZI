// PIN login. Works with the mouse, a touch screen or the number keys.
// The PIN is held only while typing, never stored or logged, and cleared after every attempt.
// Client-side lockout is a speed bump only: the backend must rate-limit /auth/login too.
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import LangToggle from "../components/LangToggle";
import Logo from "../components/Logo";
import { useT } from "../i18n";
import { canOpen, homeFor } from "../roles";

const PIN_LENGTH = 4;
const MAX_TRIES = 5;
const LOCK_SECONDS = 30;

type ErrorKind = "wrong" | "server" | null;

export default function Login() {
  const { t } = useT();
  const { login } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;

  const [pin, setPinState] = useState("");
  const [busy, setBusyState] = useState(false);
  // Refs mirror the state so fast typing never reads a stale value between renders.
  const pinRef = useRef("");
  const busyRef = useRef(false);
  const setPin = (v: string) => { pinRef.current = v; setPinState(v); };
  const setBusy = (v: boolean) => { busyRef.current = v; setBusyState(v); };
  const [error, setError] = useState<ErrorKind>(null);
  const [fails, setFails] = useState(0);
  const [lockedUntil, setLockedUntil] = useState(0);
  const [now, setNow] = useState(Date.now());

  const locked = lockedUntil > now;
  const secondsLeft = Math.ceil((lockedUntil - now) / 1000);

  useEffect(() => {
    if (!locked) return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [locked]);

  const submit = useCallback(async (value: string) => {
    setBusy(true);
    setError(null);
    try {
      const staff = await login(value);
      navigate(from && canOpen(staff.role, from) ? from : homeFor(staff.role), { replace: true });
    } catch (e) {
      const wrong = e instanceof ApiError && (e.status === 401 || e.status === 403);
      setError(wrong ? "wrong" : "server");
      if (wrong) {
        const n = fails + 1;
        setFails(n);
        if (n >= MAX_TRIES) { setLockedUntil(Date.now() + LOCK_SECONDS * 1000); setNow(Date.now()); setFails(0); }
      }
      setPin("");
    } finally {
      setBusy(false);
    }
  }, [login, navigate, from, fails]);

  const press = useCallback((d: string) => {
    if (busyRef.current || locked || pinRef.current.length >= PIN_LENGTH) return;
    setError(null);
    const next = pinRef.current + d;
    setPin(next);
    // Submit outside the state updater: StrictMode runs updaters twice, which would log in twice.
    if (next.length === PIN_LENGTH) void submit(next);
  }, [locked, submit]);

  const back = useCallback(() => { if (!busyRef.current) setPin(pinRef.current.slice(0, -1)); }, []);
  const clear = useCallback(() => { if (!busyRef.current) setPin(""); }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (/^\d$/.test(e.key)) press(e.key);
      else if (e.key === "Backspace") back();
      else if (e.key === "Escape") clear();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [press, back, clear]);

  const keyClass =
    "min-h-16 rounded-md border border-line bg-surface text-section font-semibold text-ink shadow-key transition-colors hover:border-petrol hover:bg-petrol-tint active:bg-petrol-tint disabled:opacity-40 disabled:shadow-none";

  return (
    <div className="grid min-h-screen bg-paper lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="relative hidden flex-col justify-between gap-10 overflow-hidden bg-petrol-dark p-10 text-white lg:flex xl:p-14">
        <svg aria-hidden className="pointer-events-none absolute -right-40 -top-40 size-[34rem] text-white/[0.06]" viewBox="0 0 200 200" fill="none" stroke="currentColor">
          {[30, 50, 70, 90].map((r) => <circle key={r} cx="100" cy="100" r={r} strokeWidth="14" />)}
        </svg>
        <Logo size={48} tone="light" />
        <div className="relative max-w-md space-y-8">
          <div className="space-y-3">
            <h1 className="text-[2.75rem] leading-[1.1] font-semibold">Seva Desk</h1>
            <p className="text-section font-medium text-board-code">{t("login_tagline")}</p>
          </div>
          <ul className="space-y-4">
            {([
              ["inbox", "login_feat_inbox"],
              ["ticket", "login_feat_queue"],
              ["shield", "login_feat_staff"],
              ["wifiOff", "login_feat_offline"],
            ] as const).map(([icon, key]) => (
              <li key={key} className="flex items-start gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-md bg-white/10 text-board-code">
                  <Icon name={icon} size={18} />
                </span>
                <span className="pt-1.5 text-small leading-snug text-petrol-tint">{t(key)}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-small text-petrol-tint">{t("hospital")}</p>
      </aside>

      <div className="relative flex flex-col items-center justify-center gap-7 p-6">
        <div className="absolute right-6 top-6"><LangToggle /></div>

        <div className="flex flex-col items-center gap-3 text-center lg:hidden">
          <Logo size={56} wordmark={false} />
          <div>
            <h1 className="text-title font-semibold tracking-tight text-ink">Seva Desk</h1>
            <p className="mt-1 text-small text-ink-muted">{t("hospital")}</p>
          </div>
        </div>

        <div className="w-full max-w-sm space-y-6 rounded-md border border-line bg-surface p-7 shadow-lift">
          <div className="flex justify-center">
            <span className="grid size-12 place-items-center rounded-full bg-petrol-tint text-petrol"><Icon name="shield" size={22} /></span>
          </div>
          <div className="text-center">
            <h2 className="text-section font-semibold">{t("login_title")}</h2>
            <p className="text-ink-muted">{t("login_prompt")}</p>
          </div>

          <div
            key={`dots-${fails}-${error}`} /* remount so the shake replays on every wrong PIN */
            className={`flex justify-center gap-4 ${error === "wrong" ? "motion-safe:animate-shake" : ""}`}
            role="status"
            aria-label={t("pin_digits", { n: pin.length, total: PIN_LENGTH })}
          >
            {Array.from({ length: PIN_LENGTH }, (_, i) => (
              <span
                key={i}
                data-filled={i < pin.length}
                className={`size-4 rounded-full border-2 border-petrol ${i < pin.length ? "bg-petrol" : ""}`}
              />
            ))}
          </div>

          <div className="min-h-6 text-center text-small font-medium" role="alert">
            {locked ? <span className="text-red">{t("login_locked", { s: secondsLeft })}</span>
              : busy ? <span className="text-ink-muted">{t("login_signing_in")}</span>
              : error === "wrong" ? <span className="text-red">{t("login_wrong")}</span>
              : error === "server" ? <span className="text-red">{t("login_error")}</span>
              : null}
          </div>

          <div className="grid grid-cols-3 gap-3">
            {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
              <button key={d} type="button" className={keyClass} disabled={busy || locked} onClick={() => press(d)}>{d}</button>
            ))}
            <button type="button" className={`${keyClass} text-body`} disabled={busy || locked} onClick={clear}>{t("pin_clear")}</button>
            <button type="button" className={keyClass} disabled={busy || locked} onClick={() => press("0")}>0</button>
            <button type="button" className={keyClass} disabled={busy || locked} onClick={back} aria-label={t("pin_backspace")}>⌫</button>
          </div>
        </div>

        <p className="text-small text-ink-muted lg:hidden">{t("login_tagline")}</p>
      </div>
    </div>
  );
}
