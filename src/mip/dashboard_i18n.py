"""Dashboard UI strings (English + Persian).

Only titles and short descriptions are localized. Numbers, dates, series IDs,
units, and analytical detail lines stay language-neutral / English so values
remain unambiguous for professional use.
"""

from __future__ import annotations

from typing import Any

# Section chrome, pills, table headers, empty states, footer.
UI: dict[str, dict[str, str]] = {
    "en": {
        "page_title": "Market Intelligence Platform - {asset}",
        "h1": "Market Intelligence Platform — {asset} Crude Oil",
        "subtitle": "Snapshot as of {as_of} · generated {generated} · sources: {sources}",
        "pill_bias": "Bias: {value}",
        "pill_confidence": "Confidence: {value}",
        "pill_balance": "Supply/demand: {value}",
        "kpi_bias": "Directional bias",
        "kpi_confidence": "Confidence",
        "nav_label": "Jump to section",
        "sec_overview": "Market Overview",
        "ov_regime": "Price regime",
        "ov_balance": "Supply/demand balance",
        "ov_macro": "Macro (China / recession)",
        "ov_macro_relevance": "Macro relevance",
        "sec_events": "Active curated events",
        "events_empty": "No active curated events. Add with: mip event add …",
        "th_event_date": "Date",
        "th_event_type": "Type",
        "th_polarity": "Polarity",
        "th_importance": "Importance",
        "th_title": "Title",
        "ov_top_bull": "Top bullish drivers",
        "ov_top_bear": "Top bearish drivers",
        "ov_risks": "Main risks to this view",
        "regime_up": "Trending higher",
        "regime_down": "Trending lower",
        "regime_flat": "Transitioning / range-bound",
        "regime_unknown": "Unknown (insufficient price history)",
        "risk_vol": "Volatility at the {pct}th percentile — regime may shift quickly",
        "risk_missing": "{n} input(s) missing",
        "risk_stale": "{n} series stale (excluded from direction)",
        "risk_none": "No major data risks.",
        "sec_evolution": "Bias Evolution",
        "evo_empty": "Not enough stored assessments yet — history accumulates with each run.",
        "h_transitions": "Transitions",
        "prev_state": "Previous: {bias} · confidence {confidence}",
        "curr_state": "Current: {bias} · confidence {confidence}",
        "no_prev_state": "First stored assessment — nothing to compare against yet.",
        "sec_evidence": "Market State — Evidence",
        "sec_narrative": "Narrative — Why",
        "sec_scenarios": "Scenarios — Plausible Paths",
        "scn_hint": "Three rule-generated paths from the same stored evidence — analytical scenarios, not forecasts (ADR-0015).",
        "scn_bullish": "Bullish scenario",
        "scn_bearish": "Bearish scenario",
        "scn_base": "Base scenario",
        "scn_aligned": "Aligned with current evidence",
        "scn_contrary": "Requires current evidence to turn",
        "scn_default": "Default / consolidation path",
        "scn_evidence": "Current evidence",
        "scn_catalysts": "Catalysts",
        "scn_invalidation": "Invalidation conditions",
        "scn_contradictions": "Contradictions in the evidence",
        "scn_no_contradictions": "No explicit contradictions among core signals.",
        "sec_charts": "Charts — last 2 years",
        "sec_overlay": "Overlay — compare series",
        "overlay_hint": "Pick a ready-made analytical combination, or switch to Custom to choose series freely. Values are normalized 0–100 within the window so different units can share one axis; hover a point to see the raw value and unit.",
        "overlay_select_all": "Select all",
        "overlay_clear": "Clear",
        "overlay_empty": "Select at least one series to display.",
        "overlay_y": "Normalized (0–100)",
        "overlay_presets_label": "Combinations",
        "overlay_custom": "Custom",
        "overlay_preset_fundamentals": "Price + inventories + structure",
        "overlay_preset_fundamentals_hint": "Do price and physical tightness agree?",
        "overlay_preset_structure": "Price + M1−M2 spread",
        "overlay_preset_structure_hint": "Is the rally backed by backwardation?",
        "overlay_preset_volatility": "Price + OVX",
        "overlay_preset_volatility_hint": "Calm trend or stress-driven move?",
        "overlay_preset_positioning": "Price + managed money",
        "overlay_preset_positioning_hint": "Are speculative longs confirming the move?",
        "overlay_preset_dollar": "Price + US dollar",
        "overlay_preset_dollar_hint": "Classic oil–dollar macro channel",
        "overlay_preset_demand": "Refinery runs + product stocks",
        "overlay_preset_demand_hint": "End-user demand through the refining chain",
        "overlay_preset_supply": "US production + inventories",
        "overlay_preset_supply_hint": "Is new supply showing up in stocks?",
        "overlay_preset_china": "Price + China PMI + China imports",
        "overlay_preset_china_hint": "Does China demand confirm the oil move?",
        "overlay_preset_recession": "Price + yield curve + NFCI + unemployment",
        "overlay_preset_recession_hint": "Is US recession risk pressuring oil?",
        "overlay_active_hint": "Reading tip: {hint}",
        "sec_status": "Data Status",
        "sec_quality": "Recent Data Quality Findings",
        "sec_capabilities": "System Capabilities",
        "h_aligned": "Factors aligned with the bias",
        "h_counter": "Counteracting factors",
        "h_confidence": "Confidence: {value}",
        "h_changed": "What changed",
        "h_missing": "Missing inputs",
        "none": "None.",
        "no_data": "No data ingested for this series yet.",
        "no_issues": "No issues recorded.",
        "stat_obs": "observations",
        "stat_raw": "raw payloads archived",
        "stat_snaps": "snapshots",
        "stat_issues": "quality findings",
        "th_series": "Series",
        "th_description": "Description",
        "th_source": "Source",
        "th_freq": "Freq",
        "th_last": "Last obs",
        "th_age": "Age",
        "th_state": "State",
        "th_count": "# obs",
        "th_revisions": "# revisions",
        "th_when": "When (UTC)",
        "th_type": "Type",
        "th_detail": "Detail",
        "fact_meta": "series: {series_id} · as of {as_of}",
        "footer": (
            "Every claim on this panel is derived from a stored series and observation date. "
            "This is analytical state description, not a trade recommendation. "
            "See docs/PROJECT_MASTER_DOCUMENT.md and docs/adr/ for design decisions."
        ),
        "chart_close": "Close",
        "chart_ma20": "MA20",
        "chart_ma50": "MA50",
        "chart_band_min": "5y min",
        "chart_band_max": "5y max",
        "chart_band_mean": "5y mean",
        "chart_bias": "Bias",
    },
    "fa": {
        "page_title": "پلتفرم هوش بازار - {asset}",
        "h1": "پلتفرم هوش بازار — نفت خام {asset}",
        "subtitle": "اسنپ‌شات در تاریخ {as_of} · تولیدشده در {generated} · منابع: {sources}",
        "pill_bias": "سوگیری: {value}",
        "pill_confidence": "اطمینان: {value}",
        "pill_balance": "عرضه/تقاضا: {value}",
        "kpi_bias": "سوگیری جهت‌دار",
        "kpi_confidence": "اطمینان",
        "nav_label": "پرش به بخش",
        "sec_overview": "نمای کلی بازار",
        "ov_regime": "رژیم قیمتی",
        "ov_balance": "تعادل عرضه/تقاضا",
        "ov_macro": "ماکرو (چین / رکود)",
        "ov_macro_relevance": "اهمیت ماکرو",
        "sec_events": "رویدادهای فعال (ثبت دستی)",
        "events_empty": "رویداد فعالی نیست. با دستور mip event add اضافه کنید.",
        "th_event_date": "تاریخ",
        "th_event_type": "نوع",
        "th_polarity": "قطبیت",
        "th_importance": "اهمیت",
        "th_title": "عنوان",
        "ov_top_bull": "مهم‌ترین محرک‌های صعودی",
        "ov_top_bear": "مهم‌ترین محرک‌های نزولی",
        "ov_risks": "ریسک‌های اصلی این تحلیل",
        "regime_up": "روند صعودی",
        "regime_down": "روند نزولی",
        "regime_flat": "در حال گذار / رِنج",
        "regime_unknown": "نامشخص (تاریخچه قیمت ناکافی)",
        "risk_vol": "نوسان در صدک {pct} — رژیم ممکن است سریع تغییر کند",
        "risk_missing": "{n} ورودی غایب",
        "risk_stale": "{n} سری کهنه (از جهت‌گیری کنار گذاشته شده)",
        "risk_none": "ریسک داده‌ای مهمی وجود ندارد.",
        "sec_evolution": "تحول سوگیری",
        "evo_empty": "هنوز ارزیابی ذخیره‌شده کافی نیست — تاریخچه با هر اجرا انباشته می‌شود.",
        "h_transitions": "گذارها",
        "prev_state": "قبلی: {bias} · اطمینان {confidence}",
        "curr_state": "فعلی: {bias} · اطمینان {confidence}",
        "no_prev_state": "اولین ارزیابی ذخیره‌شده — هنوز چیزی برای مقایسه نیست.",
        "sec_evidence": "وضعیت بازار — شواهد",
        "sec_narrative": "روایت — چرا",
        "sec_scenarios": "سناریوها — مسیرهای محتمل",
        "scn_hint": "سه مسیر قاعده‌محور از همان شواهد ذخیره‌شده — سناریوی تحلیلی است، نه پیش‌بینی (ADR-0015).",
        "scn_bullish": "سناریوی صعودی",
        "scn_bearish": "سناریوی نزولی",
        "scn_base": "سناریوی پایه",
        "scn_aligned": "هم‌جهت با شواهد فعلی",
        "scn_contrary": "نیازمند چرخش شواهد فعلی",
        "scn_default": "مسیر پیش‌فرض / تثبیت",
        "scn_evidence": "شواهد فعلی",
        "scn_catalysts": "کاتالیزورها",
        "scn_invalidation": "شرایط ابطال",
        "scn_contradictions": "تناقض‌های موجود در شواهد",
        "scn_no_contradictions": "تناقض صریحی میان سیگنال‌های اصلی نیست.",
        "sec_charts": "نمودارها — دو سال اخیر",
        "sec_overlay": "همپوشانی — مقایسه سری‌ها",
        "overlay_hint": "یک ترکیب تحلیلی آماده انتخاب کنید، یا «سفارشی» را بزنید تا خودتان سری‌ها را انتخاب کنید. مقادیر در بازهٔ نمودار به ۰–۱۰۰ نرمال شده‌اند؛ با نگه داشتن نشانگر روی نقطه، مقدار خام و واحد دیده می‌شود.",
        "overlay_select_all": "انتخاب همه",
        "overlay_clear": "پاک کردن",
        "overlay_empty": "حداقل یک سری را انتخاب کنید.",
        "overlay_y": "نرمال‌شده (۰–۱۰۰)",
        "overlay_presets_label": "ترکیب‌ها",
        "overlay_custom": "سفارشی",
        "overlay_preset_fundamentals": "قیمت + موجودی + ساختار",
        "overlay_preset_fundamentals_hint": "آیا قیمت و تنگی فیزیکی هم‌خوان‌اند؟",
        "overlay_preset_structure": "قیمت + اسپرد M1−M2",
        "overlay_preset_structure_hint": "آیا رالی با بک‌واردیشن پشتیبانی می‌شود؟",
        "overlay_preset_volatility": "قیمت + OVX",
        "overlay_preset_volatility_hint": "روند آرام است یا حرکت استرس‌محور؟",
        "overlay_preset_positioning": "قیمت + Managed Money",
        "overlay_preset_positioning_hint": "آیا سفته‌بازان حرکت را تأیید می‌کنند؟",
        "overlay_preset_dollar": "قیمت + دلار آمریکا",
        "overlay_preset_dollar_hint": "کانال کلاسیک ماکروی نفت–دلار",
        "overlay_preset_demand": "بهره‌برداری پالایشگاه + موجودی فرآورده",
        "overlay_preset_demand_hint": "تقاضای نهایی از مسیر زنجیره پالایش",
        "overlay_preset_supply": "تولید آمریکا + موجودی",
        "overlay_preset_supply_hint": "آیا عرضهٔ جدید در موجودی دیده می‌شود؟",
        "overlay_preset_china": "قیمت + PMI چین + واردات چین",
        "overlay_preset_china_hint": "آیا تقاضای چین حرکت نفت را تأیید می‌کند؟",
        "overlay_preset_recession": "قیمت + منحنی بازده + NFCI + بیکاری",
        "overlay_preset_recession_hint": "آیا ریسک رکود آمریکا روی نفت فشار می‌آورد؟",
        "overlay_active_hint": "نکتهٔ خواندن: {hint}",
        "sec_status": "وضعیت داده‌ها",
        "sec_quality": "یافته‌های اخیر کیفیت داده",
        "sec_capabilities": "قابلیت‌های سیستم",
        "h_aligned": "عوامل هم‌جهت با سوگیری",
        "h_counter": "عوامل مخالف",
        "h_confidence": "اطمینان: {value}",
        "h_changed": "چه چیزی تغییر کرده",
        "h_missing": "ورودی‌های غایب",
        "none": "موردی نیست.",
        "no_data": "هنوز داده‌ای برای این سری وارد نشده است.",
        "no_issues": "یافته‌ای ثبت نشده است.",
        "stat_obs": "مشاهده",
        "stat_raw": "پاسخ خام آرشیو شده",
        "stat_snaps": "اسنپ‌شات",
        "stat_issues": "یافته کیفیت",
        "th_series": "سری",
        "th_description": "توضیح",
        "th_source": "منبع",
        "th_freq": "تناوب",
        "th_last": "آخرین مشاهده",
        "th_age": "سن",
        "th_state": "وضعیت",
        "th_count": "تعداد مشاهده",
        "th_revisions": "تعداد بازبینی",
        "th_when": "زمان (UTC)",
        "th_type": "نوع",
        "th_detail": "جزئیات",
        "fact_meta": "سری: {series_id} · در تاریخ {as_of}",
        "footer": (
            "هر ادعا در این پنل از یک سری ذخیره‌شده و تاریخ مشاهده مشتق شده است. "
            "این توصیف تحلیلی وضعیت است، نه توصیه معاملاتی. "
            "برای تصمیم‌های طراحی به docs/PROJECT_MASTER_DOCUMENT.md و docs/adr/ مراجعه کنید."
        ),
        "chart_close": "Close",
        "chart_ma20": "MA20",
        "chart_ma50": "MA50",
        "chart_band_min": "کمینه ۵ ساله",
        "chart_band_max": "بیشینه ۵ ساله",
        "chart_band_mean": "میانگین ۵ ساله",
        "chart_bias": "سوگیری",
    },
}

# Analytical title values (bias / confidence / balance) — display only.
BIAS: dict[str, str] = {
    "bullish": "صعودی",
    "moderately bullish": "نسبتاً صعودی",
    "neutral / mixed": "خنثی / مختلط",
    "moderately bearish": "نسبتاً نزولی",
    "bearish": "نزولی",
    "unknown (insufficient data)": "نامشخص (داده ناکافی)",
}

CONFIDENCE: dict[str, str] = {
    "Low": "پایین",
    "Medium-Low": "نسبتاً پایین",
    "Medium": "متوسط",
    "High": "بالا",
}

BALANCE: dict[str, str] = {
    "tightening": "در حال تنگ‌شدن",
    "loosening": "در حال شل‌شدن",
    "balanced / mixed": "متعادل / مختلط",
    "unknown (no fundamental data)": "نامشخص (بدون داده بنیادی)",
}

MACRO_BALANCE: dict[str, str] = {
    "supportive for oil demand": "حامی تقاضای نفت",
    "headwind for oil demand": "خلاف جهت تقاضای نفت",
    "mixed / inconclusive": "مختلط / نامشخص",
    "unknown (no Phase-3 macro data)": "نامشخص (بدون داده ماکرو فاز ۳)",
}

MACRO_RELEVANCE: dict[str, str] = {
    "elevated": "بالا",
    "moderate": "متوسط",
    "secondary": "فرعی",
    "unavailable": "ناموجود",
}

STATE: dict[str, str] = {
    "ok": "سالم",
    "stale": "کهنه",
    "missing": "غایب",
    "STALE": "کهنه",
}

# Fact card titles by fact id (detail lines stay English).
FACT_LABEL: dict[str, str] = {
    "price_trend": "روند قیمت",
    "realized_vol": "نوسان تحقق‌یافته",
    "implied_vol": "نوسان ضمنی (OVX)",
    "market_structure": "ساختار بازار فیوچرز (M1−M2)",
    "inventories": "موجودی تجاری نفت خام آمریکا",
    "cushing": "موجودی کوشینگ (نقطه تحویل WTI)",
    "spr": "ذخایر استراتژیک نفت (SPR)",
    "product_stocks": "موجودی فرآورده‌های پالایشی (بنزین + دیزل)",
    "us_production": "تولید نفت خام آمریکا",
    "opec_production": "تولید نفت خام اوپک (EIA STEO)",
    "refinery_util": "ضریب بهره‌برداری پالایشگاه",
    "net_imports": "خالص واردات نفت خام آمریکا",
    "dollar": "دلار آمریکا (شاخص گسترده)",
    "rates": "نرخ بهره فدرال",
    "positioning": "خالص پوزیشن Managed Money",
    "china_pmi": "PMI تولیدی چین",
    "china_crude_imports": "واردات نفت خام چین (ارزش گمرکی)",
    "yield_curve": "اسپرد بازده ۱۰ساله−۲ساله آمریکا",
    "financial_conditions": "شرایط مالی آمریکا (NFCI)",
    "unemployment": "نرخ بیکاری آمریکا",
}

# Chart titles by chart id.
CHART_TITLE: dict[str, str] = {
    "price": "قرارداد ماه اول WTI (CL=F) با میانگین‌های ۲۰ و ۵۰ روزه",
    "structure": "اسپرد تقویمی M1−M2 (بک‌واردیشن > 0)",
    "bias_evolution": "تحول سوگیری در طول زمان",
    "wti_price_close": "قیمت پایانی ماه اول WTI (CL=F)",
    "wti_price_spot": "قیمت اسپات WTI، کوشینگ",
    "wti_vol_ovx": "نوسان ضمنی (OVX)",
    "wti_inventory_us_commercial": "موجودی تجاری نفت خام آمریکا",
    "wti_inventory_cushing": "موجودی کوشینگ (نقطه تحویل WTI)",
    "wti_inventory_spr": "ذخایر استراتژیک نفت (SPR)",
    "wti_inventory_gasoline": "موجودی بنزین آمریکا",
    "wti_inventory_distillate": "موجودی دیزل آمریکا",
    "wti_supply_us_production": "تولید نفت خام آمریکا",
    "wti_supply_opec_production": "تولید نفت خام اوپک (EIA STEO)",
    "wti_supply_refinery_util": "ضریب بهره‌برداری پالایشگاه",
    "wti_trade_imports": "واردات نفت خام آمریکا",
    "wti_trade_exports": "صادرات نفت خام آمریکا",
    "wti_positioning_mm_net": "خالص پوزیشن Managed Money",
    "wti_positioning_open_interest": "Open Interest (فیوچرز WTI)",
    "macro_usd_broad": "شاخص گسترده دلار آمریکا",
    "macro_rates_fedfunds": "نرخ موثر فدرال فاندز",
    "macro_rates_t10y2y": "اسپرد بازده ۱۰ساله−۲ساله آمریکا",
    "macro_financial_nfci": "شرایط مالی آمریکا (NFCI)",
    "macro_labor_unrate": "نرخ بیکاری آمریکا",
    "macro_china_pmi": "PMI تولیدی چین",
    "macro_china_crude_imports": "ارزش واردات نفت خام چین",
}

# Series description column in the status table.
SERIES_DESC: dict[str, str] = {
    "wti.price.open": "قرارداد ماه اول WTI، قیمت باز",
    "wti.price.high": "قرارداد ماه اول WTI، بالاترین",
    "wti.price.low": "قرارداد ماه اول WTI، پایین‌ترین",
    "wti.price.close": "قرارداد ماه اول WTI، قیمت پایانی",
    "wti.price.volume": "قرارداد ماه اول WTI، حجم",
    "wti.vol.ovx": "شاخص نوسان ضمنی نفت خام CBOE",
    "wti.price.m2_close": "قرارداد ماه دوم WTI، قیمت پایانی (رولینگ)",
    "wti.price.spot": "قیمت اسپات WTI، کوشینگ (کنترل متقابل در برابر فیوچرز)",
    "macro.usd.broad": "شاخص گسترده دلار آمریکا",
    "macro.rates.fedfunds": "نرخ موثر فدرال فاندز",
    "macro.rates.t10y2y": "اسپرد بازده ۱۰ساله منهای ۲ساله خزانه‌داری آمریکا",
    "macro.financial.nfci": "شاخص شرایط مالی ملی شیکاگو فدرال",
    "macro.labor.unrate": "نرخ بیکاری غیرنظامی آمریکا",
    "macro.china.pmi": "PMI تولیدی چین (NBS از طریق chinadata.live)",
    "macro.china.crude_imports": "ارزش واردات نفت خام چین (GACC HS 270900)",
    "wti.inventory.us_commercial": "موجودی تجاری نفت خام آمریکا بدون SPR",
    "wti.inventory.cushing": "موجودی نفت خام کوشینگ، اوکلاهما (نقطه تحویل WTI)",
    "wti.inventory.spr": "ذخایر استراتژیک نفت خام آمریکا",
    "wti.inventory.gasoline": "کل موجودی بنزین موتوری آمریکا (شاخص تقاضا)",
    "wti.inventory.distillate": "موجودی سوخت دیزل آمریکا (شاخص تقاضا)",
    "wti.supply.us_production": "تولید میدان نفت خام آمریکا (برآورد هفتگی)",
    "wti.supply.refinery_util": "درصد بهره‌برداری پالایشگاه‌های آمریکا",
    "wti.trade.imports": "واردات نفت خام آمریکا",
    "wti.trade.exports": "صادرات نفت خام آمریکا",
    "wti.supply.opec_production": "تولید نفت خام اوپک (EIA STEO، فقط تاریخچه)",
    "wti.positioning.mm_net": "خالص پوزیشن Managed Money، WTI",
    "wti.positioning.open_interest": "کل Open Interest، WTI",
}

CAPABILITIES_EN: list[tuple[str, str]] = [
    ("Connector-based ingestion",
     "Independent connectors for Yahoo Finance, EIA, FRED and CFTC COT (official API with "
     "validated mirror fallback). Providers are replaceable without touching the core (ADR-0008/0009)."),
    ("Revision-aware storage",
     "Append-only observations: provider revisions never overwrite history, so "
     "\"what did we know last week?\" stays answerable. Raw payloads archived for re-processing."),
    ("Data quality as visible data",
     "Freshness bounds per series, futures-vs-spot cross-check, jump detection. Failures "
     "surface in the narrative and this panel - never silent log lines."),
    ("Explainable market narrative",
     "Rule-based bias with supporting AND counteracting evidence; every claim traceable "
     "to a stored series and observation date. No black-box scores (ADR-0004)."),
    ("Qualitative confidence",
     "Low / Medium / High with explicit reasons that raise or lower it. Numeric scores "
     "deferred until a real model backs them (ADR-0006)."),
    ("Change detection",
     "Each narrative is built from a point-in-time snapshot and compared with the previous "
     "one to answer: what changed?"),
    ("Asset-agnostic core",
     "WTI is configuration, not code. The Series/Observation/Event model contains nothing "
     "oil-specific (ADR-0003)."),
]

CAPABILITIES_FA: list[tuple[str, str]] = [
    ("ورود داده مبتنی بر کانکتور",
     "کانکتورهای مستقل برای Yahoo Finance، EIA، FRED و CFTC COT "
     "(API رسمی با پشتیبان Mirror اعتبارسنجی‌شده). منابع بدون تغییر هسته قابل تعویض‌اند "
     "(ADR-0008/0009)."),
    ("ذخیره‌سازی آگاه از بازبینی",
     "مشاهده‌ها فقط افزودنی‌اند: بازبینی‌های ارائه‌دهنده تاریخچه را بازنویسی نمی‌کنند، "
     "پس «هفته‌ی پیش چه می‌دانستیم؟» قابل پاسخ است. پاسخ‌های خام برای پردازش مجدد آرشیو می‌شوند."),
    ("کیفیت داده به‌عنوان داده قابل‌مشاهده",
     "حد تازگی برای هر سری، کنترل متقابل فیوچرز در برابر اسپات، تشخیص جهش. "
     "خطاها در روایت و این پنل دیده می‌شوند — نه فقط در لاگ."),
    ("روایت توضیح‌پذیر بازار",
     "سوگیری قاعده‌محور با شواهد موافق و مخالف؛ هر ادعا به یک سری و تاریخ مشاهده "
     "قابل ردیابی است. بدون امتیاز جعبه سیاه (ADR-0004)."),
    ("اطمینان کیفی",
     "پایین / متوسط / بالا با دلایل صریح که آن را بالا یا پایین می‌برند. "
     "امتیاز عددی تا وقتی مدل واقعی نداشته باشیم به تعویق افتاده است (ADR-0006)."),
    ("تشخیص تغییر",
     "هر روایت از یک اسنپ‌شات نقطه‌ای ساخته می‌شود و با قبلی مقایسه می‌شود "
     "تا به این سؤال پاسخ دهد: چه چیزی تغییر کرده؟"),
    ("هسته مستقل از دارایی",
     "WTI پیکربندی است، نه کد. مدل Series/Observation/Event چیزی نفت‌ویژه ندارد "
     "(ADR-0003)."),
]


def ui(lang: str) -> dict[str, str]:
    return UI.get(lang, UI["en"])


def t_bias(value: str, lang: str) -> str:
    if lang != "fa":
        return value
    return BIAS.get(value, value)


def t_confidence(value: str, lang: str) -> str:
    if lang != "fa":
        return value
    return CONFIDENCE.get(value, value)


def t_balance(value: str, lang: str) -> str:
    if lang != "fa":
        return value
    return BALANCE.get(value, value)


def t_macro_balance(value: str, lang: str) -> str:
    if lang != "fa":
        return value
    return MACRO_BALANCE.get(value, value)


def t_macro_relevance(value: str, lang: str) -> str:
    if lang != "fa":
        return value
    return MACRO_RELEVANCE.get(value, value)


def t_state(value: str, lang: str) -> str:
    if lang != "fa":
        return value.upper() if value in {"ok", "stale", "missing"} else value
    return STATE.get(value, STATE.get(value.lower(), value))


def t_fact_label(fact_id: str, english: str, lang: str) -> str:
    if lang != "fa":
        return english
    return FACT_LABEL.get(fact_id, english)


def t_chart_title(chart_id: str, english: str, lang: str) -> str:
    if lang != "fa":
        return english
    return CHART_TITLE.get(chart_id, english)


def t_series_desc(series_id: str, english: str, lang: str) -> str:
    if lang != "fa":
        return english
    return SERIES_DESC.get(series_id, english)


def capabilities(lang: str) -> list[tuple[str, str]]:
    return CAPABILITIES_FA if lang == "fa" else CAPABILITIES_EN


def localize_charts(charts: list[dict[str, Any]], lang: str) -> list[dict[str, Any]]:
    """Return a shallow copy of chart configs with localized titles/labels only."""
    if lang == "en":
        return charts
    strings = ui(lang)
    dataset_labels = {
        "Close": strings["chart_close"],
        "MA20": strings["chart_ma20"],
        "MA50": strings["chart_ma50"],
        "5y min": strings["chart_band_min"],
        "5y max": strings["chart_band_max"],
        "5y mean": strings["chart_band_mean"],
        "Bias": strings["chart_bias"],
    }
    out = []
    for c in charts:
        cc = dict(c)
        cc["title"] = t_chart_title(c["id"], c["title"], lang)
        if c.get("datasets"):
            datasets = []
            for d in c["datasets"]:
                dd = dict(d)
                if d["label"] in dataset_labels:
                    dd["label"] = dataset_labels[d["label"]]
                elif d.get("main"):
                    dd["label"] = cc["title"]
                datasets.append(dd)
            cc["datasets"] = datasets
        out.append(cc)
    return out
