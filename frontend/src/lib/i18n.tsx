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
    "map.title": "Nearby Stores",
    "map.subtitle": "Find local stores within 2–25 km of your location",
    "map.chooseCity": "Choose City:",
    "map.useMyLocation": "Use My Location",
    "shopping.title": "Shopping Lists & Pickups",
    "shopping.ordersTitle": "My Pickup Orders",
    "shopping.listsTab": "Shopping Lists",
    "shopping.ordersTab": "Pickup Orders",
    "account.title": "Customer Profile & Alerts",
    "dashboard.title": "Store Overview",
    "dashboard.subtitle": "Pending pickup orders, low-stock alerts, today's sales, and restocking actions",
    "dashboard.reviewPickups": "Review Pickup Orders",
    "dashboard.updateStock": "Update Stock & Record Sale",
    "dashboard.restockProducts": "Restock Products",
    "dashboard.importantAlerts": "Important Stock Alerts",
    "operations.title": "Store Operations",
    "inventory.title": "Inventory Management",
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
    "map.title": "సమీప దుకాణాలు",
    "map.subtitle": "మీ స్థానానికి 2–25 కి.మీ పరిధిలో ఉన్న దుకాణాలను కనుగొనండి",
    "map.chooseCity": "నగరాన్ని ఎంచుకోండి:",
    "map.useMyLocation": "నా స్థానాన్ని ఉపయోగించండి",
    "shopping.title": "షాపింగ్ జాబితాలు & పికప్‌లు",
    "shopping.ordersTitle": "నా పికప్ ఆర్డర్లు",
    "shopping.listsTab": "షాపింగ్ జాబితాలు",
    "shopping.ordersTab": "పికప్ ఆర్డర్లు",
    "account.title": "కస్టమర్ ప్రొఫైల్ & హెచ్చరికలు",
    "dashboard.title": "దుకాణం సారాంశం",
    "dashboard.subtitle": "పెండింగ్ పికప్ ఆర్డర్లు, తక్కువ స్టాక్ హెచ్చరికలు, అమ్మకాలు మరియు రీస్టాక్ చర్యలు",
    "dashboard.reviewPickups": "పికప్ ఆర్డర్లను సమీక్షించండి",
    "dashboard.updateStock": "స్టాక్ & అమ్మకాన్ని అప్‌డేట్ చేయండి",
    "dashboard.restockProducts": "ఉత్పత్తులను రీస్టాక్ చేయండి",
    "dashboard.importantAlerts": "ముఖ్యమైన స్టాక్ హెచ్చరికలు",
    "operations.title": "దుకాణం కార్యకలాపాలు",
    "inventory.title": "స్టాక్ నిర్వహణ",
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
    "map.title": "पास की दुकानें",
    "map.subtitle": "अपने स्थान के 2–25 किमी के भीतर स्थानीय दुकानें खोजें",
    "map.chooseCity": "शहर चुनें:",
    "map.useMyLocation": "मेरा स्थान उपयोग करें",
    "shopping.title": "खरीदारी सूची और पिकअप",
    "shopping.ordersTitle": "मेरे पिकअप ऑर्डर",
    "shopping.listsTab": "खरीदारी सूची",
    "shopping.ordersTab": "पिकअप ऑर्डर",
    "account.title": "ग्राहक प्रोफ़ाइल और अलर्ट",
    "dashboard.title": "स्टोर सारांश",
    "dashboard.subtitle": "लंबित पिकअप ऑर्डर, कम स्टॉक अलर्ट, बिक्री और रीस्टॉक कार्य",
    "dashboard.reviewPickups": "पिकअप ऑर्डर देखें",
    "dashboard.updateStock": "स्टॉक और बिक्री अपडेट करें",
    "dashboard.restockProducts": "उत्पाद रीस्टॉक करें",
    "dashboard.importantAlerts": "महत्वपूर्ण स्टॉक अलर्ट",
    "operations.title": "स्टोर संचालन",
    "inventory.title": "स्टॉक प्रबंधन",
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
    "map.title": "ਨੇੜਲੀਆਂ ਦੁਕਾਨਾਂ",
    "map.subtitle": "ਆਪਣੇ ਸਥਾਨ ਤੋਂ 2–25 ਕਿਲੋਮੀਟਰ ਦੇ ਅੰਦਰ ਸਥਾਨਕ ਦੁਕਾਨਾਂ ਲੱਭੋ",
    "map.chooseCity": "ਸ਼ਹਿਰ ਚੁਣੋ:",
    "map.useMyLocation": "ਮੇਰਾ ਸਥਾਨ ਵਰਤੋ",
    "shopping.title": "ਖਰੀਦਦਾਰੀ ਸੂਚੀਆਂ ਅਤੇ ਪਿਕਅੱਪ",
    "shopping.ordersTitle": "ਮੇਰੇ ਪਿਕਅੱਪ ਆਰਡਰ",
    "shopping.listsTab": "ਖਰੀਦਦਾਰੀ ਸੂਚੀਆਂ",
    "shopping.ordersTab": "ਪਿਕਅੱਪ ਆਰਡਰ",
    "account.title": "ਗਾਹਕ ਪ੍ਰੋਫਾਈਲ ਅਤੇ ਅਲਰਟ",
    "dashboard.title": "ਸਟੋਰ ਸੰਖੇਪ",
    "dashboard.subtitle": "ਬਕਾਇਆ ਪਿਕਅੱਪ ਆਰਡਰ, ਘੱਟ ਸਟਾਕ ਅਲਰਟ, ਵਿਕਰੀ ਅਤੇ ਰీਸਟਾਕ ਕਾਰਵਾਈਆਂ",
    "dashboard.reviewPickups": "ਪਿਕਅੱਪ ਆਰਡਰ ਦੇਖੋ",
    "dashboard.updateStock": "ਸਟਾਕ ਅਤੇ ਵਿਕਰੀ ਅੱਪਡੇਟ ਕਰੋ",
    "dashboard.restockProducts": "ਉਤਪਾਦ ਰੀਸਟਾਕ ਕਰੋ",
    "dashboard.importantAlerts": "ਮਹੱਤਵਪੂਰਨ ਸਟਾਕ ਅਲਰਟ",
    "operations.title": "ਸਟੋਰ ਸੰਚਾਲਨ",
    "inventory.title": "ਸਟਾਕ ਪ੍ਰਬੰਧਨ",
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
