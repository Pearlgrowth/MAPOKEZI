import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import Icon from "./Icon";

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
      <div aria-live="polite" className="fixed bottom-4 left-4 z-50 flex flex-col gap-2">
        {items.map((x) => (
          <div
            key={x.id}
            role={x.tone === "error" ? "alert" : "status"}
            className={`flex items-center gap-3 rounded-md px-4 py-3 text-white shadow-lift ${x.tone === "error" ? "bg-urgent" : "bg-ink"}`}
          >
            <Icon name={x.tone === "error" ? "alert" : "check"} size={18} className={x.tone === "error" ? "" : "text-board-code"} />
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
