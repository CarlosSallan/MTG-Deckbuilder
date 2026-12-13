import { t } from "../settings";
import type { TextKey } from "../texts";

const EXAMPLES: [string, TextKey][] = [
  ['o:"vigilance"', "syntaxText"],
  ["t:creature", "syntaxType"],
  ["kw:flying", "syntaxKeyword"],
  ["colors:ug", "syntaxColors"],
  ["id<=wubg", "syntaxIdentity"],
  ["cmc<=3", "syntaxCmc"],
  ["pow>=4 tou<3", "syntaxPower"],
  ["usd<5", "syntaxPrice"],
  ["is:commander", "syntaxCommander"],
  ["art:dragon", "syntaxArt"],
  ["t:elf or t:goblin", "syntaxOr"],
  ["t:dragon -art:dragon", "syntaxNot"],
  ['!"Sol Ring"', "syntaxExact"],
];

export default function SyntaxGuide({ onPick }: { onPick: (query: string) => void }) {
  return (
    <div className="syntax">
      <p>{t("syntaxIntro")}</p>
      <ul>
        {EXAMPLES.map(([query, meaning]) => (
          <li key={query}>
            <button type="button" onClick={() => onPick(query)}>
              <code>{query}</code>
              <span>{t(meaning)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
