// Only translate interface text. Documents, model output and user input keep their original language.
import { createContext, useContext } from "react";
import messages from "./messages.ja.json";

export type Language = "en" | "ja";
type Preference = { language: Language; toggle: () => void };
export const LanguageContext = createContext<Preference>({
  language: "en",
  toggle: () => undefined,
});
export function useLanguage() {
  return useContext(LanguageContext);
}
const english = (value: string) => value;
const japanese = (value: string) =>
  Object.hasOwn(messages, value)
    ? messages[value as keyof typeof messages]
    : value;

export function useText() {
  return useLanguage().language === "ja" ? japanese : english;
}
