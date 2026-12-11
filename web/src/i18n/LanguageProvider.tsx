import { createContext, useContext, useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { translator, type Language, type Translate } from './messages';

const STORAGE_KEY = 'slowkaru-language';

interface LanguageContextValue {
  language: Language;
  setLanguage: (language: Language) => void;
  t: Translate;
  localized: (spanish: string | null | undefined, english: string | null | undefined) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

function readLanguage(): Language {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'en' ? 'en' : 'es';
  } catch {
    return 'es';
  }
}

export function LanguageProvider({ children }: PropsWithChildren) {
  const [language, setLanguage] = useState(readLanguage);
  const value = useMemo<LanguageContextValue>(() => ({
    language,
    setLanguage,
    t: translator(language),
    localized: (spanish, english) => (language === 'en' ? english || spanish : spanish || english) || '',
  }), [language]);

  useEffect(() => {
    document.documentElement.lang = language;
    document.querySelector('meta[name="description"]')?.setAttribute('content', value.t(
      'Explorador interactivo de aperturas, posiciones y episodios de la serie educativa Master Slowkaru del GM Hikaru Nakamura.',
    ));
    try {
      localStorage.setItem(STORAGE_KEY, language);
    } catch {
      // The selected language is still available in this session.
    }
  }, [language, value]);

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) throw new Error('LanguageProvider is missing');
  return context;
}
