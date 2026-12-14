"""BrowseBack Streamlit interface for local browser-history review."""

from html import escape
from io import BytesIO
from pathlib import Path
import tempfile

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.data_analyzer import (
    build_activity_summary,
    build_daily_summary,
    build_heatmap_summary,
    build_hourly_summary,
)
from modules.keyword_detector import count_keyword_matches, find_keyword_matches
from modules.history_loader import load_chromium_history, load_history_csv
from modules.report_generator import export_findings_csv, export_findings_json
from modules.url_analyzer import (
    add_domain_column,
    build_domain_counts,
    extract_search_terms,
)

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLE_HISTORY = PROJECT_ROOT / "sample_data" / "sample_history.csv"
STYLESHEET = PROJECT_ROOT / "assets" / "style.css"
DEFAULT_KEYWORDS = ("case", "forensics", "privacy", "search")

NAV_ITEMS = {
    "⌂  Dashboard": "dashboard",
    "⇧  Import Evidence": "import",
    "◷  Browser History": "history",
    "⌕  Keyword Investigation": "keywords",
    "◒  Activity Timeline": "timeline",
    "◉  Domain Analysis": "domains",
    "▣  Forensic Report": "report",
    "⚙  Settings": "settings",
}


def load_styles() -> None:
    """Load the shared application stylesheet from the local assets folder."""
    st.markdown(f"<style>{STYLESHEET.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_data
def load_sample_history() -> pd.DataFrame:
    """Load and normalize the bundled synthetic history dataset."""
    frame = load_history_csv(SAMPLE_HISTORY)
    frame = add_domain_column(frame)
    frame["search_terms"] = frame["url"].map(
        lambda url: ", ".join(extract_search_terms(url))
    )
    frame["matched_keywords"] = frame.apply(
        lambda row: find_keyword_matches(row, DEFAULT_KEYWORDS), axis=1
    )
    return frame.sort_values("visit_timestamp", ascending=False).reset_index(drop=True)


def current_keywords() -> tuple[str, ...]:
    """Return investigator keywords saved in the current Streamlit session."""
    keywords = st.session_state.get("investigation_keywords", DEFAULT_KEYWORDS)
    return tuple(keyword for keyword in keywords if keyword)


def render_brand() -> None:
    """Render the compact BrowseBack sidebar brand block."""
    st.sidebar.markdown(
        """
        <div class="brand-lockup">
          <div class="brand-mark">B</div>
          <div><div class="brand-name">BrowseBack</div>
          <div class="brand-caption">FORENSICS SUITE</div></div>
        </div>
        <div class="sidebar-rule"></div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> str:
    """Render sidebar navigation and return the active view identifier."""
    render_brand()
    st.sidebar.markdown('<div class="nav-label">INVESTIGATION WORKSPACE</div>', unsafe_allow_html=True)
    active_label = st.sidebar.radio(
        "Navigation", list(NAV_ITEMS), label_visibility="collapsed", key="browseback_navigation"
    )
    st.sidebar.markdown("<div class='sidebar-spacer'></div>", unsafe_allow_html=True)
    st.sidebar.markdown(
        "<div class='evidence-status'><span class='status-dot'></span> Evidence vault<br>"
        "<span class='status-muted'>Local session · read-only</span></div>",
        unsafe_allow_html=True,
    )
    return NAV_ITEMS[active_label]


def render_header(view_title: str = "Investigation Dashboard") -> None:
    """Render the global page header and investigation status."""
    source_name = escape(st.session_state.get("evidence_name", "Synthetic sample"))
    evidence_label = "SYNTHETIC DEMO DATA" if source_name == "Synthetic sample" else "LOCAL EVIDENCE"
    st.markdown(
        f"""
        <div class="page-header">
          <div>
            <div class="eyebrow">BROWSEBACK / {view_title.upper()}</div>
            <h1>Browser Forensics Investigation Tool</h1>
            <p class="header-subtitle">A focused workspace for browser history triage and evidence review.</p>
          </div>
          <div class="header-status"><span class="status-dot"></span><span>Investigation active</span>
            <small>{evidence_label}</small></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def stat_card(label: str, value: str, detail: str, icon: str, accent: str = "blue") -> None:
    """Render a single dashboard statistic card."""
    st.markdown(
        f"""
        <div class="stat-card accent-{accent}">
          <div class="stat-top"><span class="stat-icon">{icon}</span><span class="stat-label">{label}</span></div>
          <div class="stat-value">{value}</div>
          <div class="stat-detail">{detail}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def chart_layout(fig: go.Figure, height: int = 290) -> go.Figure:
    """Apply the BrowseBack dark chart theme to a Plotly figure."""
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, sans-serif", "color": "#8e9bb3", "size": 11},
        margin={"l": 12, "r": 12, "t": 14, "b": 12},
        hoverlabel={"bgcolor": "#15243b", "font": {"color": "#f4f7fb"}},
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(143, 164, 195, .10)", zeroline=False, showline=False)
    fig.update_yaxes(showgrid=False, zeroline=False, showline=False)
    return fig


def dashboard(frame: pd.DataFrame) -> None:
    """Render the primary dashboard view."""
    summary = build_activity_summary(frame)
    keyword_frame = frame.copy()
    keyword_frame["matched_keywords"] = keyword_frame.apply(
        lambda row: find_keyword_matches(row, current_keywords()), axis=1
    )
    keyword_total = count_keyword_matches(keyword_frame)
    stats = st.columns(4, gap="medium")
    with stats[0]:
        stat_card("TOTAL VISITS", f"{summary['total_visits']:,}", "Across loaded evidence", "↗", "blue")
    with stats[1]:
        stat_card("UNIQUE DOMAINS", f"{summary['unique_domains']:,}", "Distinct hostnames observed", "◎", "violet")
    with stats[2]:
        stat_card("KEYWORD MATCHES", f"{keyword_total:,}", "Configured investigator terms", "⌕", "amber")
    with stats[3]:
        stat_card("VISIT DAYS", f"{frame['visit_timestamp'].dt.date.nunique():,}", "Days represented in evidence", "▤", "green")

    st.markdown(
        '<div class="section-heading"><div><h2>Activity overview</h2><p>Observed visits across the loaded evidence window.</p></div><span class="section-chip">UTC · READ ONLY</span></div>',
        unsafe_allow_html=True,
    )
    left, right = st.columns([1.35, 1], gap="medium")
    with left:
        st.markdown('<div class="panel-title">Browsing activity timeline <span>DAILY VOLUME</span></div>', unsafe_allow_html=True)
        daily = build_daily_summary(frame)
        fig = px.area(daily, x="day", y="visits", markers=True)
        fig.update_traces(line_color="#2f8cff", fillcolor="rgba(47,140,255,.16)", marker_color="#61b0ff", marker_line_color="#0e1a2d", marker_line_width=2)
        st.plotly_chart(chart_layout(fig, 280), width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown('<div class="panel-title">Top visited domains <span>TOP 7</span></div>', unsafe_allow_html=True)
        domains = frame["domain"].value_counts().head(7).sort_values().reset_index()
        domains.columns = ["domain", "visits"]
        fig = px.bar(domains, x="visits", y="domain", orientation="h", text="visits")
        fig.update_traces(marker_color="#377dff", textposition="outside", textfont_color="#9aabc4")
        fig.update_xaxes(showticklabels=False)
        st.plotly_chart(chart_layout(fig, 280), width="stretch", config={"displayModeBar": False})

    left, right = st.columns([1, 1.35], gap="medium")
    with left:
        st.markdown('<div class="panel-title">Hourly activity <span>VISITS BY UTC HOUR</span></div>', unsafe_allow_html=True)
        hourly = build_hourly_summary(frame)
        fig = px.bar(hourly, x="hour", y="visits")
        fig.update_traces(marker_color="#26c6a0", marker_line_width=0)
        fig.update_xaxes(dtick=2, title=None)
        fig.update_yaxes(title=None)
        st.plotly_chart(chart_layout(fig, 250), width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown('<div class="panel-title">Recent browsing activity <span>LAST 8 EVENTS</span></div>', unsafe_allow_html=True)
        recent = frame[["visit_timestamp", "page_title", "domain", "url"]].head(8).copy()
        recent["visit_timestamp"] = recent["visit_timestamp"].dt.strftime("%b %d, %Y · %H:%M")
        recent.columns = ["Timestamp", "Page title", "Domain", "URL"]
        st.dataframe(recent, hide_index=True, width="stretch", height=250, column_config={
            "URL": st.column_config.TextColumn("URL", width="small"),
            "Page title": st.column_config.TextColumn("Page title", width="medium"),
        })

    st.markdown(
        f'<div class="synthetic-note"><span>ⓘ</span><div><strong>Evidence source: {escape(st.session_state.get("evidence_name", "Synthetic sample"))}</strong><br>Analysis is limited to the currently loaded local file. Keyword matches are triage results only and do not establish intent.</div></div>',
        unsafe_allow_html=True,
    )


def import_view() -> pd.DataFrame:
    """Load a user CSV or Chromium database without modifying its source."""
    render_header("Import Evidence")
    st.markdown(
        '<div class="section-heading"><div><h2>Evidence source</h2>'
        '<p>Load a local CSV export or Chromium history database. The source file is never modified.</p></div></div>',
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader(
        "Choose browser-history file",
        type=["csv", "db", "sqlite", "sqlite3"],
        help="CSV requires url, page_title (or title), and visit_timestamp (or timestamp).",
    )
    if uploaded is not None:
        try:
            extension = Path(uploaded.name).suffix.casefold()
            if extension == ".csv":
                frame = load_history_csv(BytesIO(uploaded.getvalue()))
            else:
                temporary_path: Path | None = None
                try:
                    with tempfile.NamedTemporaryFile(
                        suffix=extension, delete=False
                    ) as temporary:
                        temporary.write(uploaded.getvalue())
                        temporary_path = Path(temporary.name)
                    frame = load_chromium_history(temporary_path)
                finally:
                    if temporary_path is not None:
                        temporary_path.unlink(missing_ok=True)
            frame = add_domain_column(frame)
            frame["search_terms"] = frame["url"].map(
                lambda url: ", ".join(extract_search_terms(url))
            )
            frame["matched_keywords"] = frame.apply(
                lambda row: find_keyword_matches(row, current_keywords()), axis=1
            )
            st.session_state["evidence_frame"] = frame
            st.session_state["evidence_name"] = uploaded.name
            st.success(f"Loaded {len(frame):,} validated visits from {uploaded.name}")
        except (OSError, ValueError) as exc:
            st.error(str(exc))
    return st.session_state["evidence_frame"]


def history_view(frame: pd.DataFrame) -> None:
    render_header("Browser History")
    search = st.text_input("Search title or URL", key="history_search")
    start_col, end_col = st.columns(2)
    start = start_col.date_input("From", frame["visit_timestamp"].min().date())
    end = end_col.date_input("To", frame["visit_timestamp"].max().date())
    if start > end:
        st.error("The start date must be on or before the end date.")
        return
    filtered = frame.copy()
    if search:
        needle = search.casefold()
        filtered = filtered[
            filtered["page_title"].fillna("").str.casefold().str.contains(needle, regex=False)
            | filtered["url"].fillna("").str.casefold().str.contains(needle, regex=False)
        ]
    filtered = filtered[
        (filtered["visit_timestamp"].dt.date >= start)
        & (filtered["visit_timestamp"].dt.date <= end)
    ].copy()
    filtered["Timestamp"] = filtered["visit_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    st.caption(f"{len(filtered):,} matching records")
    st.dataframe(
        filtered[
            ["Timestamp", "page_title", "domain", "search_terms", "url"]
        ].rename(
            columns={
                "page_title": "Page title",
                "domain": "Domain",
                "search_terms": "Search terms",
                "url": "URL",
            }
        ),
        hide_index=True,
        width="stretch",
        height=520,
    )


def keyword_view(frame: pd.DataFrame) -> None:
    render_header("Keyword Investigation")
    keyword_text = st.text_input(
        "Keywords (comma separated)", value=", ".join(current_keywords())
    )
    keywords = tuple(dict.fromkeys(part.strip() for part in keyword_text.split(",") if part.strip()))
    filtered = frame.copy()
    filtered["matched_keywords"] = filtered.apply(
        lambda row: find_keyword_matches(row, keywords), axis=1
    )
    matches = filtered[filtered["matched_keywords"].ne("")]
    c1, c2 = st.columns(2)
    c1.metric("Matching visits", f"{len(matches):,}")
    c2.metric("Unique domains", f"{matches['domain'].nunique():,}")
    if not matches.empty:
        st.dataframe(
            matches[["visit_timestamp", "page_title", "domain", "url", "matched_keywords"]].sort_values("visit_timestamp", ascending=False),
            hide_index=True,
            width="stretch",
            height=420,
        )
    else:
        st.info("No records matched the configured keywords.")


def timeline_view(frame: pd.DataFrame) -> None:
    render_header("Activity Timeline")
    heatmap = build_heatmap_summary(frame)
    fig = px.imshow(
        heatmap,
        aspect="auto",
        color_continuous_scale=["#0d1b2d", "#173d70", "#2f8cff"],
        labels={"x": "UTC hour", "y": "Day", "color": "Visits"},
    )
    fig.update_layout(height=430, margin={"l": 20, "r": 20, "t": 20, "b": 20})
    st.plotly_chart(chart_layout(fig, 430), width="stretch", config={"displayModeBar": False})


def domains_view(frame: pd.DataFrame) -> None:
    render_header("Domain Analysis")
    domain_counts = build_domain_counts(frame)
    st.metric("Distinct domains", f"{len(domain_counts):,}")
    fig = px.bar(domain_counts.head(12), x="domain", y="visits")
    fig.update_traces(marker_color="#377dff")
    fig.update_layout(height=360)
    st.plotly_chart(chart_layout(fig, 360), width="stretch", config={"displayModeBar": False})
    st.dataframe(domain_counts, hide_index=True, width="stretch", height=320)


def report_view(frame: pd.DataFrame) -> None:
    render_header("Forensic Report")
    st.markdown(
        '<div class="section-heading"><div><h2>Investigation findings</h2>'
        '<p>Review the evidence summary, then export a traceable local copy.</p></div></div>',
        unsafe_allow_html=True,
    )
    st.caption(
        f"{len(frame):,} visits · {frame['domain'].nunique():,} domains · "
        f"{frame['visit_timestamp'].min():%Y-%m-%d} to "
        f"{frame['visit_timestamp'].max():%Y-%m-%d} (UTC)"
    )
    findings = frame.copy()
    findings["matched_keywords"] = findings.apply(
        lambda row: find_keyword_matches(row, current_keywords()), axis=1
    )
    keyword_matches = findings[findings["matched_keywords"].ne("")]
    top_domains = build_domain_counts(findings).head(10)
    left, right = st.columns(2)
    with left:
        st.markdown("#### Most visited domains")
        st.dataframe(top_domains, hide_index=True, width="stretch")
    with right:
        st.markdown("#### Keyword triage")
        st.metric("Matching visits", f"{len(keyword_matches):,}")
        if not keyword_matches.empty:
            st.dataframe(
                keyword_matches[
                    ["visit_timestamp", "page_title", "domain", "matched_keywords"]
                ],
                hide_index=True,
                width="stretch",
                height=300,
            )
        else:
            st.info("No loaded visits matched the configured keywords.")

    st.markdown("#### Export findings")
    st.caption("Exports include the normalized visit records and current keyword matches.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Export findings as CSV", width="stretch"):
            try:
                path = export_findings_csv(
                    findings, PROJECT_ROOT / "exports" / "browseback_findings.csv"
                )
                st.success(f"Saved: {path}")
            except OSError as exc:
                st.error(f"Could not export CSV: {exc}")
    with c2:
        if st.button("Export findings as JSON", width="stretch"):
            try:
                path = export_findings_json(
                    findings, PROJECT_ROOT / "exports" / "browseback_findings.json"
                )
                st.success(f"Saved: {path}")
            except OSError as exc:
                st.error(f"Could not export JSON: {exc}")


def settings_view() -> None:
    """Configure the keyword list used by dashboard triage."""
    render_header("Settings")
    st.markdown(
        '<div class="section-heading"><div><h2>Investigation preferences</h2>'
        '<p>Keyword configuration is kept in this browser session only.</p></div></div>',
        unsafe_allow_html=True,
    )
    current_value = ", ".join(current_keywords())
    keyword_text = st.text_area("Default triage keywords", value=current_value)
    if st.button("Save keywords"):
        keywords = tuple(
            dict.fromkeys(part.strip() for part in keyword_text.split(",") if part.strip())
        )
        if not keywords:
            st.error("Enter at least one non-empty keyword.")
        else:
            st.session_state["investigation_keywords"] = keywords
            st.success(f"Saved {len(keywords)} keyword(s) for this session.")


def main() -> None:
    """Configure and render the BrowseBack application."""
    st.set_page_config(page_title="BrowseBack · Browser Forensics", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
    load_styles()
    view = render_sidebar()
    if "evidence_frame" not in st.session_state:
        try:
            st.session_state["evidence_frame"] = load_sample_history()
        except (OSError, ValueError) as exc:
            st.error(f"Could not load bundled sample history: {exc}")
            st.stop()
    st.session_state.setdefault("evidence_name", "Synthetic sample")
    frame = st.session_state["evidence_frame"]
    if view == "dashboard":
        render_header()
        dashboard(frame)
        return
    if view == "import":
        frame = import_view()
        st.session_state["evidence_frame"] = frame
        return
    if view == "history":
        history_view(frame)
        return
    if view == "keywords":
        keyword_view(frame)
        return
    if view == "timeline":
        timeline_view(frame)
        return
    if view == "domains":
        domains_view(frame)
        return
    if view == "report":
        report_view(frame)
        return
    settings_view()


if __name__ == "__main__":
    main()
