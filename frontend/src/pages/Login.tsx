// PIN login. Works with the mouse, a touch screen or the number keys.
// The PIN is held only while typing, never stored or logged, and cleared after every attempt.
// Client-side lockout is a speed bump only: the backend must rate-limit /auth/login too.
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth";
import { BrandMark } from "../components/Header";
import LangToggle from "../components/LangToggle";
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
    "min-h-16 rounded-lg bg-surface text-section font-semibold text-ink shadow-[0_1px_0_var(--color-line-strong),0_0_0_1px_var(--color-line)] transition-[background-color,transform] hover:bg-brand-tint active:translate-y-px active:bg-brand-tint disabled:opacity-40";

  return (
    <div className="grid min-h-screen bg-paper lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      {/* Brand panel: the theme's colour and the product's one shape, nothing else. */}
      <section className="relative flex flex-col justify-between gap-10 overflow-hidden bg-brand px-8 py-10 text-white sm:px-12 lg:py-14">
        <div className="flex items-center gap-3">
          <BrandMark />
          <span className="text-small font-medium text-on-brand-muted">{t("hospital")}</span>
        </div>
        <div className="max-w-md">
          <h1 className="text-[3.5rem] leading-none font-bold tracking-tight sm:text-[4.5rem]">Mapokezi</h1>
          <p className="mt-4 text-section text-on-brand-muted">{t("login_tagline")}</p>
          <p className="mt-6 text-small text-on-brand-muted">{t("login_meaning")}</p>
        </div>
        {/* Oversized ticket outline bleeding off the panel edge: decoration that is still the product's shape. */}
        <div aria-hidden className="ticket-stub pointer-events-none absolute -right-24 -bottom-20 hidden h-80 w-72 rotate-[-8deg] rounded-xl border-2 border-white/15 [--notch:18px] [--perf:62%] lg:block" />
      </section>

      <section className="relative flex flex-col items-center justify-center gap-8 px-6 py-12">
        <div className="absolute right-6 top-6"><LangToggle /></div>
        <div className="w-full max-w-xs space-y-7">
          <div>
            <h2 className="text-title font-bold">{t("login_title")}</h2>
            <p className="mt-1 text-ink-muted">{t("login_prompt")}</p>
          </div>

          <div
            key={`dots-${fails}-${error}`} /* remount so the shake replays on every wrong PIN */
            className={`flex gap-3 ${error === "wrong" ? "motion-safe:animate-shake" : ""}`}
            role="status"
            aria-label={t("pin_digits", { n: pin.length, total: PIN_LENGTH })}
          >
            {Array.from({ length: PIN_LENGTH }, (_, i) => (
              <span
                key={i}
                data-filled={i < pin.length}
                className={`flex h-14 flex-1 items-center justify-center rounded-lg border-2 transition-colors ${
                  error === "wrong" ? "border-red bg-red-tint" : i < pin.length ? "border-brand bg-brand-tint" : i === pin.length ? "border-brand bg-surface" : "border-line-strong bg-surface"}`}
              >
                {i < pin.length && <span className="size-3.5 rounded-full bg-brand" />}
              </span>
            ))}
          </div>

          <div className="-mt-3 min-h-6 text-small font-medium" role="alert">
            {locked ? <span className="text-red">{t("login_locked", { s: secondsLeft })}</span>
              : busy ? <span className="text-ink-muted">{t("login_signing_in")}</span>
              : error === "wrong" ? <span className="text-red">{t("login_wrong")}</span>
              : error === "server" ? <span className="text-red">{t("login_error")}</span>
              : null}
          </div>

          <div className="grid grid-cols-3 gap-3 rounded-xl bg-sunken p-3">
            {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
              <button key={d} type="button" className={`${keyClass} font-ticket text-title`} disabled={busy || locked} onClick={() => press(d)}>{d}</button>
            ))}
            <button type="button" className={`${keyClass} text-body text-ink-muted`} disabled={busy || locked} onClick={clear}>{t("pin_clear")}</button>
            <button type="button" className={`${keyClass} font-ticket text-title`} disabled={busy || locked} onClick={() => press("0")}>0</button>
            <button type="button" className={`${keyClass} text-ink-muted`} disabled={busy || locked} onClick={back} aria-label={t("pin_backspace")}>⌫</button>
          </div>
        </div>
      </section>
    </div>
  );
}
