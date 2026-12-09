import { useCallback, useEffect, useMemo, useState } from "react";
import { translations } from "../utils/translations";
import { LanguageContext } from "./useLanguage";

const SUPPORTED_LANGUAGES = ["en", "ta", "si"];

function getInitialLanguage() {
  const saved = localStorage.getItem("lang");

  if (saved && SUPPORTED_LANGUAGES.includes(saved)) {
    return saved;
  }

  return "en";
}

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(getInitialLanguage);

  useEffect(() => {
    localStorage.setItem("lang", language);
  }, [language]);

  const setLanguage = useCallback((lang) => {
    if (!SUPPORTED_LANGUAGES.includes(lang)) {
      setLanguageState("en");
      return;
    }

    setLanguageState(lang);
  }, []);

  const changeLanguage = useCallback(
    (lang) => {
      setLanguage(lang);
    },
    [setLanguage]
  );

  const t = useCallback(
    (key) => {
      return translations?.[language]?.[key] || translations?.en?.[key] || key;
    },
    [language]
  );

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      changeLanguage,
      t,
      supportedLanguages: SUPPORTED_LANGUAGES,
    }),
    [language, setLanguage, changeLanguage, t]
  );

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
}