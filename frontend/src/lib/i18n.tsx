"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type SupportedLang = "en" | "te" | "hi" | "pa";

export const LANGUAGE_OPTIONS: { code: SupportedLang; label: string; nativeLabel: string }[] = [
  { code: "en", label: "English", nativeLabel: "English" },
  { code: "te", label: "Telugu", nativeLabel: "తెలుగు" },
  { code: "hi", label: "Hindi", nativeLabel: "हिन्दी" },
  { code: "pa", label: "Punjabi", nativeLabel: "ਪੰਜਾਬੀ" },
];

const MESSAGES: Record<SupportedLang, Record<string, string>> = {
  en: {
    "app.tagline": "Local Store & Pickup",
    "nav.home": "Home",
    "nav.explore": "Explore",
    "nav.shoppingList": "Shopping List",
    "nav.orders": "Orders",
    "nav.profile": "Profile",
    "nav.overview": "Overview",
    "nav.inventory": "Inventory",
    "nav.sales": "Sales",
    "nav.restocking": "Restocking",
    "nav.settings": "Settings",
    "nav.admin": "Admin & Quality",
    "nav.advancedAnalytics": "Advanced Analytics",
    "auth.signIn": "Sign In",
    "auth.signOut": "Sign Out",
    "auth.sessionExpired": "Your session has expired. Please sign in again to continue.",
    "auth.permissionDenied": "You do not have permission to view this section.",
    "ui.simpleMode": "Simple Mode",
    "ui.retry": "Try Again",
    "ui.loading": "Loading...",
    "ui.confirm": "Confirm",
    "ui.cancel": "Cancel",
    "customer.searchPlaceholder": "Search groceries, rice, milk, or daily essentials...",
    "customer.searchBtn": "Search",
    "customer.nearbyStores": "Nearby Stores",
    "customer.radiusLabel": "Search radius",
    "customer.compareStores": "Compare Nearby Stores",
    "customer.addToList": "Add to Shopping List",
    "customer.notifyMe": "Notify Me When Back in Stock",
    "retailer.pendingPickups": "Pending Pickup Orders",
    "retailer.lowStock": "Low-Stock Products",
    "retailer.todaySales": "Recent Sales",
    "retailer.restockActions": "Restock Actions",
  },
  te: {
    "app.tagline": "స్థానిక దుకాణాలు & పికప్",
    "nav.home": "హోమ్",
    "nav.explore": "అన్వేషించండి",
    "nav.shoppingList": "షాపింగ్ జాబితా",
    "nav.orders": "ఆర్డర్లు",
    "nav.profile": "ప్రొఫైల్",
    "nav.overview": "సారాంశం",
    "nav.inventory": "స్టాక్",
    "nav.sales": "అమ్మకాలు",
    "nav.restocking": "రీస్టాక్",
    "nav.settings": "సెట్టింగ్‌లు",
    "nav.admin": "అడ్మిన్",
    "nav.advancedAnalytics": "అధునాతన విశ్లేషణ",
    "auth.signIn": "సైన్ ఇన్",
    "auth.signOut": "సైన్ అవుట్",
    "auth.sessionExpired": "మీ సెషన్ గడువు ముగిసింది. కొనసాగించడానికి మళ్ళీ సైన్ ఇన్ చేయండి.",
    "auth.permissionDenied": "ఈ విభాగాన్ని చూడటానికి మీకు అనుమతి లేదు.",
    "ui.simpleMode": "సరళ మోడ్",
    "ui.retry": "మళ్ళీ ప్రయత్నించండి",
    "ui.loading": "లోడ్ అవుతోంది...",
    "ui.confirm": "నిర్ధారించండి",
    "ui.cancel": "రద్దు చేయండి",
    "customer.searchPlaceholder": "బియ్యం, పాలు లేదా నిత్యావసరాలను వెతకండి...",
    "customer.searchBtn": "వెతకండి",
    "customer.nearbyStores": "సమీప దుకాణాలు",
    "customer.radiusLabel": "శోధన పరిధి",
    "customer.compareStores": "దుకాణాలను పోల్చండి",
    "customer.addToList": "జాబితాకు జోడించండి",
    "customer.notifyMe": "స్టాక్ వచ్చినప్పుడు తెలియజేయండి",
    "retailer.pendingPickups": "పెండింగ్ పికప్ ఆర్డర్లు",
    "retailer.lowStock": "తక్కువ స్టాక్ ఉత్పత్తులు",
    "retailer.todaySales": "ఇటీవలి అమ్మకాలు",
    "retailer.restockActions": "రీస్టాక్ చర్యలు",
  },
  hi: {
    "app.tagline": "स्थानीय दुकानें और पिकअप",
    "nav.home": "होम",
    "nav.explore": "खोजें",
    "nav.shoppingList": "खरीदारी सूची",
    "nav.orders": "ऑर्डर",
    "nav.profile": "प्रोफ़ाइल",
    "nav.overview": "सारांश",
    "nav.inventory": "स्टॉक",
    "nav.sales": "बिक्री",
    "nav.restocking": "रीस्टॉक",
    "nav.settings": "सेटिंग्स",
    "nav.admin": "एडमिन",
    "nav.advancedAnalytics": "उन्नत विश्लेषण",
    "auth.signIn": "साइन इन",
    "auth.signOut": "साइन आउट",
    "auth.sessionExpired": "आपका सत्र समाप्त हो गया है। जारी रखने के लिए कृपया फिर से साइन इन करें।",
    "auth.permissionDenied": "आपको यह अनुभाग देखने की अनुमति नहीं है।",
    "ui.simpleMode": "सरल मोड",
    "ui.retry": "पुनः प्रयास करें",
    "ui.loading": "लोड हो रहा है...",
    "ui.confirm": "पुष्टि करें",
    "ui.cancel": "रद्द करें",
    "customer.searchPlaceholder": "चावल, दूध या रोज़मर्रा का सामान खोजें...",
    "customer.searchBtn": "खोजें",
    "customer.nearbyStores": "पास की दुकानें",
    "customer.radiusLabel": "खोज दायरा",
    "customer.compareStores": "दुकानों की तुलना करें",
    "customer.addToList": "सूची में जोड़ें",
    "customer.notifyMe": "स्टॉक आने पर सूचित करें",
    "retailer.pendingPickups": "लंबित पिकअप ऑर्डर",
    "retailer.lowStock": "कम स्टॉक वाले उत्पाद",
    "retailer.todaySales": "हाल की बिक्री",
    "retailer.restockActions": "रीस्टॉक कार्य",
  },
  pa: {
    "app.tagline": "ਸਥਾਨਕ ਦੁਕਾਨਾਂ ਅਤੇ ਪਿਕਅੱਪ",
    "nav.home": "ਹੋਮ",
    "nav.explore": "ਖੋਜੋ",
    "nav.shoppingList": "ਖਰੀਦਦਾਰੀ ਸੂਚੀ",
    "nav.orders": "ਆਰਡਰ",
    "nav.profile": "ਪ੍ਰੋਫਾਈਲ",
    "nav.overview": "ਸੰਖੇਪ",
    "nav.inventory": "ਸਟਾਕ",
    "nav.sales": "ਵਿਕਰੀ",
    "nav.restocking": "ਰੀਸਟਾਕ",
    "nav.settings": "ਸੈਟਿੰਗਾਂ",
    "nav.admin": "ਐਡਮਿਨ",
    "nav.advancedAnalytics": "ਉੱਨਤ ਵਿਸ਼ਲੇਸ਼ਣ",
    "auth.signIn": "ਸਾਈਨ ਇਨ",
    "auth.signOut": "ਸਾਈਨ ਆਊਟ",
    "auth.sessionExpired": "ਤੁਹਾਡਾ ਸੈਸ਼ਨ ਸਮਾਪਤ ਹੋ ਗਿਆ ਹੈ। ਜਾਰੀ ਰੱਖਣ ਲਈ ਦੁਬਾਰਾ ਸਾਈਨ ਇਨ ਕਰੋ।",
    "auth.permissionDenied": "ਤੁਹਾਨੂੰ ਇਹ ਭਾਗ ਦੇਖਣ ਦੀ ਇਜਾਜ਼ਤ ਨਹੀਂ ਹੈ।",
    "ui.simpleMode": "ਸਧਾਰਨ ਮੋਡ",
    "ui.retry": "ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ",
    "ui.loading": "ਲੋਡ ਹੋ ਰਿਹਾ ਹੈ...",
    "ui.confirm": "ਪੁਸ਼ਟੀ ਕਰੋ",
    "ui.cancel": "ਰੱਦ ਕਰੋ",
    "customer.searchPlaceholder": "ਚੌਲ, ਦੁੱਧ ਜਾਂ ਰੋਜ਼ਾਨਾ ਦੀਆਂ ਚੀਜ਼ਾਂ ਖੋਜੋ...",
    "customer.searchBtn": "ਖੋਜੋ",
    "customer.nearbyStores": "ਨੇੜਲੀਆਂ ਦੁਕਾਨਾਂ",
    "customer.radiusLabel": "ਖੋਜ ਦਾਇਰਾ",
    "customer.compareStores": "ਦੁਕਾਨਾਂ ਦੀ ਤੁਲਨਾ ਕਰੋ",
    "customer.addToList": "ਸੂਚੀ ਵਿੱਚ ਸ਼ਾਮਲ ਕਰੋ",
    "customer.notifyMe": "ਸਟਾਕ ਆਉਣ 'ਤੇ ਸੂਚਿਤ ਕਰੋ",
    "retailer.pendingPickups": "ਬਕਾਇਆ ਪਿਕਅੱਪ ਆਰਡਰ",
    "retailer.lowStock": "ਘੱਟ ਸਟਾਕ ਵਾਲੇ ਉਤਪਾਦ",
    "retailer.todaySales": "ਹਾਲੀਆ ਵਿਕਰੀ",
    "retailer.restockActions": "ਰੀਸਟਾਕ ਕਾਰਵਾਈਆਂ",
  },
};

interface I18nContextValue {
  lang: SupportedLang;
  setLang: (lang: SupportedLang) => void;
  t: (key: string, fallback?: string) => string;
}

const I18nContext = createContext<I18nContextValue>({
  lang: "en",
  setLang: () => {},
  t: (key, fallback) => MESSAGES.en[key] || fallback || key,
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<SupportedLang>("en");

  useEffect(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("stockali_lang") as SupportedLang | null;
      if (saved && saved in MESSAGES) {
        setLangState(saved);
      }
    }
  }, []);

  function setLang(next: SupportedLang) {
    setLangState(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("stockali_lang", next);
    }
  }

  function t(key: string, fallback?: string): string {
    return MESSAGES[lang]?.[key] || MESSAGES.en[key] || fallback || key;
  }

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}
