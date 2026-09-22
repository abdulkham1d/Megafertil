# KB ingest report — Uzbek translation

Generated 2026-09-22 from `Mega_Fertil_624_savol_javob_UZ.pdf` by `manage.py ingest_kb_uz`.

## Summary

- Entries parsed: **624**, sections: **9** (TOC lists 9)
- Russian entries in the database: **624**
- Loaded as **drafts** (`uz_status = draft`): nothing is spoken or shown in Uzbek until an admin approves the entry (CLAUDE.md rule 11). Client-approved Uzbek text is never overwritten.
- Text kept verbatim: the translation writes oʻ/gʻ with ‘ (U+2018) and the tutuq belgisi with ’ (U+2019); the website copy uses ʻ (U+02BB). Normalising is a one-line change once the client states a preference.
- Database: 624 filled, 0 drafts replaced, 0 drafts kept, 0 approved kept, 0 numbers without a Russian entry

## Sections (Uzbek PDF vs Russian entries)

| # | Uzbek section | Entries | Russian section | Entries | Match |
|---|---|---|---|---|---|
| 1 | Xizmat, konsultatsiya va shifokorga yo‘naltirish | Q1–Q120 | Сервис, консультация и маршрутизация к врачу | Q1–Q120 | yes |
| 2 | Quatrefolic®, folat tsikli, gomotsistein va majmua tarkibi | Q121–Q239 | Quatrefolic®, фолатный цикл, гомоцистеин и состав комплекса | Q121–Q239 | yes |
| 3 | Erkaklar fertilligi va spermatogenez | Q240–Q279 | Мужская фертильность и сперматогенез | Q240–Q279 | yes |
| 4 | Ayollar fertilligi, ovulyatsiya va endometriy | Q280–Q316 | Женская фертильность, овуляция и эндометрий | Q280–Q316 | yes |
| 5 | Birlamchi bepushtlik (staj 1–10 yil) | Q317–Q403 | Первичное бесплодие (стаж 1–10 лет) | Q317–Q403 | yes |
| 6 | Ikkilamchi bepushtlik (staj 1–15 yil) | Q404–Q484 | Вторичное бесплодие (стаж 1–15 лет) | Q404–Q484 | yes |
| 7 | VRTga tayyorgarlik (EKO / IKSI / krio) | Q485–Q510 | Подготовка к ВРТ (ЭКО / ИКСИ / крио) | Q485–Q510 | yes |
| 8 | Qabul, dozalar, xavfsizlik va moslik | Q511–Q615 | Приём, дозировки, безопасность и совместимость | Q511–Q615 | yes |
| 9 | Xarid, sertifikatlash, logistika va umumiy savollar | Q616–Q624 | Покупка, сертификация, логистика и общие вопросы | Q616–Q624 | yes |

## Review-list entries in Uzbek (approve together with the Russian text)

- Q65: Mega Fertil bo‘lajak homilani tug‘ma nuqsonlardan himoya qiladimi? — _Ha, Quatrefolic®, B12 va rux tufayli preparat DNKning to‘g‘ri bo‘linishini va asab naychasining dastlabki kunlardanoq shakllanishini ta’minlaydi._ (ru: Защищает ли Мега Фертил будущий плод от врожденных пороков?)
- Q112: Sizning yordamingiz bilan qancha juftlik natijaga erishgan? — _Yuzlab juftlik allaqachon sog‘lom chaqaloqlarini bag‘riga bosmoqda. Sizning juftligingiz ham bizning baxtli ro‘yxatimizda albatta navbatdagisi bo‘ladi!_ (ru: Сколько пар уже получили результат благодаря вам?)
- Q193: Quatrefolic® takroriy bola tushishlarida yordam beradimi? — _Klinik tadqiqotlar odatiy homila ko‘tara olmaslik bilan yuzlashgan juftliklarning 5-MTHFga o‘tishi 86,7% muvaffaqiyatli homiladorlikni bergani ko‘rsatdi!_ (ru: Поможет ли Quatrefolic® при повторных выкидышах?)
- Q233: Quatrefolic® homila rivojlanish nuqsonlaridan himoya qiladimi? — _Ha, bu uning asosiy super kuchi! U homila asab naychasi nuqsonlaridan (bo‘ri og‘iz, quyon lab, umurtqa bilan bog‘liq muammolar) 100% sug‘urta qiladi._ (ru: Защищает ли Quatrefolic® от пороков развития плода?)
- Q348: Quatrefolic® bilan homilador bo‘lish imkoniyati qanchalik ortadi? — _Tadqiqotlar folat holati to‘g‘rilanganda bepushtlikka duch kelgan juftliklarda muvaffaqiyatli homiladorliklar 80% dan ortiqqa ko‘payishini ko‘rsatmoqda!_ (ru: Насколько вырастает шанс на зачатие с Quatrefolic®?)
- Q381: Mega Fertil komponentlarining birlamchi bepushtlikdagi samaradorligi qanday? — _Quatrefolic® va antioksidantlar bo‘yicha tadqiqotlar uzoq stajli juftliklarning 80% dan ortig‘ida homiladorlik yuz berishini ko‘rsatmoqda._ (ru: Какова эффективность компонентов Мега Фертил при первичном бесплодии?)
- Q399: Bepushtlik sababi aniqlanmagan bo‘lsa (idiopatik), Mega Fertil yordam beradimi? — _Ha! Bunday hollarning 80% ida gap «charchagan» hujayralarda va faol folat yetishmasligida bo‘ladi. Bizning majmuamiz aynan shu vazifani hal qiladi._ (ru: Помогает ли Мега Фертил, если причина бесплодия не установлена (идиопатическое)?)

## Parse problems

None: every entry is `N. question` + `— answer`, numbering is contiguous and each section's count matches the table of contents.
