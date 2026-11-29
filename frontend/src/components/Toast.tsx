import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

// Short confirmation after a staff action ("Booked, SMS sent"). Announced to screen readers.
// Keep messages free of patient names: other people can see the screen.
type Tone = "info" | "error";
interface ToastItem { id: number; text: string; tone: Tone }

type Show = ((text: string, tone?: Tone) => void) & { clear: () => void };
const Ctx = createContext<Show | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const show = useMemo(() => {
    const fn = ((text: string, tone: Tone = "info") => {
      const id = Date.now() + Math.random();
      setItems((xs) => [...xs, { id, text, tone }]);
      setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), tone === "error" ? 8000 : 4000);
    }) as Show;
    fn.clear = () => setItems([]); // on logout: nothing from one user's session carries over
    return fn;
  }, []);
  return (
    <Ctx.Provider value={show}>
      {children}
      <div aria-live="polite" className="fixed bottom-5 right-5 z-50 flex max-w-sm flex-col gap-2">
        {items.map((x) => (
          <div
            key={x.id}
            role={x.tone === "error" ? "alert" : "status"}
            className={`rounded-lg border-l-4 px-4 py-3 font-medium text-white shadow-lift motion-safe:animate-ticket-in ${x.tone === "error" ? "border-white/60 bg-urgent" : "border-ticket bg-ink"}`}
          >
            {x.text}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast() {
  const show = useContext(Ctx);
  if (!show) throw new Error("useToast must be used inside <ToastProvider>");
  return show;
}
