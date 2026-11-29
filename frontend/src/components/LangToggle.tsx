import { useT, type Lang } from "../i18n";

/** `onDark` styles it for the brand rail; the default suits paper (login page). */
export default function LangToggle({ onDark = false }: { onDark?: boolean }) {
  const { lang, setLang, t } = useT();
  const idle = onDark ? "text-on-brand-muted hover:bg-brand hover:text-white" : "text-ink-muted hover:bg-brand-tint hover:text-brand";
  const active = onDark ? "bg-white text-brand-dark" : "bg-brand text-white";
  return (
    <div role="group" aria-label={t("language")}
      className={`inline-flex gap-1 rounded-md p-1 ${onDark ? "bg-brand-dark" : "border border-line bg-surface"}`}>
      {(["en", "sw"] as Lang[]).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={lang === l}
          onClick={() => setLang(l)}
          className={`min-h-8 rounded-[6px] px-2.5 text-small font-semibold uppercase ${lang === l ? active : idle}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}
