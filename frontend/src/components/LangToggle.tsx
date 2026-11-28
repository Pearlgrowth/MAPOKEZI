import { useT, type Lang } from "../i18n";

export default function LangToggle() {
  const { lang, setLang, t } = useT();
  return (
    <div role="group" aria-label={t("language")} className="inline-flex overflow-hidden rounded-md border border-line">
      {(["en", "sw"] as Lang[]).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={lang === l}
          onClick={() => setLang(l)}
          className={`min-h-9 px-3 text-small font-semibold uppercase ${lang === l ? "bg-petrol text-white" : "bg-surface text-ink-muted hover:bg-petrol-tint"}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}
