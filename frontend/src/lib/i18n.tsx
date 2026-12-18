"use client";
import { createContext, useContext, useEffect, useState } from "react";

// RTL-ready localisation. Arabic strings are a starter set and need clinical-language review.
const dict = {
  en: {
    dashboard: "Dashboard", patients: "Patients", newPac: "New PAC", active: "Active assessments", pendingInv: "Pending investigations",
    optimisation: "Optimization queue", scheduled: "Scheduled surgery", criticalCare: "Critical care planning", completed: "Completed assessments",
    reports: "Reports", guidelines: "Guidelines", admin: "Administration", search: "Search patients…", logout: "Sign out",
    prototype: "PROTOTYPE – decision support only – not clinically validated",
  },
  ar: {
    dashboard: "لوحة التحكم", patients: "المرضى", newPac: "تقييم جديد", active: "التقييمات النشطة", pendingInv: "الفحوصات المعلقة",
    optimisation: "قائمة التحسين", scheduled: "العمليات المجدولة", criticalCare: "تخطيط العناية المركزة", completed: "التقييمات المكتملة",
    reports: "التقارير", guidelines: "الإرشادات", admin: "الإدارة", search: "بحث عن مريض…", logout: "تسجيل الخروج",
    prototype: "نموذج أولي – دعم القرار فقط – غير معتمد سريرياً",
  },
};
export type Lang = keyof typeof dict;
type Key = keyof (typeof dict)["en"];

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }>({ lang: "en", setLang: () => {}, t: (k) => k });

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => {
    const saved = localStorage.getItem("smartpac_lang") as Lang | null;
    if (saved) setLang(saved);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    localStorage.setItem("smartpac_lang", lang);
  }, [lang]);
  return <Ctx.Provider value={{ lang, setLang, t: (k) => dict[lang][k] ?? dict.en[k] }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
