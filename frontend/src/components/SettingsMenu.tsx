import { getCurrency, getLanguage, setCurrency, setLanguage, t, type Currency, type Language } from "../settings";

// onChange tells App to draw the page again
export default function SettingsMenu({ onChange }: { onChange: () => void }) {
  return (
    <span className="settings">
      <select
        aria-label={t("language")}
        value={getLanguage()}
        onChange={(e) => {
          setLanguage(e.target.value as Language);
          onChange();
        }}
      >
        <option value="es">Español</option>
        <option value="en">English</option>
      </select>
      <select
        aria-label={t("currency")}
        value={getCurrency()}
        onChange={(e) => {
          setCurrency(e.target.value as Currency);
          onChange();
        }}
      >
        <option value="eur">EUR €</option>
        <option value="usd">USD $</option>
      </select>
    </span>
  );
}
