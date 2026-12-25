import React, { createContext, useContext, useState } from 'react';
import en from '../i18n/en.json';
import ta from '../i18n/ta.json';

type Lang = 'en' | 'ta';
type Dict = typeof en;

const dictionaries: Record<Lang, Dict> = { en, ta };

interface I18nValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Dict;
}

const I18nContext = createContext<I18nValue>({
  lang: 'en',
  setLang: () => undefined,
  t: en,
});

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<Lang>(() => {
    const saved = localStorage.getItem('lablytics_lang');
    return saved === 'ta' ? 'ta' : 'en';
  });

  const setLang = (next: Lang) => {
    setLangState(next);
    localStorage.setItem('lablytics_lang', next);
    document.documentElement.lang = next;
  };

  return (
    <I18nContext.Provider value={{ lang, setLang, t: dictionaries[lang] }}>
      {children}
    </I18nContext.Provider>
  );
};

export function useI18n(): I18nValue {
  return useContext(I18nContext);
}
