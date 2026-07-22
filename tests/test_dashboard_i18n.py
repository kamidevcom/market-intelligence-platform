"""Smoke tests for dashboard localization (titles only; values stay Latin)."""

from mip.dashboard_i18n import (
    t_bias, t_confidence, t_fact_label, t_chart_title, localize_charts, ui,
)


def test_persian_titles_only():
    assert t_bias("moderately bearish", "fa") == "نسبتاً نزولی"
    assert t_bias("moderately bearish", "en") == "moderately bearish"
    assert t_confidence("Medium", "fa") == "متوسط"
    assert t_fact_label("inventories", "US commercial crude inventories", "fa") == (
        "موجودی تجاری نفت خام آمریکا")
    assert "WTI" in t_chart_title("price", "WTI Front-Month", "fa")
    assert t_chart_title("price", "WTI Front-Month", "fa") != "WTI Front-Month"


def test_chart_localization_keeps_numeric_labels():
    charts = [{
        "id": "price",
        "title": "WTI Front-Month (CL=F) with 20/50-day MAs",
        "unit": "USD/bbl",
        "labels": ["2026-01-01", "2026-01-02"],
        "datasets": [
            {"label": "Close", "data": [70.1, 71.2], "color": "#4fc3f7", "fill": True},
        ],
    }]
    fa = localize_charts(charts, "fa")
    assert fa[0]["labels"] == ["2026-01-01", "2026-01-02"]
    assert fa[0]["datasets"][0]["data"] == [70.1, 71.2]
    assert fa[0]["unit"] == "USD/bbl"
    assert fa[0]["title"] != charts[0]["title"]


def test_ui_keys_match_between_languages():
    assert set(ui("en")) == set(ui("fa"))
