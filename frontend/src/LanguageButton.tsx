// The preference belongs to this interface. Toggling it never remounts the workspace.
import { useEffect, useState, type ReactNode } from "react";
import { type Language, LanguageContext, useLanguage } from "./language";
import "./language.css";

const storageKey = "documents.language";
function initialLanguage(): Language {
  try {
    return localStorage.getItem(storageKey) === "ja" ? "ja" : "en";
  } catch {
    return "en";
  }
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState<Language>(initialLanguage);
  useEffect(() => {
    document.documentElement.lang = language;
    try {
      localStorage.setItem(storageKey, language);
    } catch {
      /* The switch still works if the browser blocks storage. */
    }
  }, [language]);
  function toggle() {
    setLanguage((current) => (current === "en" ? "ja" : "en"));
  }
  return (
    <LanguageContext.Provider value={{ language, toggle }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function LanguageButton() {
  const { language, toggle } = useLanguage();
  const japanese = language === "en";
  return (
    <button
      className="language-choice"
      lang={japanese ? "ja" : "en"}
      type="button"
      onClick={toggle}
    >
      {japanese ? "日本語" : "English"}
    </button>
  );
}
