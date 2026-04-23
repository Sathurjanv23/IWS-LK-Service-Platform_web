import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { translations } from "../utils/translations";

const LanguageContext = createContext(null);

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

  const setLanguage = (lang) => {
    if (!SUPPORTED_LANGUAGES.includes(lang)) {
      setLanguageState("en");
      return;
    }

    setLanguageState(lang);
  };

  const changeLanguage = (lang) => {
    setLanguage(lang);
  };

  const t = (key) => {
    return translations?.[language]?.[key] || translations?.en?.[key] || key;
  };

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      changeLanguage,
      t,
      supportedLanguages: SUPPORTED_LANGUAGES,
    }),
    [language]
  );

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const context = useContext(LanguageContext);

  if (!context) {
    throw new Error("useLanguage must be used inside LanguageProvider");
  }

  return context;
}