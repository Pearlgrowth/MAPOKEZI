import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, setRole, setToken } from "../api/client";

export default function Login() {
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  async function submit(event: FormEvent) {
    event.preventDefault(); setError(""); setBusy(true);
    try {
      const result = await api.login(pin);
      setToken(result.token);
      setRole(result.role);
      navigate(result.role === "counter" ? "/counter" : result.role === "admin" ? "/dashboard" : "/inbox");
    } catch { setError("PIN not accepted. Please try again."); }
    finally { setBusy(false); }
  }
  return <main className="mx-auto mt-20 max-w-sm rounded-xl border bg-white p-8 shadow-sm">
    <h1 className="text-2xl font-semibold">Staff sign in</h1>
    <p className="mt-2 text-slate-600">Guru Nanak Ramgarhia Sikh Hospital</p>
    <form className="mt-6 space-y-4" onSubmit={submit}>
      <label className="block">Staff PIN<input autoFocus inputMode="numeric" type="password" maxLength={12} value={pin} onChange={(e) => setPin(e.target.value)} className="mt-1 w-full rounded border p-3 text-lg" /></label>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      <button disabled={busy || !pin} className="w-full rounded bg-slate-900 p-3 font-semibold text-white disabled:opacity-50">{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  </main>;
}
