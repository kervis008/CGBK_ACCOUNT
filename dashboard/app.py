"""Rwanda Macroeconomics Dashboard

Live dashboard displaying key macroeconomic indicators from
the National Institute of Statistics of Rwanda (NISR) and
the National Bank of Rwanda (BNR).

Run with: streamlit run dashboard/app.py
"""

import sys
import os
import logging
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Ensure project root is in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dashboard.data.database import DatabaseManager
from dashboard.scrapers.bnr_scraper import BNRScraper
from dashboard.scrapers.nisr_scraper import NISRScraper
from dashboard.utils.formatters import (
    format_percentage,
    format_number,
    format_billions,
    trend_indicator,
    quarter_label,
    month_label,
)
from dashboard.config import COLORS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Page Config ──────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Rwanda Macroeconomics Dashboard",
    page_icon="🇷🇼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────

st.markdown("""
<style>
    /* Main header */
    .main-header {
        background: linear-gradient(135deg, #00A0DC 0%, #009739 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.8rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        opacity: 0.9;
        font-size: 0.95rem;
    }

    /* KPI cards */
    .kpi-card {
        background: #1E2530;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border-left: 4px solid #00A0DC;
        margin-bottom: 0.5rem;
    }
    .kpi-card.green { border-left-color: #009739; }
    .kpi-card.yellow { border-left-color: #FAD201; }
    .kpi-card.red { border-left-color: #E63946; }

    .kpi-label {
        font-size: 0.85rem;
        color: #8B949E;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.3rem;
    }
    .kpi-value {
        font-size: 2rem;
        font-weight: 700;
        color: #FAFAFA;
        line-height: 1.2;
    }
    .kpi-change {
        font-size: 0.85rem;
        margin-top: 0.3rem;
    }
    .kpi-change.up { color: #2D6A4F; }
    .kpi-change.down { color: #E63946; }
    .kpi-change.neutral { color: #8B949E; }

    /* Source badge */
    .source-badge {
        display: inline-block;
        background: #2D333B;
        color: #8B949E;
        padding: 0.2rem 0.6rem;
        border-radius: 6px;
        font-size: 0.75rem;
        margin-top: 0.3rem;
    }

    /* Section headers */
    .section-header {
        font-size: 1.3rem;
        font-weight: 600;
        color: #FAFAFA;
        margin: 1.5rem 0 0.8rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 2px solid #2D333B;
    }

    /* Data freshness indicator */
    .freshness {
        font-size: 0.8rem;
        color: #8B949E;
        text-align: right;
        padding: 0.5rem 0;
    }
    .freshness .live { color: #2D6A4F; }
    .freshness .stale { color: #E63946; }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    div[data-testid="stMetric"] {
        background-color: #1E2530;
        padding: 1rem;
        border-radius: 10px;
    }
</style>
""", unsafe_allow_html=True)


# ── Initialize Database & Load Data ──────────────────────────────────────

@st.cache_resource
def get_db():
    return DatabaseManager()


def init_data(db):
    """Initialize data by running scrapers if database is empty."""
    gdp_data = db.get_gdp_data()
    if not gdp_data:
        with st.spinner("Loading macroeconomic data..."):
            nisr = NISRScraper(db)
            bnr = BNRScraper(db)
            nisr.scrape_all()
            bnr.scrape_all()


def refresh_data(db):
    """Re-run all scrapers to fetch latest data."""
    nisr = NISRScraper(db)
    bnr = BNRScraper(db)
    nisr_results = nisr.scrape_all()
    bnr_results = bnr.scrape_all()
    return {**nisr_results, **bnr_results}


# ── Chart Helpers ────────────────────────────────────────────────────────

def create_gdp_growth_chart(df):
    """Create GDP growth rate time series chart."""
    df = df.copy()
    df["period"] = df.apply(lambda r: quarter_label(r["year"], r["quarter"]), axis=1)

    fig = go.Figure()

    # Bar chart for growth rate
    colors = [
        COLORS["danger"] if v < 0 else COLORS["secondary"]
        for v in df["growth_rate"]
    ]

    fig.add_trace(go.Bar(
        x=df["period"],
        y=df["growth_rate"],
        marker_color=colors,
        name="GDP Growth Rate",
        text=[f"{v:.1f}%" for v in df["growth_rate"]],
        textposition="outside",
        textfont=dict(size=10),
    ))

    # Add trend line
    fig.add_trace(go.Scatter(
        x=df["period"],
        y=df["growth_rate"],
        mode="lines",
        line=dict(color=COLORS["primary"], width=2, dash="dot"),
        name="Trend",
        showlegend=False,
    ))

    fig.update_layout(
        title=dict(text="Quarterly GDP Growth Rate (Year-on-Year)", font=dict(size=16)),
        xaxis_title="Quarter",
        yaxis_title="Growth Rate (%)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=420,
        margin=dict(l=50, r=20, t=50, b=80),
        xaxis=dict(tickangle=-45, gridcolor="#2D333B"),
        yaxis=dict(gridcolor="#2D333B", zeroline=True, zerolinecolor="#8B949E"),
    )
    return fig


def create_gdp_sector_chart(df):
    """Create GDP sector composition chart for latest quarter."""
    latest = df.iloc[-1]
    sectors = ["Agriculture", "Industry", "Services"]
    shares = [
        latest.get("agriculture_share", 0) or 0,
        latest.get("industry_share", 0) or 0,
        latest.get("services_share", 0) or 0,
    ]
    growth = [
        latest.get("agriculture_growth", 0) or 0,
        latest.get("industry_growth", 0) or 0,
        latest.get("services_growth", 0) or 0,
    ]

    fig = make_subplots(
        rows=1, cols=2,
        specs=[[{"type": "pie"}, {"type": "bar"}]],
        subplot_titles=(
            f"GDP Composition ({latest['quarter']} {latest['year']})",
            f"Sector Growth Rates ({latest['quarter']} {latest['year']})",
        ),
    )

    # Pie chart for composition
    fig.add_trace(go.Pie(
        labels=sectors,
        values=shares,
        hole=0.45,
        marker=dict(colors=[COLORS["secondary"], COLORS["primary"], COLORS["accent"]]),
        textinfo="label+percent",
        textfont=dict(size=12),
    ), row=1, col=1)

    # Bar chart for sector growth
    fig.add_trace(go.Bar(
        x=sectors,
        y=growth,
        marker_color=[COLORS["secondary"], COLORS["primary"], COLORS["accent"]],
        text=[f"{v:.0f}%" for v in growth],
        textposition="outside",
    ), row=1, col=2)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=380,
        showlegend=False,
        margin=dict(l=40, r=20, t=50, b=40),
    )
    fig.update_yaxes(gridcolor="#2D333B", row=1, col=2)
    return fig


def create_inflation_chart(df):
    """Create inflation time series chart."""
    df = df.copy()
    df["period"] = df.apply(lambda r: month_label(r["year"], r["month"]), axis=1)

    fig = go.Figure()

    # Annual inflation line
    fig.add_trace(go.Scatter(
        x=df["period"],
        y=df["annual_rate"],
        mode="lines+markers",
        name="Annual Inflation (Y-o-Y)",
        line=dict(color=COLORS["danger"], width=2.5),
        marker=dict(size=5),
    ))

    # Monthly inflation as bars
    if "monthly_rate" in df.columns and df["monthly_rate"].notna().any():
        fig.add_trace(go.Bar(
            x=df["period"],
            y=df["monthly_rate"],
            name="Monthly Change",
            marker_color=COLORS["primary"],
            opacity=0.5,
        ))

    # Food inflation line
    if "food_annual" in df.columns and df["food_annual"].notna().any():
        fig.add_trace(go.Scatter(
            x=df["period"],
            y=df["food_annual"],
            mode="lines",
            name="Food Inflation (Y-o-Y)",
            line=dict(color=COLORS["accent"], width=1.5, dash="dash"),
        ))

    # BNR target band
    fig.add_hline(y=8, line_dash="dot", line_color="#8B949E",
                  annotation_text="BNR Upper Target (8%)")
    fig.add_hline(y=2, line_dash="dot", line_color="#8B949E",
                  annotation_text="BNR Lower Target (2%)")
    fig.add_hline(y=5, line_dash="dot", line_color=COLORS["secondary"],
                  annotation_text="BNR Medium-term Target (5%)")

    fig.update_layout(
        title=dict(text="Consumer Price Index - Inflation Trends", font=dict(size=16)),
        xaxis_title="Month",
        yaxis_title="Rate (%)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=450,
        margin=dict(l=50, r=20, t=50, b=80),
        xaxis=dict(tickangle=-45, gridcolor="#2D333B"),
        yaxis=dict(gridcolor="#2D333B"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def create_interest_rate_chart(df):
    """Create interest rates time series chart."""
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df["date"],
        y=df["key_repo_rate"],
        mode="lines+markers",
        name="Key Repo Rate (CBR)",
        line=dict(color=COLORS["primary"], width=3),
        marker=dict(size=8, symbol="circle"),
        fill="tozeroy",
        fillcolor="rgba(0, 160, 220, 0.1)",
    ))

    if "lending_rate" in df.columns and df["lending_rate"].notna().any():
        fig.add_trace(go.Scatter(
            x=df["date"],
            y=df["lending_rate"],
            mode="lines+markers",
            name="Average Lending Rate",
            line=dict(color=COLORS["accent"], width=2),
            marker=dict(size=6),
        ))

    fig.update_layout(
        title=dict(text="BNR Interest Rates - Monetary Policy Timeline", font=dict(size=16)),
        xaxis_title="Date",
        yaxis_title="Rate (%)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=420,
        margin=dict(l=50, r=20, t=50, b=60),
        xaxis=dict(gridcolor="#2D333B"),
        yaxis=dict(gridcolor="#2D333B", range=[0, max(df["lending_rate"].max() or 20, 20) + 2]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def create_employment_chart(df):
    """Create employment indicators chart."""
    df = df.copy()
    df["period"] = df.apply(lambda r: quarter_label(r["year"], r["quarter"]), axis=1)

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=("Unemployment Rate Trends", "Labour Force Participation Rate"),
        vertical_spacing=0.15,
    )

    # Unemployment rate
    fig.add_trace(go.Scatter(
        x=df["period"],
        y=df["unemployment_rate"],
        mode="lines+markers",
        name="Overall Unemployment",
        line=dict(color=COLORS["danger"], width=2.5),
        marker=dict(size=6),
    ), row=1, col=1)

    # Gender breakdown
    if df["female_unemployment"].notna().any():
        fig.add_trace(go.Scatter(
            x=df["period"],
            y=df["female_unemployment"],
            mode="lines",
            name="Female Unemployment",
            line=dict(color="#FF6B9D", width=1.5, dash="dash"),
        ), row=1, col=1)

    if df["male_unemployment"].notna().any():
        fig.add_trace(go.Scatter(
            x=df["period"],
            y=df["male_unemployment"],
            mode="lines",
            name="Male Unemployment",
            line=dict(color=COLORS["primary"], width=1.5, dash="dash"),
        ), row=1, col=1)

    # Labour force participation
    if df["labour_force_participation"].notna().any():
        fig.add_trace(go.Scatter(
            x=df["period"],
            y=df["labour_force_participation"],
            mode="lines+markers",
            name="LFP Rate",
            line=dict(color=COLORS["secondary"], width=2.5),
            marker=dict(size=6),
            fill="tozeroy",
            fillcolor="rgba(0, 151, 57, 0.1)",
        ), row=2, col=1)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=650,
        margin=dict(l=50, r=20, t=40, b=80),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(tickangle=-45, gridcolor="#2D333B")
    fig.update_yaxes(gridcolor="#2D333B")
    return fig


def create_employment_composition_chart(df):
    """Create employment composition chart for latest quarter."""
    latest = df.iloc[-1]
    employed = latest.get("employed", 0) or 0
    unemployed = latest.get("unemployed", 0) or 0
    out_lf = latest.get("out_of_labour_force", 0) or 0

    fig = go.Figure(go.Pie(
        labels=["Employed", "Unemployed", "Out of Labour Force"],
        values=[employed, unemployed, out_lf],
        hole=0.5,
        marker=dict(colors=[COLORS["secondary"], COLORS["danger"], "#8B949E"]),
        textinfo="label+percent",
        textfont=dict(size=12),
    ))

    fig.update_layout(
        title=dict(
            text=f"Working Age Population ({latest['quarter']} {latest['year']})",
            font=dict(size=14),
        ),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=350,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig


# ── KPI Card Helper ──────────────────────────────────────────────────────

def render_kpi(label, value, change_text="", color_class="", source=""):
    """Render a styled KPI card."""
    change_class = ""
    if "▲" in change_text:
        change_class = "up"
    elif "▼" in change_text:
        change_class = "down"
    else:
        change_class = "neutral"

    st.markdown(f"""
    <div class="kpi-card {color_class}">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-change {change_class}">{change_text}</div>
        {f'<span class="source-badge">{source}</span>' if source else ''}
    </div>
    """, unsafe_allow_html=True)


# ── Main App ─────────────────────────────────────────────────────────────

def main():
    db = get_db()
    init_data(db)

    # ── Header ───────────────────────────────────────────────────────
    st.markdown("""
    <div class="main-header">
        <h1>🇷🇼 Rwanda Macroeconomics Dashboard</h1>
        <p>Live indicators from the National Institute of Statistics (NISR)
           and the National Bank of Rwanda (BNR)</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Sidebar ──────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("### Dashboard Controls")

        if st.button("🔄 Refresh Data", use_container_width=True, type="primary"):
            with st.spinner("Fetching latest data from NISR & BNR..."):
                results = refresh_data(db)
            live_count = sum(1 for v in results.values() if v)
            if live_count > 0:
                st.success(f"Updated {live_count} indicator(s) with live data")
            else:
                st.info("No new data found. Using latest cached data.")
            st.rerun()

        st.markdown("---")
        st.markdown("### Data Sources")
        st.markdown("""
        - **NISR**: [statistics.gov.rw](https://www.statistics.gov.rw)
          - GDP (Quarterly)
          - CPI / Inflation (Monthly)
          - Labour Force Survey (Quarterly)
        - **BNR**: [bnr.rw](https://www.bnr.rw)
          - Key Repo Rate (MPC Decisions)
          - Lending Rates
        """)

        st.markdown("---")
        st.markdown("### Auto-Refresh")
        auto_refresh = st.toggle("Enable auto-refresh", value=False)
        if auto_refresh:
            refresh_interval = st.selectbox(
                "Refresh interval",
                options=[30, 60, 300, 600],
                format_func=lambda x: f"{x} seconds" if x < 60 else f"{x // 60} minutes",
                index=2,
            )
            st.markdown(f"*Dashboard will reload every {refresh_interval}s*")
            import time
            time.sleep(refresh_interval)
            st.rerun()

        # Scrape history
        st.markdown("---")
        st.markdown("### Update History")
        history = db.get_scrape_history(limit=5)
        if history:
            for entry in history:
                status_icon = "✅" if entry["status"] == "success" else "📊"
                st.markdown(
                    f"{status_icon} **{entry['source']}** - {entry['indicator']}  \n"
                    f"<small>{entry['timestamp']}</small>",
                    unsafe_allow_html=True,
                )
        else:
            st.markdown("*No update history yet*")

    # ── Load Data ────────────────────────────────────────────────────
    gdp_data = db.get_gdp_data()
    inflation_data = db.get_inflation_data()
    interest_data = db.get_interest_rate_data()
    employment_data = db.get_employment_data()

    gdp_df = pd.DataFrame(gdp_data) if gdp_data else pd.DataFrame()
    inflation_df = pd.DataFrame(inflation_data) if inflation_data else pd.DataFrame()
    interest_df = pd.DataFrame(interest_data) if interest_data else pd.DataFrame()
    employment_df = pd.DataFrame(employment_data) if employment_data else pd.DataFrame()

    # ── Top KPI Row ──────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if not gdp_df.empty:
            latest_gdp = gdp_df.iloc[-1]
            prev_gdp = gdp_df.iloc[-2] if len(gdp_df) > 1 else None
            arrow, _ = trend_indicator(
                latest_gdp["growth_rate"],
                prev_gdp["growth_rate"] if prev_gdp is not None else None,
            )
            change_val = (
                latest_gdp["growth_rate"] - prev_gdp["growth_rate"]
                if prev_gdp is not None
                else 0
            )
            change_txt = f"{arrow} {change_val:+.1f}pp from {prev_gdp['quarter'] if prev_gdp is not None else 'N/A'}"
            render_kpi(
                f"GDP Growth ({latest_gdp['quarter']} {latest_gdp['year']})",
                format_percentage(latest_gdp["growth_rate"]),
                change_txt,
                "green",
                "NISR",
            )

    with col2:
        if not inflation_df.empty:
            latest_inf = inflation_df.iloc[-1]
            prev_inf = inflation_df.iloc[-2] if len(inflation_df) > 1 else None
            arrow, _ = trend_indicator(
                latest_inf["annual_rate"],
                prev_inf["annual_rate"] if prev_inf is not None else None,
            )
            change_val = (
                latest_inf["annual_rate"] - prev_inf["annual_rate"]
                if prev_inf is not None
                else 0
            )
            render_kpi(
                f"Inflation ({month_label(latest_inf['year'], latest_inf['month'])})",
                format_percentage(latest_inf["annual_rate"]),
                f"{arrow} {change_val:+.1f}pp from prev month",
                "yellow" if latest_inf["annual_rate"] > 5 else "",
                "NISR",
            )

    with col3:
        if not interest_df.empty:
            latest_ir = interest_df.iloc[-1]
            prev_ir = interest_df.iloc[-2] if len(interest_df) > 1 else None
            arrow, _ = trend_indicator(
                latest_ir["key_repo_rate"],
                prev_ir["key_repo_rate"] if prev_ir is not None else None,
            )
            change_val = (
                latest_ir["key_repo_rate"] - prev_ir["key_repo_rate"]
                if prev_ir is not None
                else 0
            )
            render_kpi(
                "Key Repo Rate (CBR)",
                format_percentage(latest_ir["key_repo_rate"]),
                f"{arrow} {change_val:+.2f}pp from prev MPC",
                "",
                "BNR",
            )

    with col4:
        if not employment_df.empty:
            latest_emp = employment_df.iloc[-1]
            prev_emp = employment_df.iloc[-2] if len(employment_df) > 1 else None
            arrow, _ = trend_indicator(
                latest_emp["unemployment_rate"],
                prev_emp["unemployment_rate"] if prev_emp is not None else None,
            )
            # For unemployment, down is good
            change_val = (
                latest_emp["unemployment_rate"] - prev_emp["unemployment_rate"]
                if prev_emp is not None
                else 0
            )
            color = "green" if change_val <= 0 else "red"
            render_kpi(
                f"Unemployment ({latest_emp['quarter']} {latest_emp['year']})",
                format_percentage(latest_emp["unemployment_rate"]),
                f"{arrow} {change_val:+.1f}pp from prev quarter",
                color,
                "NISR",
            )

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Tab Layout ───────────────────────────────────────────────────
    tab_gdp, tab_inflation, tab_rates, tab_employment, tab_data = st.tabs([
        "📊 GDP",
        "📈 Inflation",
        "🏦 Interest Rates",
        "👥 Employment",
        "📋 Data Tables",
    ])

    # ── GDP Tab ──────────────────────────────────────────────────────
    with tab_gdp:
        st.markdown('<div class="section-header">Gross Domestic Product (GDP)</div>',
                    unsafe_allow_html=True)

        if not gdp_df.empty:
            # GDP Growth Chart
            st.plotly_chart(create_gdp_growth_chart(gdp_df), use_container_width=True)

            # Sector breakdown
            st.plotly_chart(create_gdp_sector_chart(gdp_df), use_container_width=True)

            # Additional GDP metrics
            col1, col2, col3 = st.columns(3)
            latest = gdp_df.iloc[-1]

            with col1:
                gdp_cp = latest.get("gdp_current_prices")
                if gdp_cp:
                    st.metric(
                        "GDP at Current Prices",
                        format_billions(gdp_cp),
                        help="GDP at current market prices in billions of Rwandan Francs",
                    )

            with col2:
                st.metric(
                    "Agriculture Growth",
                    format_percentage(latest.get("agriculture_growth")),
                )

            with col3:
                st.metric(
                    "Industry Growth",
                    format_percentage(latest.get("industry_growth")),
                )

            # Year filter for detailed view
            years = sorted(gdp_df["year"].unique(), reverse=True)
            selected_year = st.selectbox("Filter by year:", years, key="gdp_year")
            year_df = gdp_df[gdp_df["year"] == selected_year]
            if not year_df.empty:
                st.dataframe(
                    year_df[["year", "quarter", "growth_rate", "agriculture_growth",
                             "industry_growth", "services_growth", "agriculture_share",
                             "industry_share", "services_share"]].rename(columns={
                        "growth_rate": "GDP Growth (%)",
                        "agriculture_growth": "Agri Growth (%)",
                        "industry_growth": "Ind Growth (%)",
                        "services_growth": "Svc Growth (%)",
                        "agriculture_share": "Agri Share (%)",
                        "industry_share": "Ind Share (%)",
                        "services_share": "Svc Share (%)",
                    }),
                    use_container_width=True,
                    hide_index=True,
                )
        else:
            st.warning("No GDP data available. Click 'Refresh Data' in the sidebar.")

    # ── Inflation Tab ────────────────────────────────────────────────
    with tab_inflation:
        st.markdown('<div class="section-header">Consumer Price Index (CPI) & Inflation</div>',
                    unsafe_allow_html=True)

        if not inflation_df.empty:
            # Filter options
            col1, col2 = st.columns([3, 1])
            with col2:
                inf_years = sorted(inflation_df["year"].unique(), reverse=True)
                selected_inf_year = st.selectbox(
                    "Show from year:", inf_years, key="inf_year"
                )

            filtered_inf = inflation_df[inflation_df["year"] >= selected_inf_year]

            st.plotly_chart(create_inflation_chart(filtered_inf), use_container_width=True)

            # Key inflation metrics
            latest_inf = inflation_df.iloc[-1]
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    "Annual Inflation",
                    format_percentage(latest_inf.get("annual_rate")),
                    help="Year-on-year change in CPI",
                )
            with col2:
                st.metric(
                    "Monthly Change",
                    format_percentage(latest_inf.get("monthly_rate")),
                    help="Month-on-month change in CPI",
                )
            with col3:
                st.metric(
                    "Annual Average",
                    format_percentage(latest_inf.get("annual_average")),
                    help="12-month rolling average inflation",
                )
            with col4:
                st.metric(
                    "Food Inflation",
                    format_percentage(latest_inf.get("food_annual")),
                    help="Year-on-year food price inflation",
                )

            # BNR target context
            st.info(
                "**BNR Inflation Target:** 2% - 8% band | "
                "**Medium-term target:** 5% | "
                f"**Current:** {format_percentage(latest_inf.get('annual_rate'))}"
            )
        else:
            st.warning("No inflation data available. Click 'Refresh Data' in the sidebar.")

    # ── Interest Rates Tab ───────────────────────────────────────────
    with tab_rates:
        st.markdown('<div class="section-header">Interest Rates & Monetary Policy</div>',
                    unsafe_allow_html=True)

        if not interest_df.empty:
            st.plotly_chart(create_interest_rate_chart(interest_df), use_container_width=True)

            # Key rate metrics
            latest_ir = interest_df.iloc[-1]
            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric(
                    "Key Repo Rate (CBR)",
                    format_percentage(latest_ir.get("key_repo_rate")),
                    help="BNR Central Bank Rate set by the Monetary Policy Committee",
                )
            with col2:
                st.metric(
                    "Average Lending Rate",
                    format_percentage(latest_ir.get("lending_rate")),
                    help="Average commercial bank lending rate",
                )
            with col3:
                # Calculate spread
                repo = latest_ir.get("key_repo_rate") or 0
                lending = latest_ir.get("lending_rate") or 0
                spread = lending - repo if repo and lending else None
                st.metric(
                    "Lending Spread",
                    format_percentage(spread),
                    help="Difference between lending rate and key repo rate",
                )

            # MPC decision history
            st.markdown("#### Monetary Policy Committee (MPC) Decision History")
            st.dataframe(
                interest_df[["date", "key_repo_rate", "lending_rate"]].rename(columns={
                    "date": "MPC Date",
                    "key_repo_rate": "Key Repo Rate (%)",
                    "lending_rate": "Lending Rate (%)",
                }).iloc[::-1],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.warning("No interest rate data available. Click 'Refresh Data' in the sidebar.")

    # ── Employment Tab ───────────────────────────────────────────────
    with tab_employment:
        st.markdown('<div class="section-header">Employment & Labour Market</div>',
                    unsafe_allow_html=True)

        if not employment_df.empty:
            col1, col2 = st.columns([2, 1])

            with col1:
                st.plotly_chart(
                    create_employment_chart(employment_df),
                    use_container_width=True,
                )

            with col2:
                st.plotly_chart(
                    create_employment_composition_chart(employment_df),
                    use_container_width=True,
                )

            # Key employment metrics
            latest_emp = employment_df.iloc[-1]
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                wap = latest_emp.get("working_age_population")
                st.metric(
                    "Working Age Population",
                    f"{wap:.1f}M" if wap else "N/A",
                    help="Population aged 16 years and above (millions)",
                )
            with col2:
                emp = latest_emp.get("employed")
                st.metric(
                    "Employed",
                    f"{emp:.1f}M" if emp else "N/A",
                    help="Number of employed persons (millions)",
                )
            with col3:
                lfp = latest_emp.get("labour_force_participation")
                st.metric(
                    "Labour Force Participation",
                    format_percentage(lfp),
                    help="Percentage of working age population in the labour force",
                )
            with col4:
                underutil = latest_emp.get("underutilization_rate")
                st.metric(
                    "Labour Underutilization",
                    format_percentage(underutil),
                    help="Combined rate of unemployment, underemployment, and potential labour force",
                )

            # Gender gap analysis
            st.markdown("#### Gender Unemployment Gap")
            gender_df = employment_df[
                employment_df["female_unemployment"].notna()
                & employment_df["male_unemployment"].notna()
            ].copy()
            if not gender_df.empty:
                gender_df["period"] = gender_df.apply(
                    lambda r: quarter_label(r["year"], r["quarter"]), axis=1
                )
                gender_df["gap"] = gender_df["female_unemployment"] - gender_df["male_unemployment"]

                fig = go.Figure()
                fig.add_trace(go.Bar(
                    x=gender_df["period"],
                    y=gender_df["gap"],
                    marker_color=[COLORS["danger"] if g > 3 else COLORS["accent"] for g in gender_df["gap"]],
                    text=[f"{g:.1f}pp" for g in gender_df["gap"]],
                    textposition="outside",
                ))
                fig.update_layout(
                    title="Gender Unemployment Gap (Female - Male, percentage points)",
                    template="plotly_dark",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    height=300,
                    xaxis=dict(tickangle=-45, gridcolor="#2D333B"),
                    yaxis=dict(gridcolor="#2D333B", title="Gap (pp)"),
                    margin=dict(l=50, r=20, t=50, b=80),
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No employment data available. Click 'Refresh Data' in the sidebar.")

    # ── Data Tables Tab ──────────────────────────────────────────────
    with tab_data:
        st.markdown('<div class="section-header">Raw Data Tables</div>',
                    unsafe_allow_html=True)

        st.markdown("Download the underlying data for your own analysis.")

        data_choice = st.selectbox(
            "Select dataset:",
            ["GDP", "Inflation / CPI", "Interest Rates", "Employment"],
        )

        if data_choice == "GDP" and not gdp_df.empty:
            st.dataframe(gdp_df, use_container_width=True, hide_index=True)
            csv = gdp_df.to_csv(index=False)
            st.download_button("Download GDP Data (CSV)", csv, "rwanda_gdp.csv", "text/csv")

        elif data_choice == "Inflation / CPI" and not inflation_df.empty:
            st.dataframe(inflation_df, use_container_width=True, hide_index=True)
            csv = inflation_df.to_csv(index=False)
            st.download_button("Download Inflation Data (CSV)", csv, "rwanda_inflation.csv", "text/csv")

        elif data_choice == "Interest Rates" and not interest_df.empty:
            st.dataframe(interest_df, use_container_width=True, hide_index=True)
            csv = interest_df.to_csv(index=False)
            st.download_button("Download Interest Rate Data (CSV)", csv, "rwanda_interest_rates.csv", "text/csv")

        elif data_choice == "Employment" and not employment_df.empty:
            st.dataframe(employment_df, use_container_width=True, hide_index=True)
            csv = employment_df.to_csv(index=False)
            st.download_button("Download Employment Data (CSV)", csv, "rwanda_employment.csv", "text/csv")

    # ── Footer ───────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown(
        '<div class="freshness">'
        f'Last dashboard load: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | '
        'Data sources: <a href="https://www.statistics.gov.rw" target="_blank">NISR</a> &amp; '
        '<a href="https://www.bnr.rw" target="_blank">BNR</a> | '
        'Data is refreshed automatically when new publications are detected'
        '</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
