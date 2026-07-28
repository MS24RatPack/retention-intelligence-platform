"""
dashboard.py
Generates a single unified dashboard.html with 5 tab sections.
Pulls all rendered content from the scored dataframe and supporting data structures.
"""

import json
from datetime import date
import pandas as pd
from config import (
    PRODUCT_NAME,
    ACTIVATION_MILESTONES,
    ACTIVATION_TIER_BANDS,
    NRR_TARGET,
    NRR_GROSS_RETENTION,
    NRR_LEVERS,
    INTERVENTION_THRESHOLD,
    RED_CUTOFF,
    SCORING_SIGNALS,
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _fmt_dollar(n: float) -> str:
    return f"${int(round(n)):,}"


def _risk_colors(tier: str) -> dict:
    return {
        "Thriving": {"badge_bg": "var(--brand-soft)", "badge_text": "var(--brand-dark)", "bar": "var(--brand)"},
        "At-Risk":  {"badge_bg": "var(--warn-soft)", "badge_text": "var(--warn-dark)", "bar": "var(--warn)"},
        "Churning": {"badge_bg": "var(--danger-soft)", "badge_text": "var(--danger-dark)", "bar": "var(--danger)"},
    }.get(tier, {"badge_bg": "var(--surface-alt)", "badge_text": "var(--ink-muted)", "bar": "var(--ink-faint)"})


def _tier_badge(tier: str) -> str:
    c = _risk_colors(tier)
    return (
        f'<span style="background:{c["badge_bg"]};color:{c["badge_text"]};'
        f'padding:3px 10px;border-radius:20px;font-size:11px;font-weight:600;">'
        f'{tier}</span>'
    )


def _score_bar(score: float, tier: str) -> str:
    color = _risk_colors(tier)["bar"]
    return (
        f'<div style="display:flex;align-items:center;gap:8px;">'
        f'<div style="flex:1;height:5px;background:var(--surface-alt);border-radius:3px;min-width:60px;">'
        f'<div style="width:{score}%;height:100%;background:{color};border-radius:3px;"></div>'
        f'</div>'
        f'<span style="font-size:13px;font-weight:700;color:var(--ink);min-width:28px;">{score}</span>'
        f'</div>'
    )


def _trend_arrow(current, previous, higher_is_better: bool = True) -> str:
    if previous is None:
        return '<span style="color:var(--ink-faint);">—</span>'
    delta = current - previous
    if abs(delta) < 0.5:
        return '<span style="color:var(--ink-faint);">—</span>'
    improved = (delta > 0) == higher_is_better
    arrow = "▲" if delta > 0 else "▼"
    color = "var(--brand)" if improved else "var(--danger)"
    return f'<span style="color:{color};font-size:12px;font-weight:700;">{arrow} {abs(int(delta))}</span>'


# ---------------------------------------------------------------------------
# Tab 1: Overview
# ---------------------------------------------------------------------------

def _render_overview(df: pd.DataFrame, expansion_pipeline: list, snapshot: dict | None) -> str:
    total = len(df)
    thriving_df = df[df["risk_tier"] == "Thriving"]
    at_risk_df  = df[df["risk_tier"] == "At-Risk"]
    churning_df = df[df["risk_tier"] == "Churning"]

    thriving_count = len(thriving_df)
    at_risk_count  = len(at_risk_df)
    churning_count = len(churning_df)

    thriving_arr = thriving_df["contract_value_mo"].sum()
    at_risk_arr  = at_risk_df["contract_value_mo"].sum()
    churning_arr = churning_df["contract_value_mo"].sum()
    total_arr    = df["contract_value_mo"].sum()

    avg_score = round(df["churn_risk_score"].mean(), 1)

    prev = snapshot or {}
    t_arrow = _trend_arrow(thriving_count, prev.get("thriving_count"), higher_is_better=True)
    r_arrow = _trend_arrow(at_risk_count, prev.get("at_risk_count"),   higher_is_better=False)
    c_arrow = _trend_arrow(churning_count, prev.get("churning_count"), higher_is_better=False)

    # Segment breakdown
    seg_rows = ""
    for vertical in ["Fintech", "Healthtech", "HR & People Ops", "DevTools"]:
        vdf = df[df["vertical"] == vertical]
        if vdf.empty:
            continue
        v_thriving = (vdf["risk_tier"] == "Thriving").sum()
        v_at_risk  = (vdf["risk_tier"] == "At-Risk").sum()
        v_churning = (vdf["risk_tier"] == "Churning").sum()
        v_avg      = round(vdf["churn_risk_score"].mean(), 1)
        health_color = "var(--brand)" if v_avg < 40 else ("var(--warn)" if v_avg < 70 else "var(--danger)")
        seg_rows += f"""
        <tr>
          <td style="padding:10px 12px;font-size:13px;font-weight:600;color:var(--ink);">{vertical}</td>
          <td style="padding:10px 12px;font-size:13px;color:var(--ink-muted);text-align:center;">{len(vdf)}</td>
          <td style="padding:10px 12px;font-size:13px;font-weight:700;color:{health_color};text-align:center;">{v_avg}</td>
          <td style="padding:10px 12px;font-size:13px;color:var(--brand);text-align:center;">{v_thriving}</td>
          <td style="padding:10px 12px;font-size:13px;color:var(--warn);text-align:center;">{v_at_risk}</td>
          <td style="padding:10px 12px;font-size:13px;color:var(--danger);text-align:center;">{v_churning}</td>
        </tr>"""

    # Expansion pipeline
    exp_cards = ""
    for item in expansion_pipeline:
        exp_cards += f"""
        <div style="background:var(--brand-soft2);border:1px solid var(--brand-border);border-radius:10px;padding:14px 16px;margin-bottom:8px;">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
            <span style="font-size:14px;font-weight:700;color:var(--ink);">{item['company_name']}</span>
            <span style="font-size:12px;font-weight:700;color:var(--brand);">+{_fmt_dollar(item['lever_mrr'])}/mo</span>
          </div>
          <div style="font-size:12px;color:var(--ink-muted);margin-bottom:6px;">{item['vertical']} &middot; Health score: {item['churn_risk_score']}</div>
          <div style="font-size:11px;font-weight:600;background:var(--brand-soft);color:var(--brand-dark);display:inline-block;padding:2px 8px;border-radius:20px;">
            &#8599; {item['lever_label']}
          </div>
        </div>"""

    if not exp_cards:
        exp_cards = '<div style="color:var(--ink-faint);font-size:13px;padding:16px 0;">No Thriving accounts with expansion signals identified.</div>'

    return f"""
    <div class="container">
      <div style="margin-bottom:20px;">
        <div style="font-size:24px;font-weight:800;color:var(--ink);letter-spacing:-.01em;">Portfolio Health Overview</div>
        <div style="font-size:14px;color:var(--ink-muted);margin-top:4px;">Executive summary &middot; {total} accounts &middot; {_fmt_dollar(total_arr)}/mo total revenue (ARR) &middot; Avg risk score: {avg_score}</div>
      </div>

      <div class="legend">
        <b>How to read this</b>
        <span class="item"><span class="dot" style="background:var(--brand);"></span>Thriving &mdash; healthy, no action needed</span>
        <span class="item"><span class="dot" style="background:var(--warn);"></span>At-Risk &mdash; showing warning signs, worth a check-in</span>
        <span class="item"><span class="dot" style="background:var(--danger);"></span>Churning &mdash; urgent, needs outreach now</span>
        <span class="item" style="color:var(--ink-faint);">ARR = Annual Recurring Revenue</span>
      </div>

      <!-- Stat cards -->
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:28px;">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:20px 22px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Thriving</div>
          <div style="display:flex;align-items:baseline;gap:10px;">
            <div style="font-size:36px;font-weight:700;color:var(--brand);">{thriving_count}</div>
            {t_arrow}
          </div>
          <div style="font-size:12px;color:var(--ink-muted);margin-top:4px;">{_fmt_dollar(thriving_arr)}/mo ARR</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:20px 22px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">At-Risk</div>
          <div style="display:flex;align-items:baseline;gap:10px;">
            <div style="font-size:36px;font-weight:700;color:var(--warn);">{at_risk_count}</div>
            {r_arrow}
          </div>
          <div style="font-size:12px;color:var(--ink-muted);margin-top:4px;">{_fmt_dollar(at_risk_arr)}/mo ARR</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:20px 22px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Churning</div>
          <div style="display:flex;align-items:baseline;gap:10px;">
            <div style="font-size:36px;font-weight:700;color:var(--danger);">{churning_count}</div>
            {c_arrow}
          </div>
          <div style="font-size:12px;color:var(--ink-muted);margin-top:4px;">{_fmt_dollar(churning_arr)}/mo ARR at risk</div>
        </div>
      </div>

      <!-- Lower row: segment breakdown + expansion pipeline -->
      <div style="display:grid;grid-template-columns:1.6fr 1fr;gap:20px;margin-bottom:28px;">

        <!-- Segment breakdown -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden;">
          <div style="padding:16px 20px;border-bottom:1px solid var(--surface-alt);">
            <div style="font-size:13px;font-weight:700;color:var(--ink);">Segment Breakdown</div>
            <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">Health by vertical</div>
          </div>
          <table style="width:100%;border-collapse:collapse;">
            <thead>
              <tr style="background:var(--paper);">
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:left;">Vertical</th>
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:center;">Accounts</th>
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:center;">Avg Score</th>
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--brand);text-align:center;">&#10003;</th>
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--warn);text-align:center;">&#9888;</th>
                <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--danger);text-align:center;">&#9888;&#9888;</th>
              </tr>
            </thead>
            <tbody style="divide-y:var(--surface-alt);">
              {seg_rows}
            </tbody>
          </table>
        </div>

        <!-- Expansion pipeline -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px 20px;">
          <div style="font-size:13px;font-weight:700;color:var(--ink);margin-bottom:4px;">Expansion Pipeline</div>
          <div style="font-size:12px;color:var(--ink-faint);margin-bottom:14px;">Top healthy accounts with upsell room</div>
          {exp_cards}
        </div>

      </div>
    </div>"""


# ---------------------------------------------------------------------------
# Tab 2: Churn Risk
# ---------------------------------------------------------------------------

def _churn_card(row: pd.Series) -> str:
    tier = row["risk_tier"]
    rc = _risk_colors(tier)
    drivers_html = "".join(
        f'<div style="font-size:12px;color:var(--ink-muted);padding:2px 0 2px 10px;'
        f'border-left:2px solid var(--border);margin-bottom:3px;">&#8212; {d}</div>'
        for d in row.get("signal_drivers", [])
    )
    brief = row.get("cs_brief", "")
    brief_section = ""
    if brief:
        brief_escaped = brief.replace("<", "&lt;").replace(">", "&gt;")
        brief_section = f"""
        <details style="background:var(--paper);border:1px solid var(--border);border-radius:8px;margin-top:12px;">
          <summary style="padding:10px 14px;cursor:pointer;list-style:none;font-size:10px;
                          font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);
                          user-select:none;">&#9654; CS Brief (AI-generated)</summary>
          <div style="padding:0 14px 14px;font-size:13px;color:var(--ink-soft);line-height:1.6;">{brief_escaped}</div>
        </details>"""

    score = row["churn_risk_score"]
    arr_mo = row["contract_value_mo"]
    border = "var(--danger-border)" if tier == "Churning" else ("var(--warn-border)" if tier == "At-Risk" else "var(--border)")

    return f"""
    <div class="churn-card" data-score="{score}" data-arr="{arr_mo * 12}"
         style="background:var(--surface);border:1px solid {border};border-radius:12px;
                padding:18px 20px;margin-bottom:10px;">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap;">
        <span style="font-size:15px;font-weight:700;color:var(--ink);">{row['company_name']}</span>
        {_tier_badge(tier)}
        <span style="font-size:12px;color:var(--ink-faint);">{row['vertical']} &middot; {row['months_on_platform']}mo on platform</span>
        <span style="font-size:12px;font-weight:600;color:var(--ink);margin-left:auto;">{_fmt_dollar(arr_mo)}/mo</span>
      </div>
      <div style="display:flex;align-items:center;gap:16px;margin-bottom:10px;flex-wrap:wrap;">
        <div style="min-width:200px;">{_score_bar(score, tier)}</div>
      </div>
      {drivers_html}
      {brief_section}
    </div>"""


def _render_churn_risk(df: pd.DataFrame) -> str:
    df_by_score = df.sort_values("churn_risk_score", ascending=False)
    df_by_arr   = df.sort_values("arr_at_risk", ascending=False)

    cards_score = "".join(_churn_card(row) for _, row in df_by_score.iterrows())
    cards_arr   = "".join(_churn_card(row) for _, row in df_by_arr.iterrows())

    churning_arr = df[df["risk_tier"] == "Churning"]["contract_value_mo"].sum() * 12
    at_risk_arr  = df[df["risk_tier"] == "At-Risk"]["contract_value_mo"].sum() * 12

    return f"""
    <div class="container">
      <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:20px;flex-wrap:wrap;gap:12px;">
        <div>
          <div style="font-size:24px;font-weight:700;color:var(--ink);letter-spacing:-.02em;">Churn Risk</div>
          <div style="font-size:14px;color:var(--ink-muted);margin-top:4px;">
            All {len(df)} accounts ranked by risk &middot;
            <span style="color:var(--danger);font-weight:600;">{_fmt_dollar(churning_arr)}/yr churning ARR</span> &middot;
            <span style="color:var(--warn);font-weight:600;">{_fmt_dollar(at_risk_arr)}/yr at-risk ARR</span>
          </div>
        </div>
        <div style="display:flex;gap:8px;">
          <button onclick="setSortChurn('score')" id="sort-score-btn"
                  style="background:var(--brand);color:white;border:none;border-radius:8px;
                         padding:8px 16px;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit;">
            Sort by Score
          </button>
          <button onclick="setSortChurn('arr')" id="sort-arr-btn"
                  style="background:var(--surface-alt);color:var(--ink-muted);border:none;border-radius:8px;
                         padding:8px 16px;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit;">
            Sort by ARR at Risk
          </button>
        </div>
      </div>

      <div id="churn-view-score">{cards_score}</div>
      <div id="churn-view-arr" style="display:none;">{cards_arr}</div>
    </div>"""


# ---------------------------------------------------------------------------
# Tab 3: Activation
# ---------------------------------------------------------------------------

def _milestone_pill(label: str, completed: bool, overdue: bool) -> str:
    if completed:
        bg, text, icon = "var(--brand-soft)", "var(--brand-dark)", "&#10003;"
    elif overdue:
        bg, text, icon = "var(--danger-soft)", "var(--danger-dark)", "&#10005;"
    else:
        bg, text, icon = "var(--surface-alt)", "var(--ink-faint2)", "&middot;"
    return (
        f'<span style="background:{bg};color:{text};padding:3px 9px;border-radius:20px;'
        f'font-size:11px;font-weight:600;white-space:nowrap;">{icon} {label}</span>'
    )


def _render_activation(df: pd.DataFrame, benchmarks: dict) -> str:
    df = df.copy()
    df = df.sort_values("overdue_count", ascending=False).reset_index(drop=True)

    total = len(df)
    underactivated = (df["overdue_count"] > 0).sum()
    on_track = total - underactivated
    activation_rate = round(on_track / total * 100)

    # TTV benchmark table
    bench_rows = ""
    for m in ACTIVATION_MILESTONES:
        mid = m["id"]
        b = benchmarks.get(mid, {})
        target = b.get("target_days", "—")
        actual = b.get("avg_actual")
        actual_str = f"{actual}d" if actual else "—"
        actual_color = "var(--ink)"
        if actual and target and isinstance(actual, (int, float)) and isinstance(target, (int, float)):
            actual_color = "var(--brand)" if actual <= target * 1.2 else "var(--danger)"
        bench_rows += f"""
        <tr>
          <td style="padding:9px 12px;font-size:13px;color:var(--ink-soft);">{m['label']}</td>
          <td style="padding:9px 12px;font-size:13px;color:var(--ink-faint);text-align:center;">{target}d</td>
          <td style="padding:9px 12px;font-size:13px;font-weight:600;color:{actual_color};text-align:center;">{actual_str}</td>
        </tr>"""

    # Account cards
    account_cards = ""
    for _, row in df.iterrows():
        overdue_count = row["overdue_count"]
        days = row["days_on_platform"]
        tier_badge = _tier_badge(row["risk_tier"])

        if overdue_count > 0:
            status_badge = (
                f'<span style="background:var(--danger-soft);color:var(--danger-dark);padding:3px 10px;border-radius:20px;'
                f'font-size:11px;font-weight:600;">&#9888; {overdue_count} overdue</span>'
            )
        else:
            status_badge = (
                '<span style="background:var(--brand-soft);color:var(--brand-dark);padding:3px 10px;border-radius:20px;'
                'font-size:11px;font-weight:600;">&#10003; On track</span>'
            )

        # Milestone pills grouped by tier band
        bands_html = ""
        for band in ACTIVATION_TIER_BANDS:
            band_milestones = [m for m in ACTIVATION_MILESTONES if m["tier_days"] == band["tier_days"]]
            is_due = days >= band["tier_days"]
            pills = ""
            for m in band_milestones:
                completed = bool(row.get(m["id"], False))
                is_overdue = is_due and not completed
                pills += f'<div style="margin-bottom:5px;">{_milestone_pill(m["label"], completed, is_overdue)}</div>'

            band_color = band["color"] if is_due else "var(--ink-faint2)"
            bands_html += f"""
            <div style="flex:1;min-width:150px;">
              <div style="font-size:10px;font-weight:700;letter-spacing:.08em;color:{band_color};
                   text-transform:uppercase;margin-bottom:8px;padding-bottom:5px;
                   border-bottom:2px solid {band_color};">{band['label']}</div>
              {pills}
            </div>"""

        border = "var(--danger-border)" if overdue_count > 0 else "var(--border)"
        bg = "var(--danger-soft2)" if overdue_count > 0 else "white"

        account_cards += f"""
        <div style="background:{bg};border:1px solid {border};border-radius:12px;
             padding:16px 20px;margin-bottom:10px;">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;flex-wrap:wrap;">
            <span style="font-size:14px;font-weight:700;color:var(--ink);">{row['company_name']}</span>
            {tier_badge}
            {status_badge}
            <span style="font-size:12px;color:var(--ink-faint);margin-left:auto;">{row['vertical']} &middot; {row['months_on_platform']}mo</span>
          </div>
          <div style="display:flex;gap:18px;flex-wrap:wrap;">{bands_html}</div>
        </div>"""

    return f"""
    <div class="container">
      <div style="margin-bottom:24px;">
        <div style="font-size:24px;font-weight:700;color:var(--ink);letter-spacing:-.02em;">Activation Tracker</div>
        <div style="font-size:14px;color:var(--ink-muted);margin-top:4px;">
          {underactivated} underactivated &middot; {on_track} on track &middot; {activation_rate}% activation rate
        </div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 340px;gap:20px;margin-bottom:28px;">

        <!-- Account list -->
        <div>
          <div style="font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.1em;
               color:var(--ink-faint);margin-bottom:12px;">Sorted by overdue milestone count</div>
          {account_cards}
        </div>

        <!-- TTV benchmarks -->
        <div>
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden;position:sticky;top:80px;">
            <div style="padding:14px 16px;border-bottom:1px solid var(--surface-alt);">
              <div style="font-size:13px;font-weight:700;color:var(--ink);">TTV Benchmarks</div>
              <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">Target vs portfolio average</div>
            </div>
            <table style="width:100%;border-collapse:collapse;">
              <thead>
                <tr style="background:var(--paper);">
                  <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:left;">Milestone</th>
                  <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:center;">Target</th>
                  <th style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);text-align:center;">Avg Actual</th>
                </tr>
              </thead>
              <tbody>{bench_rows}</tbody>
            </table>
          </div>
        </div>

      </div>
    </div>"""


# ---------------------------------------------------------------------------
# Tab 4: Intervention Queue
# ---------------------------------------------------------------------------

def _intervention_card(item: dict) -> str:
    row   = item["row"]
    tier  = item["tier"]
    gaps  = item["gaps"]
    email = item["email"]

    if tier == "Red":
        c = {"border": "var(--danger-border)", "bg": "var(--danger-soft)", "badge_bg": "var(--danger-soft)",
             "badge_text": "var(--danger-dark)", "label": "Urgent Save-Play", "icon": "&#x1F534;",
             "pill_bg": "var(--danger-soft)", "pill_text": "var(--danger-dark)"}
    else:
        c = {"border": "var(--warn-border)", "bg": "var(--warn-soft2)", "badge_bg": "var(--warn-soft)",
             "badge_text": "var(--warn-dark)", "label": "Re-Engagement", "icon": "&#x1F7E1;",
             "pill_bg": "var(--warn-soft)", "pill_text": "var(--warn-dark)"}

    gap_pills = "".join(
        f'<span style="background:{c["pill_bg"]};color:{c["pill_text"]};padding:3px 9px;'
        f'border-radius:20px;font-size:11px;font-weight:600;white-space:nowrap;">&#10005; {label}</span> '
        for _, label in gaps
    ) or '<span style="color:var(--ink-faint);font-size:12px;">No specific activation gaps flagged</span>'

    drivers_html = "".join(
        f'<div style="font-size:12px;color:var(--ink-muted);padding:2px 0 2px 10px;'
        f'border-left:2px solid var(--border);margin-bottom:3px;">&#8212; {d}</div>'
        for d in row.get("signal_drivers", [])
    )

    email_escaped = (
        email.replace("&", "&amp;")
             .replace("<", "&lt;")
             .replace(">", "&gt;")
             .replace("\n", "<br>")
    )
    # Escape for JS data attribute
    email_js = email.replace('"', "&quot;").replace("\n", "\\n")

    arr_mo = row["contract_value_mo"]

    return f"""
    <div style="background:{c['bg']};border:1px solid {c['border']};border-radius:12px;
         padding:20px 22px;margin-bottom:14px;">
      <div style="display:flex;align-items:flex-start;gap:12px;margin-bottom:14px;flex-wrap:wrap;">
        <div style="flex:1;">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:4px;">
            <span style="font-size:16px;font-weight:700;color:var(--ink);">{row['company_name']}</span>
            <span style="background:{c['badge_bg']};color:{c['badge_text']};padding:3px 10px;
              border-radius:20px;font-size:11px;font-weight:600;">{c['icon']} {c['label'].upper()}</span>
          </div>
          <div style="font-size:12px;color:var(--ink-faint);">{row['vertical']} &middot; {row['months_on_platform']}mo on platform &middot; {_fmt_dollar(arr_mo)}/mo</div>
        </div>
        <div style="min-width:160px;">
          <div style="font-size:10px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Churn Risk Score</div>
          {_score_bar(row['churn_risk_score'], row['risk_tier'])}
        </div>
      </div>

      <div style="margin-bottom:12px;">
        <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);margin-bottom:8px;">Activation Gaps</div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;">{gap_pills}</div>
      </div>

      <div style="margin-bottom:16px;">
        <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);margin-bottom:6px;">Risk Signals</div>
        {drivers_html}
      </div>

      <details style="background:var(--surface);border:1px solid var(--border);border-radius:8px;">
        <summary style="display:flex;justify-content:space-between;align-items:center;
                        padding:12px 16px;cursor:pointer;list-style:none;user-select:none;">
          <span style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--ink-faint);">
            &#9654; Drafted Outreach Email
          </span>
          <button onclick="event.preventDefault();event.stopPropagation();copyEmail(this)"
            data-text="{email_js}"
            style="background:var(--brand);color:white;border:none;border-radius:6px;padding:5px 12px;
                   font-size:11px;font-weight:600;cursor:pointer;font-family:inherit;">
            Copy
          </button>
        </summary>
        <div style="padding:0 16px 16px;border-top:1px solid var(--surface-alt);">
          <div style="font-size:13px;color:var(--ink-soft);line-height:1.7;white-space:pre-wrap;padding-top:12px;">{email_escaped}</div>
        </div>
      </details>
    </div>"""


def _render_intervention_queue(df: pd.DataFrame, items: list) -> str:
    total_at_risk  = len(items)
    revenue_at_risk = sum(i["row"]["contract_value_mo"] for i in items)
    red_count    = sum(1 for i in items if i["tier"] == "Red")
    yellow_count = sum(1 for i in items if i["tier"] == "Yellow")

    cards_html = "".join(_intervention_card(i) for i in items)
    if not cards_html:
        cards_html = '<div style="text-align:center;color:var(--ink-faint);padding:48px;font-size:14px;">No accounts above the intervention threshold.</div>'

    return f"""
    <div class="container">
      <div style="margin-bottom:24px;">
        <div style="font-size:24px;font-weight:800;color:var(--ink);letter-spacing:-.01em;">Today's Action Queue</div>
        <div style="font-size:14px;color:var(--ink-muted);margin-top:4px;">Accounts that need outreach this week &middot; Emails drafted and ready to send</div>
      </div>

      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:28px;">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px 20px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">At-Risk Accounts</div>
          <div style="font-size:28px;font-weight:700;color:var(--ink);">{total_at_risk}</div>
          <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">score &ge; {INTERVENTION_THRESHOLD}</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px 20px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Revenue at Risk</div>
          <div style="font-size:28px;font-weight:700;color:var(--danger);">{_fmt_dollar(revenue_at_risk)}</div>
          <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">/mo combined</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px 20px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Urgent Save-Play</div>
          <div style="font-size:28px;font-weight:700;color:var(--danger-dark);">{red_count}</div>
          <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">score &ge; {RED_CUTOFF}</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px 20px;">
          <div style="font-size:11px;color:var(--ink-faint);text-transform:uppercase;letter-spacing:.08em;font-weight:600;margin-bottom:6px;">Re-Engagement</div>
          <div style="font-size:28px;font-weight:700;color:var(--warn-dark);">{yellow_count}</div>
          <div style="font-size:12px;color:var(--ink-faint);margin-top:2px;">score {INTERVENTION_THRESHOLD}&ndash;{RED_CUTOFF - 1}</div>
        </div>
      </div>

      <div style="font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.1em;color:var(--ink-faint);margin-bottom:12px;">
        Sorted by highest risk first &mdash; {total_at_risk} accounts
      </div>

      {cards_html}
    </div>"""


# ---------------------------------------------------------------------------
# Tab 5: NRR Model
# ---------------------------------------------------------------------------

def _render_nrr_model(df: pd.DataFrame) -> str:
    total_accounts = len(df)
    base_arr_yr    = int(df["contract_value_mo"].sum() * 12)
    retained_arr   = int(base_arr_yr * NRR_GROSS_RETENTION)
    target_arr     = int(base_arr_yr * NRR_TARGET)
    expansion_needed = target_arr - retained_arr

    churning_arr_yr  = int(df[df["risk_tier"] == "Churning"]["contract_value_mo"].sum() * 12)
    projected_arr_conservative = base_arr_yr - churning_arr_yr
    projected_nrr_conservative = round(projected_arr_conservative / base_arr_yr * 100, 1)

    gross_retention_pct = int(NRR_GROSS_RETENTION * 100)

    # Build lever cards HTML
    lever_cards = ""
    for i, lev in enumerate(NRR_LEVERS):
        num = i + 1
        lever_cards += f"""
        <div class="lever-card">
          <div class="lever-header">
            <div class="lever-title">{lev['label']}</div>
            <div class="lever-pct" id="lev{num}-pct" style="color:{lev['color']};">0%</div>
          </div>
          <div class="lever-desc">{lev['desc']}</div>
          <input type="range" id="lev{num}-slider" min="0" max="{lev['max_pct']}" value="0" step="1"
                 oninput="updateNRR()">
          <div class="lever-impact">Impact: <span id="lev{num}-impact" style="font-weight:600;color:var(--brand);">$0</span>/yr expansion</div>
        </div>"""

    # Build JS constants for levers
    lever_js_consts = "\n".join(
        f"  const LEV{i+1}_MO = {lev['mo_value']};"
        for i, lev in enumerate(NRR_LEVERS)
    )
    lever_js_calc = "\n".join(
        f"  const exp{i+1} = PORTFOLIO * (document.getElementById('lev{i+1}-slider').value / 100) * LEV{i+1}_MO * 12;"
        for i in range(len(NRR_LEVERS))
    )
    lever_js_display = "\n".join(
        f"  document.getElementById('lev{i+1}-pct').textContent = Math.round(document.getElementById('lev{i+1}-slider').value) + '%';"
        f"\n  document.getElementById('lev{i+1}-impact').textContent = fmt(exp{i+1});"
        for i in range(len(NRR_LEVERS))
    )
    lever_js_bd = "\n".join(
        f"  document.getElementById('bd-lev{i+1}').textContent = fmt(exp{i+1});"
        for i in range(len(NRR_LEVERS))
    )
    total_exp_js = " + ".join(f"exp{i+1}" for i in range(len(NRR_LEVERS)))

    bd_rows = "\n".join(
        f'<div class="breakdown-row"><span class="breakdown-label" style="color:{lev["color"]};">{lev["bd_label"]}</span><span class="breakdown-val" id="bd-lev{i+1}">$0</span></div>'
        for i, lev in enumerate(NRR_LEVERS)
    )

    return f"""
    <div class="container">
      <div style="margin-bottom:24px;">
        <div style="font-size:24px;font-weight:800;color:var(--ink);letter-spacing:-.01em;">Revenue Forecast</div>
        <div style="font-size:14px;color:var(--ink-muted);margin-top:4px;">Net Revenue Retention (NRR) &mdash; the share of revenue you keep and grow from existing customers. Move the sliders to see what it takes to reach 110%.</div>
      </div>

      <!-- Churn trajectory banner -->
      <div style="background:var(--danger-soft);border:1px solid var(--danger-border);border-radius:12px;padding:16px 20px;margin-bottom:24px;">
        <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--danger-dark);margin-bottom:8px;">Current Trajectory (Conservative)</div>
        <div style="display:flex;gap:32px;flex-wrap:wrap;">
          <div>
            <div style="font-size:12px;color:var(--ink-faint);margin-bottom:2px;">If all Churning accounts leave in 90 days</div>
            <div style="font-size:22px;font-weight:700;color:var(--danger-dark);">&#8722;{_fmt_dollar(churning_arr_yr)}/yr</div>
          </div>
          <div>
            <div style="font-size:12px;color:var(--ink-faint);margin-bottom:2px;">Projected ARR (conservative)</div>
            <div style="font-size:22px;font-weight:700;color:var(--ink);">{_fmt_dollar(projected_arr_conservative)}/yr</div>
          </div>
          <div>
            <div style="font-size:12px;color:var(--ink-faint);margin-bottom:2px;">Projected NRR (no expansion)</div>
            <div style="font-size:22px;font-weight:700;color:var(--danger);">{projected_nrr_conservative}%</div>
          </div>
        </div>
      </div>

      <div class="nrr-layout">

        <!-- Sliders panel -->
        <div class="sliders-panel">
          <div class="assumptions-card">
            <div class="assumptions-title">Portfolio Assumptions (fixed)</div>
            <div class="assumption-row"><span class="al">Accounts</span><span class="av">{total_accounts}</span></div>
            <div class="assumption-row"><span class="al">Total ARR</span><span class="av">{_fmt_dollar(base_arr_yr)}</span></div>
            <div class="assumption-row"><span class="al">Gross retention</span><span class="av">{gross_retention_pct}%</span></div>
            <div class="assumption-row"><span class="al">Retained ARR</span><span class="av">{_fmt_dollar(retained_arr)}</span></div>
            <div class="assumption-row"><span class="al">Target NRR</span><span class="av" style="color:var(--brand);">110%</span></div>
            <div class="assumption-row"><span class="al">Expansion needed for 110%</span><span class="av" style="color:var(--brand);">{_fmt_dollar(expansion_needed)}</span></div>
          </div>
          {lever_cards}
        </div>

        <!-- NRR meter -->
        <div>
          <div class="nrr-card">
            <div class="nrr-label">Blended NRR</div>
            <div class="arc-wrap">
              <svg viewBox="0 0 200 200">
                <path d="M 20 100 A 80 80 0 0 1 180 100" fill="none" stroke="var(--surface-alt)" stroke-width="16" stroke-linecap="round"/>
                <path id="arc-fill" d="M 20 100 A 80 80 0 0 1 180 100" fill="none" stroke="var(--border)"
                      stroke-width="16" stroke-linecap="round" stroke-dasharray="251.2" stroke-dashoffset="251.2"
                      style="transition:stroke-dashoffset .4s ease,stroke .4s ease;"/>
                <line x1="177" y1="86" x2="185" y2="79" stroke="var(--brand)" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </div>
            <div class="nrr-number" id="nrr-display" style="color:var(--ink-faint);">{gross_retention_pct}<span class="nrr-pct">%</span></div>
            <div class="nrr-target-line">Target: <span>110%</span></div>
            <div class="gap-card" id="gap-card" style="background:var(--danger-soft);color:var(--danger-dark);">
              <span id="gap-text">{_fmt_dollar(expansion_needed)} expansion needed to reach 110%</span>
            </div>
            <div class="breakdown">
              <div class="breakdown-row"><span class="breakdown-label">Retained ARR</span><span class="breakdown-val">{_fmt_dollar(retained_arr)}</span></div>
              {bd_rows}
              <div class="breakdown-row total"><span class="breakdown-label">Total ARR (end of year)</span><span class="breakdown-val" id="bd-total">{_fmt_dollar(retained_arr)}</span></div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <script>
    const PORTFOLIO     = {total_accounts};
    const BASE_ARR      = {base_arr_yr};
    const RETAINED_ARR  = {retained_arr};
    const TARGET_NRR    = {NRR_TARGET};
    const TARGET_ARR    = {target_arr};
    const EXPANSION_NEEDED = {expansion_needed};
    {lever_js_consts}

    function fmt(n) {{ return '$' + Math.round(n).toLocaleString(); }}

    function arcOffset(nrr) {{
      const pct = Math.max(0, Math.min(1, (nrr - 0.70) / 0.60));
      return 251.2 * (1 - pct);
    }}

    function arcColor(nrr) {{
      if (nrr >= 1.10) return 'var(--brand)';
      if (nrr >= 0.95) return 'var(--warn)';
      return 'var(--danger)';
    }}

    function updateNRR() {{
      {lever_js_calc}
      const totalExp = {total_exp_js};
      const endARR   = RETAINED_ARR + totalExp;
      const nrr      = endARR / BASE_ARR;

      {lever_js_display}
      {lever_js_bd}

      const nrrPct = Math.round(nrr * 100);
      document.getElementById('nrr-display').innerHTML = nrrPct + '<span class="nrr-pct">%</span>';
      const color = arcColor(nrr);
      document.getElementById('nrr-display').style.color = color;

      const arc = document.getElementById('arc-fill');
      arc.setAttribute('stroke-dashoffset', arcOffset(nrr).toFixed(1));
      arc.setAttribute('stroke', color);

      document.getElementById('bd-total').textContent = fmt(endARR);

      const gapCard = document.getElementById('gap-card');
      const gapText = document.getElementById('gap-text');
      const gap = TARGET_ARR - endARR;
      if (nrr >= TARGET_NRR) {{
        gapCard.style.background = 'var(--brand-soft)';
        gapCard.style.color = 'var(--brand-dark)';
        gapText.textContent = '110% target reached — ' + fmt(endARR - TARGET_ARR) + ' above target';
      }} else {{
        gapCard.style.background = 'var(--danger-soft)';
        gapCard.style.color = 'var(--danger-dark)';
        gapText.textContent = fmt(gap) + ' expansion still needed to reach 110%';
      }}
    }}

    updateNRR();
    </script>"""


# ---------------------------------------------------------------------------
# Main export function
# ---------------------------------------------------------------------------

# Known demo scenarios — powers the nav switcher when the output is one of these.
_DEMO_SCENARIOS = [
    {"file": "scenario_healthy.html",  "label": "Healthy Portfolio", "short": "Healthy"},
    {"file": "scenario_churning.html", "label": "Growing Pains",     "short": "Growth Pains"},
]


def _render_scenario_switch(output_file: str) -> str:
    if output_file not in {s["file"] for s in _DEMO_SCENARIOS}:
        return ""
    pills = ""
    for s in _DEMO_SCENARIOS:
        active = s["file"] == output_file
        pills += (
            f'<a class="scenario-pill{" active" if active else ""}" '
            f'href="{s["file"]}" title="{s["label"]}">{s["short"]}</a>'
        )
    return f'<div class="scenario-switch" role="group" aria-label="Switch demo scenario">{pills}</div>'


def export_dashboard(
    df: pd.DataFrame,
    intervention_items: list,
    activation_benchmarks: dict,
    expansion_pipeline: list,
    path: str,
    snapshot: dict | None = None,
    output_file: str = "dashboard.html",
) -> None:
    today = date.today().strftime("%B %d, %Y")

    tab_overview    = _render_overview(df, expansion_pipeline, snapshot)
    tab_churn       = _render_churn_risk(df)
    tab_activation  = _render_activation(df, activation_benchmarks)
    tab_queue       = _render_intervention_queue(df, intervention_items)
    tab_nrr         = _render_nrr_model(df)
    scenario_switch = _render_scenario_switch(output_file)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{PRODUCT_NAME} &mdash; Customer Health Command Center &mdash; {today}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
  /* Hallmark · macrostructure: Workbench (data console) · theme: custom, tuned to Owner.com brand
   * vibe: "warm operator console, plain-language for non-technical CS teams"
   * paper oklch(97.8% 0.008 75) · accent oklch(48% 0.15 142) forest-green · Plus Jakarta Sans (single-family, weight-paired)
   * diversification axes: paper-band light / display-style rounded-sans / accent-hue chromatic-green (warm, not blue) */
  :root {{
    /* Paper + surface — warm taupe, not cold slate (Owner.com brand) */
    --paper:        #FBF8F5;
    --surface:      #FFFFFF;
    --surface-alt:  #F6EEE5;
    --border:       #E7DFD3;

    /* Ink — warm charcoal, not blue-black slate */
    --ink:          #2C2C2C;
    --ink-soft:     #46403A;
    --ink-muted:    #6E675F;
    --ink-faint:    #9C948A;
    --ink-faint2:   #C5BEB7;

    /* Brand — Owner.com forest green (replaces generic AI blue) */
    --brand:        #088924;
    --brand-dark:   #094413;
    --brand-soft:   #E3F1E3;
    --brand-soft2:  #EFF7EE;
    --brand-border: #C9E4C9;

    /* At-risk — warm ochre, not stock Tailwind amber */
    --warn:         #B8721E;
    --warn-dark:    #7A4A10;
    --warn-soft:    #F7E9D3;
    --warn-soft2:   #FBF3E4;
    --warn-border:  #E3B873;

    /* Churning — Owner.com terracotta-red, not stock rose */
    --danger:       #C7391A;
    --danger-dark:  #8F260F;
    --danger-soft:  #FBE6E1;
    --danger-soft2: #FCEFEC;
    --danger-border:#EBA48F;

    --radius-card: 14px;
    --radius-pill: 999px;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Plus Jakarta Sans', -apple-system, sans-serif; background: var(--paper); color: var(--ink); }}

  /* Top nav */
  .topnav {{
    background: var(--surface); border-bottom: 1px solid var(--border);
    padding: 0 40px; display: flex; align-items: center; height: 64px;
    position: sticky; top: 0; z-index: 100;
  }}
  .logo {{ font-size: 17px; font-weight: 800; color: var(--ink); letter-spacing: -.01em; margin-right: 32px; }}
  .logo span {{ color: var(--brand); }}
  .nav-tab {{
    text-decoration: none; padding: 0 16px; height: 64px;
    display: flex; align-items: center; font-size: 13px; font-weight: 600;
    color: var(--ink-muted); border-bottom: 2px solid transparent; cursor: pointer;
    background: none; border-top: none; border-left: none; border-right: none;
    font-family: inherit; transition: color .15s;
  }}
  .nav-tab:hover {{ color: var(--ink); }}
  .nav-tab:focus-visible {{ outline: 2px solid var(--brand); outline-offset: -2px; }}
  .nav-tab.active {{ color: var(--brand-dark); border-bottom-color: var(--brand); }}
  .nav-date {{ margin-left: auto; font-size: 12px; color: var(--ink-faint); }}

  /* Demo scenario switcher */
  .scenario-switch {{
    display: flex; gap: 2px; background: var(--surface-alt); border: 1px solid var(--border);
    border-radius: var(--radius-pill); padding: 3px; margin-left: 20px;
  }}
  .scenario-pill {{
    text-decoration: none; font-size: 12px; font-weight: 600; color: var(--ink-muted);
    padding: 5px 14px; border-radius: var(--radius-pill); transition: background .15s, color .15s;
  }}
  .scenario-pill:hover {{ color: var(--ink); }}
  .scenario-pill:focus-visible {{ outline: 2px solid var(--brand); outline-offset: 1px; }}
  .scenario-pill.active {{ background: var(--brand); color: var(--surface); }}

  /* Plain-language legend — orients non-technical readers to the tier colors */
  .legend {{
    display: flex; align-items: center; gap: 20px; flex-wrap: wrap;
    background: var(--surface-alt); border: 1px solid var(--border); border-radius: var(--radius-card);
    padding: 10px 18px; margin-bottom: 24px; font-size: 12.5px; color: var(--ink-soft);
  }}
  .legend b {{ color: var(--ink-faint); font-weight: 700; text-transform: uppercase; letter-spacing: .06em; font-size: 10.5px; margin-right: 4px; }}
  .legend .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }}
  .legend .item {{ display: flex; align-items: center; }}

  /* Tab content */
  .tab-pane {{ display: none; padding: 32px 0; }}
  .tab-pane.active {{ display: block; }}

  /* Container */
  .container {{ max-width: 1160px; margin: 0 auto; padding: 0 24px; }}

  /* NRR model specific */
  .nrr-layout {{ display: grid; grid-template-columns: 1fr 1fr; gap: 24px; align-items: start; }}
  .nrr-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 32px; text-align: center; position: sticky; top: 80px; }}
  .nrr-label {{ font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .1em; color: var(--ink-faint); margin-bottom: 12px; }}
  .nrr-number {{ font-size: 72px; font-weight: 300; letter-spacing: -.04em; line-height: 1; transition: color .3s; }}
  .nrr-pct {{ font-size: 36px; font-weight: 300; }}
  .nrr-target-line {{ font-size: 13px; color: var(--ink-faint); margin-top: 8px; }}
  .nrr-target-line span {{ font-weight: 600; }}
  .arc-wrap {{ position: relative; width: 200px; height: 110px; margin: 20px auto 8px; overflow: hidden; }}
  .arc-wrap svg {{ width: 200px; height: 200px; position: absolute; top: 0; left: 0; }}
  .gap-card {{ margin-top: 16px; padding: 12px 16px; border-radius: 8px; font-size: 13px; font-weight: 500; }}
  .breakdown {{ margin-top: 20px; border-top: 1px solid var(--surface-alt); padding-top: 16px; text-align: left; }}
  .breakdown-row {{ display: flex; justify-content: space-between; align-items: center; padding: 6px 0; font-size: 13px; }}
  .breakdown-label {{ color: var(--ink-muted); }}
  .breakdown-val {{ font-weight: 600; color: var(--ink); font-variant-numeric: tabular-nums; }}
  .breakdown-row.total {{ border-top: 1px solid var(--border); margin-top: 4px; padding-top: 10px; font-weight: 600; }}
  .breakdown-row.total .breakdown-label {{ color: var(--ink); }}
  .sliders-panel {{ display: flex; flex-direction: column; gap: 16px; }}
  .assumptions-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }}
  .assumptions-title {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; color: var(--ink-faint); margin-bottom: 12px; }}
  .assumption-row {{ display: flex; justify-content: space-between; font-size: 13px; padding: 4px 0; }}
  .assumption-row .al {{ color: var(--ink-muted); }}
  .assumption-row .av {{ font-weight: 600; color: var(--ink); }}
  .lever-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }}
  .lever-header {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; }}
  .lever-title {{ font-size: 15px; font-weight: 600; color: var(--ink); }}
  .lever-pct {{ font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .lever-desc {{ font-size: 12px; color: var(--ink-faint); margin-bottom: 14px; line-height: 1.5; }}
  .lever-impact {{ font-size: 12px; color: var(--ink-muted); margin-top: 8px; }}

  input[type=range] {{
    -webkit-appearance: none; width: 100%; height: 4px;
    border-radius: 2px; background: var(--border); outline: none; cursor: pointer;
  }}
  input[type=range]::-webkit-slider-thumb {{
    -webkit-appearance: none; width: 18px; height: 18px; border-radius: 50%;
    background: var(--brand); cursor: pointer; border: 2px solid white;
    box-shadow: 0 1px 4px rgba(0,0,0,.2);
  }}
  input[type=range]::-moz-range-thumb {{
    width: 18px; height: 18px; border-radius: 50%;
    background: var(--brand); cursor: pointer; border: 2px solid white;
  }}

  /* Copy toast */
  .copy-toast {{
    position: fixed; bottom: 24px; right: 24px; background: var(--ink); color: white;
    padding: 10px 18px; border-radius: 8px; font-size: 13px; font-weight: 500;
    opacity: 0; transform: translateY(8px); transition: all .2s ease; pointer-events: none;
  }}
  .copy-toast.show {{ opacity: 1; transform: translateY(0); }}
</style>
</head>
<body>

<!-- Top nav -->
<nav class="topnav">
  <div class="logo">{PRODUCT_NAME}<span>.</span></div>
  <button class="nav-tab active" data-tab="overview"   onclick="showTab('overview')">Overview</button>
  <button class="nav-tab"        data-tab="churn"      onclick="showTab('churn')">Churn Risk</button>
  <button class="nav-tab"        data-tab="activation" onclick="showTab('activation')">Activation</button>
  <button class="nav-tab"        data-tab="queue"      onclick="showTab('queue')">Action Queue</button>
  <button class="nav-tab"        data-tab="nrr"        onclick="showTab('nrr')">Revenue Forecast</button>
  {scenario_switch}
  <div class="nav-date">{today}</div>
</nav>

<!-- Tab panes -->
<div id="pane-overview"   class="tab-pane active">{tab_overview}</div>
<div id="pane-churn"      class="tab-pane">{tab_churn}</div>
<div id="pane-activation" class="tab-pane">{tab_activation}</div>
<div id="pane-queue"      class="tab-pane">{tab_queue}</div>
<div id="pane-nrr"        class="tab-pane">{tab_nrr}</div>

<div class="copy-toast" id="toast">Copied to clipboard</div>

<script>
function showTab(id) {{
  document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-tab').forEach(el => el.classList.remove('active'));
  document.getElementById('pane-' + id).classList.add('active');
  document.querySelector('[data-tab="' + id + '"]').classList.add('active');
}}

function setSortChurn(mode) {{
  document.getElementById('churn-view-score').style.display = mode === 'score' ? 'block' : 'none';
  document.getElementById('churn-view-arr').style.display   = mode === 'arr'   ? 'block' : 'none';
  document.getElementById('sort-score-btn').style.background = mode === 'score' ? 'var(--brand)' : 'var(--surface-alt)';
  document.getElementById('sort-score-btn').style.color      = mode === 'score' ? 'white'   : 'var(--ink-muted)';
  document.getElementById('sort-arr-btn').style.background   = mode === 'arr'   ? 'var(--brand)' : 'var(--surface-alt)';
  document.getElementById('sort-arr-btn').style.color        = mode === 'arr'   ? 'white'   : 'var(--ink-muted)';
}}

function copyEmail(btn) {{
  const text = btn.getAttribute('data-text').replace(/\\n/g, '\\n');
  navigator.clipboard.writeText(text).then(() => {{
    const toast = document.getElementById('toast');
    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 2000);
  }});
}}
</script>

</body>
</html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  Dashboard saved -> {path}")
