"""
InfraOps Copilot - Ondolar
==========================

Executive IT infrastructure dashboard + chat agent combining:
  - Genie (analytical questions over data)
  - Knowledge Assistant (questions about runbooks)
  - Foundation Model (router LLM)

Pre-installed by the Databricks Apps runtime:
  dash 2.x, plotly, pandas, requests, databricks-sql-connector, databricks-sdk

Added via requirements.txt: dash-bootstrap-components.

UI language: English by default, Portuguese available (EN | PT selector in the header).
The choice is kept in the browser (localStorage) and can be forced with ?lang=en or ?lang=pt.
"""
from __future__ import annotations

import os
import json
import logging
import traceback

import dash
from dash import html, dcc, Input, Output, State, callback, no_update, ctx
import dash_bootstrap_components as dbc
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from flask import request as flask_request

import data
import agent


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
log = logging.getLogger("infraops_app")


LANGS = ("en", "pt")
DEFAULT_LANG = "en"
LANG_COOKIE = "infraops_lang"


def lang_of(value) -> str:
    return value if value in LANGS else DEFAULT_LANG


BRAND_RED    = "#ED1C24"
BRAND_BLUE   = "#005DAA"
BRAND_DARK   = "#1E2A38"
BRAND_GRAY   = "#F4F5F7"
BRAND_GREEN  = "#3CB371"
BRAND_AMBER  = "#F0AD4E"

PRIORITY_COLORS = {
    "P1": "#D9534F",
    "P2": "#F0AD4E",
    "P3": "#5BC0DE",
    "P4": "#777777",
}


# ---------------------------------------------------------------------------
# UI strings (EN default, PT available)
# ---------------------------------------------------------------------------

T = {
    "en": {
        "header_sub": "Ondolar - IT Infrastructure Team",
        "powered": "Powered by Databricks",
        "lang_label": "Language",
        "tab_overview": "Overview",
        "tab_incidents": "Incidents",
        "tab_costs": "Cloud Costs",
        "tab_sla": "SLA & Availability",
        "tab_changes": "Changes",
        "kpi_incidents": "Incidents 30d",
        "kpi_p1": "P1: {v}",
        "kpi_mttr": "Avg MTTR",
        "kpi_mttr_sub": "resolved incidents, 30d",
        "kpi_alerts": "Active Alerts",
        "kpi_all_sev": "all severities",
        "kpi_cost": "Cloud Cost 30d",
        "kpi_sla": "SLA Breaches 30d",
        "kpi_sla_sub": "service-days in breach",
        "kpi_success": "Change Success",
        "kpi_servers": "{n} servers",
        "kpi_vs_prev": "vs prior 30d: {d}",
        "kpi_top_provider": "Top Provider",
        "kpi_top_bu": "Top BU",
        "kpi_bus": "BUs with spend",
        "kpi_bus_sub": "business units covered",
        "ch_incidents_day": "Incidents per day (90 days), by priority",
        "ch_server_inv": "Server inventory by provider",
        "ch_top_apps": "Top applications by incidents (30 days)",
        "ch_alerts": "Active alerts by application",
        "ch_cat_prio": "Category x Priority - 30 days",
        "ch_cost_trend": "Daily cloud cost by provider (90 days)",
        "ch_cost_bu": "Cost by business unit (30 days)",
        "ch_top_services": "Top 10 cloud services (30 days)",
        "ch_sla_trend": "Tier-0 service availability (60 days)",
        "ch_sla_table": "SLA by service - 30 days",
        "ch_changes": "Changes by team - 90 days",
        "col_app": "Application",
        "col_bu": "BU",
        "col_total": "Total",
        "col_total30": "Total 30d",
        "col_mttr": "MTTR",
        "col_service": "Service",
        "col_provider": "Provider",
        "col_cost30": "Cost 30d",
        "col_team": "Team",
        "col_ok": "OK",
        "col_failed": "Failed",
        "col_rollback": "Rollback",
        "col_success": "Success %",
        "col_target": "Target",
        "col_avail": "Avail 30d",
        "col_breach": "Breach (days)",
        "col_lat": "Lat P95",
        "col_error": "Error",
        "ax_date": "Date",
        "ax_incidents": "Incidents",
        "ax_servers": "Servers",
        "ax_avail": "Availability %",
        "no_alerts": "No active alerts",
        "no_data": "no data",
        "error": "Error: {e}",
        "vs_prior": "vs prior 30d",
        "bu_count_sub": "business units covered",
        "chat_title": "InfraOps Copilot",
        "chat_sub": "Genie + Runbooks + LLM Router",
        "greet_intro": "Hi! I am the InfraOps Copilot for Ondolar. I can answer about:",
        "greet_data": "Data (Genie): ",
        "greet_data_text": "incidents, alerts, cloud costs, SLA, changes.",
        "greet_ka": "Runbooks (KA): ",
        "greet_ka_text": "procedures, policies, architecture, incident response.",
        "greet_try": "Try a suggestion below or ask something:",
        "sugg_title": "Suggested questions",
        "chat_placeholder": "Ask about incidents, runbooks, costs...",
        "fetching": "Fetching answer...",
        "show_sql": "View generated SQL",
        "no_answer": "(no answer)",
        "unexpected": "Unexpected error: {e}",
        "suggestions": [
            "How many P1 incidents in the last 30 days?",
            "What should we do when the e-commerce site is down?",
            "Top 5 applications by incidents",
            "Procedure for a full disk on Linux",
            "Total cloud cost by business unit, last 30 days",
            "Change policy during Black Friday",
            "How many critical alerts are active? By application",
            "How do I diagnose a long-running database lock?",
        ],
    },
    "pt": {
        "header_sub": "Ondolar - Time de Infraestrutura de TI",
        "powered": "Powered by Databricks",
        "lang_label": "Idioma",
        "tab_overview": "Visão geral",
        "tab_incidents": "Incidentes",
        "tab_costs": "Custos Cloud",
        "tab_sla": "SLA & Disponibilidade",
        "tab_changes": "Mudanças",
        "kpi_incidents": "Incidentes 30d",
        "kpi_p1": "P1: {v}",
        "kpi_mttr": "MTTR médio",
        "kpi_mttr_sub": "incidentes resolvidos 30d",
        "kpi_alerts": "Alertas ativos",
        "kpi_all_sev": "todas as severidades",
        "kpi_cost": "Custo cloud 30d",
        "kpi_sla": "Breaches de SLA 30d",
        "kpi_sla_sub": "dias-serviço em breach",
        "kpi_success": "Sucesso das mudanças",
        "kpi_servers": "{n} servidores",
        "kpi_vs_prev": "vs 30d anteriores: {d}",
        "kpi_top_provider": "Top provedor",
        "kpi_top_bu": "Top BU",
        "kpi_bus": "BUs com gasto",
        "kpi_bus_sub": "unidades de negócio cobertas",
        "ch_incidents_day": "Incidentes por dia (90 dias), por prioridade",
        "ch_server_inv": "Inventário de servidores por provedor",
        "ch_top_apps": "Top aplicações com mais incidentes (30 dias)",
        "ch_alerts": "Alertas ativos por aplicação",
        "ch_cat_prio": "Categoria x Prioridade - 30 dias",
        "ch_cost_trend": "Custo cloud diário por provedor (90 dias)",
        "ch_cost_bu": "Custo por unidade de negócio (30 dias)",
        "ch_top_services": "Top 10 serviços cloud (30 dias)",
        "ch_sla_trend": "Disponibilidade dos serviços Tier-0 (60 dias)",
        "ch_sla_table": "SLA por serviço - 30 dias",
        "ch_changes": "Mudanças por equipe - 90 dias",
        "col_app": "Aplicação",
        "col_bu": "BU",
        "col_total": "Total",
        "col_total30": "Total 30d",
        "col_mttr": "MTTR",
        "col_service": "Serviço",
        "col_provider": "Provedor",
        "col_cost30": "Custo 30d",
        "col_team": "Equipe",
        "col_ok": "OK",
        "col_failed": "Falhou",
        "col_rollback": "Rollback",
        "col_success": "Sucesso %",
        "col_target": "Meta",
        "col_avail": "Disp. 30d",
        "col_breach": "Breach (dias)",
        "col_lat": "Lat P95",
        "col_error": "Erro",
        "ax_date": "Data",
        "ax_incidents": "Incidentes",
        "ax_servers": "Servidores",
        "ax_avail": "Disponibilidade %",
        "no_alerts": "Sem alertas ativos",
        "no_data": "sem dados",
        "error": "Erro: {e}",
        "vs_prior": "vs 30d anteriores",
        "bu_count_sub": "unidades de negócio cobertas",
        "chat_title": "InfraOps Copilot",
        "chat_sub": "Genie + Runbooks + Roteador LLM",
        "greet_intro": "Olá! Sou o InfraOps Copilot da Ondolar. Posso responder sobre:",
        "greet_data": "Dados (Genie): ",
        "greet_data_text": "incidentes, alertas, custos cloud, SLA, mudanças.",
        "greet_ka": "Runbooks (KA): ",
        "greet_ka_text": "procedimentos, políticas, arquitetura, resposta a incidentes.",
        "greet_try": "Tente uma sugestão abaixo ou pergunte algo:",
        "sugg_title": "Sugestões de perguntas",
        "chat_placeholder": "Pergunte sobre incidentes, runbooks, custos...",
        "fetching": "Buscando resposta...",
        "show_sql": "Ver SQL gerado",
        "no_answer": "(sem resposta)",
        "unexpected": "Erro inesperado: {e}",
        "suggestions": [
            "Quantos incidentes P1 nos últimos 30 dias?",
            "Como agir quando o e-commerce está fora do ar?",
            "Top 5 aplicações com mais incidentes",
            "Procedimento para disco cheio em Linux",
            "Custo total cloud por unidade de negócio, últimos 30 dias",
            "Política de mudanças durante a Black Friday",
            "Quantos alertas críticos estão ativos? Por aplicação",
            "Como diagnosticar lock prolongado no banco?",
        ],
    },
}


def tr(lang: str) -> dict:
    return T[lang_of(lang)]


# ---------------------------------------------------------------------------
# Plotly default styling
# ---------------------------------------------------------------------------

def style_fig(fig: go.Figure, height: int = 320) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=20),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Inter, system-ui, -apple-system, sans-serif", size=12, color=BRAND_DARK),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, showline=True, linecolor="#E5E7EB")
    fig.update_yaxes(showgrid=True, gridcolor="#F0F1F4", showline=False)
    return fig


# ---------------------------------------------------------------------------
# Dash app
# ---------------------------------------------------------------------------

app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        dbc.icons.FONT_AWESOME,
        "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap",
    ],
    title="InfraOps Copilot - Ondolar",
    suppress_callback_exceptions=True,
)

# The language is read from the cookie when the layout is built. The index
# response sets the cookie when the page is opened with ?lang=en|pt, so the
# layout request that follows (which does not carry the query string) gets the
# same language.
@app.server.after_request
def _remember_lang(resp):
    lang = flask_request.args.get("lang")
    if lang in LANGS and flask_request.path == "/":
        resp.set_cookie(LANG_COOKIE, lang, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


app.index_string = """<!DOCTYPE html>
<html lang="en">
<head>
  {%metas%}<title>{%title%}</title>{%favicon%}{%css%}
  <script>
    // Language memory: ?lang= wins and is saved; otherwise reuse the saved choice.
    (function () {
      var l = new URLSearchParams(location.search).get('lang');
      if (l) { localStorage.setItem('infraops-lang', l); return; }
      if (localStorage.getItem('infraops-lang') === 'pt') {
        location.replace(location.pathname + '?lang=pt');
      }
    })();
  </script>
  <style>
    body { font-family: Inter, system-ui, sans-serif; background: #F4F5F7; }
    .kpi-card { background: white; border-radius: 12px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); border: 1px solid #EAECF0; }
    .kpi-label { color: #667085; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.4px; }
    .kpi-value { font-size: 26px; font-weight: 700; color: #1E2A38; margin-top: 6px; }
    .kpi-sub { font-size: 12px; color: #98A2B3; margin-top: 2px; }
    .panel { background: white; border-radius: 12px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); border: 1px solid #EAECF0; }
    .panel-title { font-weight: 700; color: #1E2A38; margin-bottom: 8px; font-size: 14px; }
    .chat-container { background: white; border-radius: 12px; height: calc(100vh - 110px); display: flex; flex-direction: column; border: 1px solid #EAECF0; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }
    .chat-header { padding: 16px; border-bottom: 1px solid #EAECF0; display: flex; align-items: center; gap: 10px; }
    /* min-height: 0 is REQUIRED in flexbox column layout — without it, a
       flex child with overflow won't shrink below its content's intrinsic
       height, which breaks the scroll behavior of the chat panel. */
    .chat-messages { flex: 1 1 0; min-height: 0; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
    /* The inner list and the optimistic-UI pending area share the same layout
       so bubbles look continuous (same gap, alignment, etc.). */
    .chat-messages-list, .chat-pending { display: flex; flex-direction: column; gap: 12px; }
    .chat-pending:empty { display: none; }
    .chat-bubble { padding: 12px 14px; border-radius: 12px; max-width: 92%; word-wrap: break-word; font-size: 14px; line-height: 1.55; }
    .bubble-user { background: #ED1C24; color: white; align-self: flex-end; white-space: pre-wrap; }
    .bubble-bot { background: #F4F5F7; color: #1E2A38; align-self: flex-start; border: 1px solid #EAECF0; }
    .bubble-route-tag { display: inline-block; padding: 2px 8px; border-radius: 8px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }
    .tag-DATA { background: #DBEAFE; color: #005DAA; }
    .tag-RUNBOOK { background: #DCFCE7; color: #15803D; }
    .tag-BOTH { background: #FEF3C7; color: #92400E; }

    /* Markdown rendering inside the bot bubble: tighten headings/lists so the
       runbook structure (## Sintomas, ## Diagnostico, ...) reads well without
       overflowing the narrow chat column. */
    .bubble-markdown p { margin: 0 0 8px 0; }
    .bubble-markdown p:last-child { margin-bottom: 0; }
    .bubble-markdown h1, .bubble-markdown h2, .bubble-markdown h3 {
        margin: 12px 0 6px 0; font-weight: 700; color: #1E2A38; line-height: 1.3;
    }
    .bubble-markdown h1 { font-size: 16px; }
    .bubble-markdown h2 { font-size: 15px; border-bottom: 1px solid #EAECF0; padding-bottom: 4px; }
    .bubble-markdown h3 { font-size: 14px; color: #475467; }
    .bubble-markdown ul, .bubble-markdown ol { margin: 4px 0 8px 0; padding-left: 20px; }
    .bubble-markdown li { margin: 2px 0; }
    .bubble-markdown li > p { margin: 0; }
    .bubble-markdown strong, .bubble-markdown b { color: #1E2A38; font-weight: 700; }
    .bubble-markdown code {
        background: #1E2A38; color: #FCD34D; padding: 1px 6px; border-radius: 4px;
        font-family: 'SF Mono', Monaco, monospace; font-size: 12px;
    }
    .bubble-markdown pre {
        background: #1E2A38; color: #E5E7EB; padding: 10px 12px; border-radius: 8px;
        font-size: 12px; line-height: 1.45; overflow-x: auto; margin: 6px 0;
    }
    .bubble-markdown pre code { background: transparent; color: inherit; padding: 0; }
    .bubble-markdown blockquote {
        border-left: 3px solid #ED1C24; padding: 2px 0 2px 10px; margin: 6px 0;
        color: #475467; background: #FBFBFB;
    }
    .bubble-markdown table {
        border-collapse: collapse; margin: 6px 0; font-size: 12px;
    }
    .bubble-markdown th, .bubble-markdown td {
        border: 1px solid #EAECF0; padding: 4px 8px; text-align: left;
    }
    .bubble-markdown th { background: #F9FAFB; color: #475467; font-weight: 600; }
    .bubble-markdown a { color: #ED1C24; text-decoration: underline; }
    .bubble-markdown hr { border: none; border-top: 1px solid #EAECF0; margin: 10px 0; }

    /* Single-value metric: nicer than a 1x1 table */
    .metric-card {
        background: white; border: 1px solid #EAECF0; border-radius: 10px;
        padding: 10px 14px; margin-top: 10px; box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    .metric-label {
        font-size: 10px; font-weight: 700; text-transform: uppercase;
        letter-spacing: 0.5px; color: #98A2B3; margin-bottom: 2px;
    }
    .metric-value {
        font-size: 26px; font-weight: 800; color: #ED1C24; line-height: 1.1;
    }

    /* Tables inside the chat bubble */
    .chat-table-wrap {
        margin-top: 10px; border: 1px solid #EAECF0; border-radius: 8px;
        overflow: hidden; background: white;
    }
    .chat-table { font-size: 12px !important; margin: 0 !important; }
    .chat-table thead th {
        background: #F9FAFB; color: #475467; font-size: 10px;
        text-transform: uppercase; letter-spacing: 0.4px; font-weight: 700;
        border-bottom: 1px solid #EAECF0;
    }
    .chat-table tbody td { border-top: 1px solid #F2F4F7; }

    .bubble-error {
        background: #FEF2F2; border: 1px solid #FECACA; color: #B91C1C;
        padding: 8px 10px; border-radius: 8px; font-size: 13px;
    }

    /* Typing indicator (3 bouncing dots) shown while the agent is thinking */
    .typing-indicator-bubble { padding: 14px 16px !important; }
    .typing-indicator { display: inline-flex; gap: 4px; align-items: center; }
    .typing-indicator .typing-dot {
        width: 8px; height: 8px; border-radius: 50%; background: #ED1C24;
        opacity: 0.4; display: inline-block;
        animation: typing-bounce 1.2s infinite ease-in-out;
    }
    .typing-indicator .typing-dot:nth-child(2) { animation-delay: 0.2s; }
    .typing-indicator .typing-dot:nth-child(3) { animation-delay: 0.4s; }
    @keyframes typing-bounce {
        0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
        30% { transform: translateY(-6px); opacity: 1; }
    }

    /* .chat-input is the footer area of the chat panel (suggestions + input
       field). Must be flex-shrink: 0 so it never gets squeezed, but ALSO
       cannot grow beyond its content — otherwise the inner #suggestions-list
       max-height is ignored when the panel runs out of space. */
    .chat-input {
        flex-shrink: 0;
        padding: 12px;
        border-top: 1px solid #EAECF0;
        background: white;
        border-radius: 0 0 12px 12px;
        display: flex;
        flex-direction: column;
        gap: 4px;
    }
    .nav-tabs .nav-link.active { color: #ED1C24; border-color: #ED1C24; }
    .nav-tabs .nav-link { color: #667085; }
    .badge-priority-P1 { background: #FEE4E2 !important; color: #B42318 !important; }
    .badge-priority-P2 { background: #FEF3C7 !important; color: #92400E !important; }
    .badge-priority-P3 { background: #DBEAFE !important; color: #1E40AF !important; }
    .badge-priority-P4 { background: #F4F5F7 !important; color: #475467 !important; }
    .header-bar { background: linear-gradient(90deg, #ED1C24 0%, #B91419 100%); padding: 10px 20px; color: white; display: flex; align-items: center; gap: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
    .header-logo { font-size: 18px; font-weight: 800; letter-spacing: -0.5px; }
    .header-tag { font-size: 12px; opacity: 0.9; }
    .data-table { font-size: 13px; }
    .data-table thead { background: #F9FAFB; color: #475467; font-size: 11px; text-transform: uppercase; letter-spacing: 0.4px; }
    .data-table tbody tr:hover { background: #F9FAFB; }
    .sql-block { background: #1E2A38; color: #E5E7EB; padding: 10px 12px; border-radius: 8px; font-family: 'SF Mono', Monaco, monospace; font-size: 11px; white-space: pre-wrap; max-height: 200px; overflow-y: auto; margin-top: 6px; }
    /* ===== Collapsible suggestions block (v4) ===== */
    .suggestions-wrap { margin-bottom: 8px; }
    .suggestions-toggle {
        width: 100%; background: #F9FAFB; border: 1px solid #EAECF0;
        border-radius: 8px; padding: 8px 12px; font-size: 12px; color: #475467;
        font-weight: 600; cursor: pointer; display: flex; align-items: center;
        justify-content: space-between; transition: background 0.15s;
    }
    .suggestions-toggle:hover { background: #F2F4F7; }
    .suggestions-toggle .sugg-chevron { transition: transform 0.2s; font-size: 11px; color: #98A2B3; }
    .suggestions-wrap.collapsed .sugg-chevron { transform: rotate(-90deg); }

    /* When expanded: list is a FIXED-height scrollable area.
       Using "height" (not max-height) + overflow-y: auto guarantees scroll. */
    #suggestions-list.suggestions {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        align-content: flex-start !important;
        gap: 6px !important;
        height: 140px !important;
        max-height: 140px !important;
        margin-top: 8px !important;
        padding: 6px 10px 6px 2px !important;
        overflow-y: scroll !important;
        overflow-x: hidden !important;
        scrollbar-width: thin;
        scrollbar-color: #98A2B3 #F2F4F7;
        background: #FCFCFD;
        border: 1px solid #EAECF0;
        border-radius: 8px;
        box-sizing: border-box;
    }
    /* WebKit scrollbar — make it clearly visible */
    #suggestions-list.suggestions::-webkit-scrollbar { width: 8px; }
    #suggestions-list.suggestions::-webkit-scrollbar-track { background: #F2F4F7; border-radius: 4px; }
    #suggestions-list.suggestions::-webkit-scrollbar-thumb { background: #98A2B3; border-radius: 4px; }
    #suggestions-list.suggestions::-webkit-scrollbar-thumb:hover { background: #667085; }

    /* Collapsed: completely hide */
    .suggestions-wrap.collapsed #suggestions-list.suggestions {
        height: 0 !important;
        max-height: 0 !important;
        margin-top: 0 !important;
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        border-width: 0 !important;
        opacity: 0 !important;
        overflow: hidden !important;
    }

    .suggestion-chip {
        background: #F4F5F7; border: 1px solid #EAECF0;
        padding: 6px 10px; border-radius: 16px;
        font-size: 12px; color: #475467; cursor: pointer;
        transition: all 0.15s;
        flex: 0 0 auto;
        white-space: nowrap;
        max-width: 100%;
    }
    .suggestion-chip:hover { background: #ED1C24; color: white; border-color: #ED1C24; }
  </style>
  <style>
    .lang-switch { display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,0.15); border-radius: 8px; padding: 4px 8px; }
    .lang-btn { color: white; font-weight: 700; font-size: 12px; text-decoration: none; padding: 2px 6px; border-radius: 6px; opacity: 0.75; }
    .lang-btn.active { background: white; color: #ED1C24; opacity: 1; }
    .lang-btn:hover { opacity: 1; color: #ED1C24; }
    .lang-sep { color: white; opacity: 0.6; font-size: 12px; }
  </style>
</head>
<body>
  {%app_entry%}
  <footer>{%config%}{%scripts%}{%renderer%}</footer>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Formatting helpers (numbers follow the UI language)
# ---------------------------------------------------------------------------


def _num(s: str, lang: str) -> str:
    """Turn an en-US formatted number (1,234.5) into the UI language style."""
    if lang == "pt":
        return s.replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def kpi_card(label: str, value: str, sub: str = "", icon: str = "fa-chart-line", color: str = BRAND_BLUE):
    return html.Div(className="kpi-card", children=[
        html.Div(style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"}, children=[
            html.Div(label, className="kpi-label"),
            html.I(className=f"fas {icon}", style={"color": color, "fontSize": "16px"}),
        ]),
        html.Div(value, className="kpi-value"),
        html.Div(sub, className="kpi-sub"),
    ])


def fmt_brl(v, lang: str = "en") -> str:
    try:
        v = float(v)
    except Exception:
        return "R$ 0"
    if v >= 1_000_000:
        return "R$ " + _num(f"{v/1_000_000:,.2f}", lang) + "M"
    if v >= 1_000:
        return "R$ " + _num(f"{v/1_000:,.0f}", lang) + "K"
    return "R$ " + _num(f"{v:,.2f}", lang)


def fmt_int(v, lang: str = "en") -> str:
    try:
        return _num(f"{int(v):,}", lang)
    except Exception:
        return "-"


def fmt_pct(v, decimals: int = 1, lang: str = "en") -> str:
    try:
        return _num(f"{float(v):,.{decimals}f}", lang) + "%"
    except Exception:
        return "-"


def fmt_dec(v, decimals: int, lang: str = "en") -> str:
    return _num(f"{float(v):,.{decimals}f}", lang)


def fmt_h(v, lang: str = "en") -> str:
    try:
        v = float(v)
        if v >= 24:
            return _num(f"{v/24:.1f}", lang) + (" dias" if lang == "pt" else " days")
        return _num(f"{v:.1f}", lang) + "h"
    except Exception:
        return "-"


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------


def lang_switch(lang: str):
    def link(code: str, label: str):
        return html.A(
            label,
            href=f"?lang={code}",
            className="lang-btn active" if lang == code else "lang-btn",
            title=f"{'English' if code == 'en' else 'Português'}",
        )
    return html.Div(className="lang-switch", children=[link("en", "EN"), html.Span("|", className="lang-sep"), link("pt", "PT")])


def header(lang: str):
    t = tr(lang)
    return html.Div(className="header-bar", children=[
        html.I(className="fas fa-server", style={"fontSize": "22px"}),
        html.Div([
            html.Div("InfraOps Copilot", className="header-logo"),
            html.Div(t["header_sub"], className="header-tag"),
        ]),
        html.Div(style={"flex": "1"}),
        html.Div([
            html.I(className="fas fa-circle", style={"color": BRAND_GREEN, "fontSize": "10px", "marginRight": "6px"}),
            t["powered"],
        ], style={"fontSize": "12px", "opacity": 0.9, "marginRight": "16px"}),
        lang_switch(lang),
    ])


# ---------------------------------------------------------------------------
# Tab content builders
# ---------------------------------------------------------------------------


def tab_overview(lang: str):
    t = tr(lang)
    return html.Div([
        html.Div(id="kpi-row", style={"display": "grid", "gridTemplateColumns": "repeat(6, 1fr)", "gap": "12px", "marginBottom": "16px"}),
        html.Div(style={"display": "grid", "gridTemplateColumns": "2fr 1fr", "gap": "12px"}, children=[
            html.Div(className="panel", children=[
                html.Div(t["ch_incidents_day"], className="panel-title"),
                dcc.Graph(id="g-incidents-day", config={"displayModeBar": False}),
            ]),
            html.Div(className="panel", children=[
                html.Div(t["ch_server_inv"], className="panel-title"),
                dcc.Graph(id="g-server-inventory", config={"displayModeBar": False}),
            ]),
        ]),
        html.Div(style={"height": "12px"}),
        html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px"}, children=[
            html.Div(className="panel", children=[
                html.Div(t["ch_top_apps"], className="panel-title"),
                html.Div(id="t-top-apps"),
            ]),
            html.Div(className="panel", children=[
                html.Div(t["ch_alerts"], className="panel-title"),
                dcc.Graph(id="g-active-alerts", config={"displayModeBar": False}),
            ]),
        ]),
    ])


def tab_incidents(lang: str):
    t = tr(lang)
    return html.Div([
        html.Div(className="panel", style={"marginBottom": "12px"}, children=[
            html.Div(t["ch_cat_prio"], className="panel-title"),
            dcc.Graph(id="g-incident-cat", config={"displayModeBar": False}),
        ]),
        html.Div(className="panel", children=[
            html.Div(t["ch_top_apps"], className="panel-title"),
            html.Div(id="t-top-apps-2"),
        ]),
    ])


def tab_costs(lang: str):
    t = tr(lang)
    return html.Div([
        html.Div(id="cost-kpi-row", style={"display": "grid", "gridTemplateColumns": "repeat(4, 1fr)", "gap": "12px", "marginBottom": "16px"}),
        html.Div(className="panel", style={"marginBottom": "12px"}, children=[
            html.Div(t["ch_cost_trend"], className="panel-title"),
            dcc.Graph(id="g-cost-trend", config={"displayModeBar": False}),
        ]),
        html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px"}, children=[
            html.Div(className="panel", children=[
                html.Div(t["ch_cost_bu"], className="panel-title"),
                dcc.Graph(id="g-cost-bu", config={"displayModeBar": False}),
            ]),
            html.Div(className="panel", children=[
                html.Div(t["ch_top_services"], className="panel-title"),
                html.Div(id="t-cost-services"),
            ]),
        ]),
    ])


def tab_sla(lang: str):
    t = tr(lang)
    return html.Div([
        html.Div(className="panel", style={"marginBottom": "12px"}, children=[
            html.Div(t["ch_sla_trend"], className="panel-title"),
            dcc.Graph(id="g-sla-trend", config={"displayModeBar": False}),
        ]),
        html.Div(className="panel", children=[
            html.Div(t["ch_sla_table"], className="panel-title"),
            html.Div(id="t-sla"),
        ]),
    ])


def tab_changes(lang: str):
    t = tr(lang)
    return html.Div([
        html.Div(className="panel", children=[
            html.Div(t["ch_changes"], className="panel-title"),
            html.Div(id="t-changes"),
        ]),
    ])


# ---------------------------------------------------------------------------
# Chat panel
# ---------------------------------------------------------------------------

SUGGESTIONS = {code: T[code]["suggestions"] for code in LANGS}


def chat_panel(lang: str):
    t = tr(lang)
    return html.Div(className="chat-container", children=[
        html.Div(className="chat-header", children=[
            html.Div(style={"width": "36px", "height": "36px", "borderRadius": "50%", "background": BRAND_RED,
                            "display": "flex", "alignItems": "center", "justifyContent": "center"},
                     children=[html.I(className="fas fa-robot", style={"color": "white", "fontSize": "16px"})]),
            html.Div([
                html.Div(t["chat_title"], style={"fontWeight": 700, "color": BRAND_DARK, "fontSize": "14px"}),
                html.Div(t["chat_sub"], style={"fontSize": "11px", "color": "#98A2B3"}),
            ]),
        ]),
        # Scroll container holding both the server-controlled message list
        # AND a client-controlled "pending" area for the optimistic UI
        # (user bubble + typing indicator shown while the agent is thinking).
        html.Div(className="chat-messages", children=[
            html.Div(id="chat-messages", className="chat-messages-list", children=[
                html.Div(className="chat-bubble bubble-bot", children=[
                    t["greet_intro"],
                    html.Br(), html.Br(),
                    html.B(t["greet_data"]), t["greet_data_text"],
                    html.Br(),
                    html.B(t["greet_ka"]), t["greet_ka_text"],
                    html.Br(), html.Br(),
                    t["greet_try"],
                ]),
            ]),
            html.Div(id="chat-pending", className="chat-pending"),
        ]),
        html.Div(className="chat-input", children=[
            # Collapsible suggestions block. Starts collapsed so the chat takes
            # most of the panel; user clicks the header to expand and see chips.
            html.Div(className="suggestions-wrap collapsed", id="suggestions-wrap", children=[
                html.Button(
                    [
                        html.Span([
                            html.I(className="fas fa-lightbulb", style={"marginRight": "6px"}),
                            t["sugg_title"],
                        ]),
                        html.I(className="fas fa-chevron-down sugg-chevron"),
                    ],
                    id="suggestions-toggle",
                    n_clicks=0,
                    className="suggestions-toggle",
                ),
                html.Div(className="suggestions", id="suggestions-list", children=[
                    html.Span(s, id={"type": "suggestion", "index": i}, n_clicks=0, className="suggestion-chip")
                    for i, s in enumerate(SUGGESTIONS[lang_of(lang)])
                ]),
            ]),
            dbc.InputGroup([
                dbc.Input(id="chat-input", placeholder=t["chat_placeholder"],
                          type="text", value="", n_submit=0),
                dbc.Button(html.I(className="fas fa-paper-plane"), id="chat-send", color="danger"),
            ]),
            html.Div(id="chat-loading", style={"fontSize": "11px", "color": "#98A2B3", "marginTop": "6px", "minHeight": "16px"}),
        ]),
    ])


# Clientside callback: toggle the 'collapsed' class on the suggestions block
# when the header is clicked. No server roundtrip needed.
app.clientside_callback(
    """
    function(n_clicks) {
        if (!n_clicks) return window.dash_clientside.no_update;
        const w = document.getElementById('suggestions-wrap');
        if (!w) return window.dash_clientside.no_update;
        w.classList.toggle('collapsed');
        return null;
    }
    """,
    Output("suggestions-toggle", "title"),
    Input("suggestions-toggle", "n_clicks"),
    prevent_initial_call=True,
)

# When the user clicks a chip, auto-collapse the suggestions so the chat
# becomes visible (UX nicety so the user doesn't have to scroll).
app.clientside_callback(
    """
    function(suggClicks) {
        const triggered = (window.dash_clientside.callback_context.triggered || []);
        if (!triggered.length) return window.dash_clientside.no_update;
        // Only proceed when an actual click happened (n_clicks > 0)
        if (!suggClicks || !suggClicks.some(c => (c || 0) > 0)) {
            return window.dash_clientside.no_update;
        }
        const w = document.getElementById('suggestions-wrap');
        if (w && !w.classList.contains('collapsed')) {
            w.classList.add('collapsed');
        }
        return null;
    }
    """,
    Output("suggestions-toggle", "data-collapsed"),
    Input({"type": "suggestion", "index": dash.ALL}, "n_clicks"),
    prevent_initial_call=True,
)


# ---------------------------------------------------------------------------
# Main layout - built per request, so the language is applied on load
# ---------------------------------------------------------------------------


def serve_layout():
    lang = lang_of(flask_request.cookies.get(LANG_COOKIE))
    t = tr(lang)
    return html.Div([
        header(lang),
        html.Div(style={"padding": "16px"}, children=[
            html.Div(style={"display": "grid", "gridTemplateColumns": "minmax(0, 2.4fr) minmax(380px, 1fr)", "gap": "16px"}, children=[
                html.Div([
                    dbc.Tabs(id="main-tabs", active_tab="tab-overview", children=[
                        dbc.Tab(label=t["tab_overview"], tab_id="tab-overview"),
                        dbc.Tab(label=t["tab_incidents"], tab_id="tab-incidents"),
                        dbc.Tab(label=t["tab_costs"], tab_id="tab-costs"),
                        dbc.Tab(label=t["tab_sla"], tab_id="tab-sla"),
                        dbc.Tab(label=t["tab_changes"], tab_id="tab-changes"),
                    ]),
                    html.Div(id="tab-content", style={"marginTop": "12px"}),
                ]),
                chat_panel(lang),
            ]),
        ]),
        # Stores: language for the callbacks, and chat history
        dcc.Store(id="lang-store", data=lang),
        dcc.Store(id="chat-store", data={"history": [], "ka_history": [], "genie_conversation_id": None}),
    ])


app.layout = serve_layout


# ---------------------------------------------------------------------------
# Callbacks - Tab content rendering
# ---------------------------------------------------------------------------


@callback(Output("tab-content", "children"), Input("main-tabs", "active_tab"), State("lang-store", "data"))
def render_tab(active, lang):
    if active == "tab-overview":   return tab_overview(lang)
    if active == "tab-incidents":  return tab_incidents(lang)
    if active == "tab-costs":      return tab_costs(lang)
    if active == "tab-sla":        return tab_sla(lang)
    if active == "tab-changes":    return tab_changes(lang)
    return tab_overview(lang)


# ---------------------------------------------------------------------------
# Overview KPIs + charts
# ---------------------------------------------------------------------------


@callback(
    Output("kpi-row", "children"),
    Output("g-incidents-day", "figure"),
    Output("g-server-inventory", "figure"),
    Output("t-top-apps", "children"),
    Output("g-active-alerts", "figure"),
    Input("main-tabs", "active_tab"),
    State("lang-store", "data"),
)
def render_overview(active, lang):
    if active != "tab-overview":
        return no_update, no_update, no_update, no_update, no_update
    lang = lang_of(lang)
    t = tr(lang)
    try:
        k = data.kpis()
        kpis = [
            kpi_card(t["kpi_incidents"], fmt_int(k.get("total"), lang), t["kpi_p1"].format(v=fmt_int(k.get("p1"), lang)), "fa-fire", BRAND_RED),
            kpi_card(t["kpi_mttr"], fmt_h(k.get("mttr"), lang), t["kpi_mttr_sub"], "fa-stopwatch", BRAND_BLUE),
            kpi_card(t["kpi_alerts"], fmt_int(k.get("active_alerts"), lang), t["kpi_all_sev"], "fa-bell", BRAND_AMBER),
            kpi_card(t["kpi_cost"], fmt_brl(k.get("cost_30d"), lang), "AWS + Azure + GCP", "fa-cloud", BRAND_BLUE),
            kpi_card(t["kpi_sla"], fmt_int(k.get("sla_breach_days"), lang), t["kpi_sla_sub"], "fa-triangle-exclamation", BRAND_RED),
            kpi_card(t["kpi_success"], fmt_pct(k.get("success_rate"), 1, lang), t["kpi_servers"].format(n=fmt_int(k.get("n_servers"), lang)), "fa-circle-check", BRAND_GREEN),
        ]

        # Incidents per day
        df = data.incidents_by_day()
        df["d"] = pd.to_datetime(df["d"])
        fig_inc = px.bar(
            df, x="d", y="n", color="priority",
            color_discrete_map=PRIORITY_COLORS,
            category_orders={"priority": ["P4", "P3", "P2", "P1"]},
            labels={"d": t["ax_date"], "n": t["ax_incidents"], "priority": ""},
        )
        fig_inc.update_traces(marker_line_width=0)
        fig_inc = style_fig(fig_inc, height=300)

        # Server inventory
        si = data.server_inventory()
        agg = si.groupby(["provider", "environment"], as_index=False)["n"].sum()
        fig_inv = px.bar(
            agg, x="provider", y="n", color="environment",
            labels={"provider": "", "n": t["ax_servers"], "environment": ""},
            color_discrete_sequence=["#1E2A38", "#005DAA", "#3CB371", "#F0AD4E"],
        )
        fig_inv = style_fig(fig_inv, height=300)

        # Top apps
        ta = data.top_apps_incidents(10)
        rows = []
        for _, r in ta.iterrows():
            rows.append(html.Tr([
                html.Td(r["application"]),
                html.Td(html.Span(r["business_unit"], style={"fontSize": "11px", "color": "#475467"})),
                html.Td(fmt_int(r["incidents_30d"], lang), style={"fontWeight": 600}),
                html.Td(fmt_int(r["p1_p2"], lang), style={"color": BRAND_RED if r["p1_p2"] > 8 else BRAND_DARK}),
                html.Td(fmt_h(r["mttr_h"], lang)),
            ]))
        top_apps_table = dbc.Table([
            html.Thead(html.Tr([html.Th(t["col_app"]), html.Th(t["col_bu"]), html.Th(t["col_total"]), html.Th("P1+P2"), html.Th(t["col_mttr"])])),
            html.Tbody(rows),
        ], hover=True, striped=False, className="data-table", style={"marginBottom": 0})

        # Active alerts
        aa = data.alerts_active_by_app()
        if aa.empty:
            fig_aa = go.Figure()
            fig_aa.add_annotation(text=t["no_alerts"], x=0.5, y=0.5, showarrow=False)
        else:
            fig_aa = go.Figure()
            fig_aa.add_trace(go.Bar(name="Critical", x=aa["application"], y=aa["critical"], marker_color="#D9534F"))
            fig_aa.add_trace(go.Bar(name="Warning", x=aa["application"], y=aa["warning"], marker_color="#F0AD4E"))
            fig_aa.update_layout(barmode="stack", xaxis={"tickangle": -30})
        fig_aa = style_fig(fig_aa, height=320)

        return kpis, fig_inc, fig_inv, top_apps_table, fig_aa
    except Exception as e:
        log.error("render_overview failed: %s\n%s", e, traceback.format_exc())
        return [html.Div(t["error"].format(e=e))], go.Figure(), go.Figure(), html.Div("error"), go.Figure()


# ---------------------------------------------------------------------------
# Incidents tab
# ---------------------------------------------------------------------------


@callback(
    Output("g-incident-cat", "figure"),
    Output("t-top-apps-2", "children"),
    Input("main-tabs", "active_tab"),
    State("lang-store", "data"),
)
def render_incidents(active, lang):
    if active != "tab-incidents":
        return no_update, no_update
    lang = lang_of(lang)
    t = tr(lang)
    try:
        df = data.incidents_by_category()
        if df.empty:
            return go.Figure(), html.Div(t["no_data"])
        fig = px.bar(
            df, x="category", y="n", color="priority",
            color_discrete_map=PRIORITY_COLORS,
            category_orders={"priority": ["P4", "P3", "P2", "P1"]},
            labels={"category": "", "n": t["ax_incidents"], "priority": ""},
        )
        fig = style_fig(fig, height=320)

        ta = data.top_apps_incidents(15)
        rows = []
        for _, r in ta.iterrows():
            rows.append(html.Tr([
                html.Td(r["application"]),
                html.Td(html.Span(r["business_unit"], style={"fontSize": "11px"})),
                html.Td(fmt_int(r["incidents_30d"], lang), style={"fontWeight": 600}),
                html.Td(fmt_int(r["p1_p2"], lang)),
                html.Td(fmt_h(r["mttr_h"], lang)),
            ]))
        return fig, dbc.Table(
            [html.Thead(html.Tr([html.Th(t["col_app"]), html.Th(t["col_bu"]), html.Th(t["col_total30"]), html.Th("P1+P2"), html.Th(t["col_mttr"])]))]
            + [html.Tbody(rows)],
            hover=True, className="data-table", style={"marginBottom": 0}
        )
    except Exception as e:
        log.error("incidents tab failed: %s", e)
        return go.Figure(), html.Div(t["error"].format(e=e))


# ---------------------------------------------------------------------------
# Costs tab
# ---------------------------------------------------------------------------


@callback(
    Output("cost-kpi-row", "children"),
    Output("g-cost-trend", "figure"),
    Output("g-cost-bu", "figure"),
    Output("t-cost-services", "children"),
    Input("main-tabs", "active_tab"),
    State("lang-store", "data"),
)
def render_costs(active, lang):
    if active != "tab-costs":
        return no_update, no_update, no_update, no_update
    lang = lang_of(lang)
    t = tr(lang)
    try:
        trend = data.cost_by_provider_day()
        bu = data.cost_by_bu_30d()
        srv = data.cost_top_services_30d(10)

        # Normalize the day column to pandas Timestamp for safe comparison
        trend = trend.copy()
        trend["d"] = pd.to_datetime(trend["d"])
        today = pd.Timestamp.today().normalize()
        total_30 = trend[trend["d"] >= (today - pd.Timedelta(days=30))]["cost_brl"].sum()
        total_60_30 = trend[(trend["d"] >= (today - pd.Timedelta(days=60))) &
                             (trend["d"] < (today - pd.Timedelta(days=30)))]["cost_brl"].sum()
        delta = ((total_30 - total_60_30) / total_60_30 * 100) if total_60_30 > 0 else 0
        delta_txt = _num(f"{delta:+.1f}", lang) + "%"

        provider_totals = trend.groupby("provider")["cost_brl"].sum().sort_values(ascending=False)
        kpis = [
            kpi_card(t["kpi_cost"], fmt_brl(total_30, lang), t["kpi_vs_prev"].format(d=delta_txt), "fa-cloud", BRAND_BLUE),
            kpi_card(t["kpi_top_provider"], provider_totals.index[0] if len(provider_totals) else "-",
                     fmt_brl(provider_totals.iloc[0], lang) if len(provider_totals) else "", "fa-aws", BRAND_AMBER),
            kpi_card(t["kpi_top_bu"], bu.iloc[0]["business_unit"] if not bu.empty else "-",
                     fmt_brl(bu.iloc[0]["cost_brl"], lang) if not bu.empty else "", "fa-building", BRAND_BLUE),
            kpi_card(t["kpi_bus"], fmt_int(len(bu), lang), t["kpi_bus_sub"], "fa-layer-group", BRAND_GREEN),
        ]

        fig_trend = px.area(
            trend, x="d", y="cost_brl", color="provider",
            color_discrete_sequence=["#FF9900", "#0089D6", "#4285F4"],
            labels={"d": "", "cost_brl": "BRL", "provider": ""},
        )
        fig_trend.update_layout(yaxis_tickformat=",.0f")
        fig_trend = style_fig(fig_trend, height=320)

        fig_bu = px.bar(
            bu.sort_values("cost_brl"), x="cost_brl", y="business_unit", orientation="h",
            labels={"cost_brl": "BRL", "business_unit": ""},
            color_discrete_sequence=[BRAND_RED],
        )
        fig_bu.update_traces(marker_color=BRAND_RED)
        fig_bu = style_fig(fig_bu, height=320)

        rows = []
        for _, r in srv.iterrows():
            rows.append(html.Tr([
                html.Td(r["provider"]),
                html.Td(r["service"]),
                html.Td(fmt_brl(r["cost_brl"], lang), style={"fontWeight": 600}),
            ]))
        srv_tbl = dbc.Table([
            html.Thead(html.Tr([html.Th(t["col_provider"]), html.Th(t["col_service"]), html.Th(t["col_cost30"])])),
            html.Tbody(rows),
        ], hover=True, className="data-table", style={"marginBottom": 0})

        return kpis, fig_trend, fig_bu, srv_tbl
    except Exception as e:
        log.error("costs tab failed: %s", e)
        return [html.Div(t["error"].format(e=e))], go.Figure(), go.Figure(), html.Div()


# ---------------------------------------------------------------------------
# SLA tab
# ---------------------------------------------------------------------------


@callback(
    Output("g-sla-trend", "figure"),
    Output("t-sla", "children"),
    Input("main-tabs", "active_tab"),
    State("lang-store", "data"),
)
def render_sla(active, lang):
    if active != "tab-sla":
        return no_update, no_update
    lang = lang_of(lang)
    t = tr(lang)
    try:
        tr_df = data.sla_trend()
        ov = data.sla_overview()

        if tr_df.empty:
            fig = go.Figure()
        else:
            fig = px.line(
                tr_df, x="d", y="availability_pct", color="service_name",
                labels={"d": "", "availability_pct": t["ax_avail"], "service_name": ""},
                color_discrete_sequence=[BRAND_BLUE, BRAND_RED, BRAND_GREEN, BRAND_AMBER],
            )
            fig.update_yaxes(range=[max(95, tr_df["availability_pct"].min() - 0.5), 100])
            fig = style_fig(fig, height=320)

        rows = []
        for _, r in ov.iterrows():
            avail = float(r["avail_30d"])
            target = float(r["target"])
            color = BRAND_GREEN if avail >= target else BRAND_RED
            rows.append(html.Tr([
                html.Td(r["service_name"], style={"fontWeight": 600}),
                html.Td(f"{fmt_dec(target, 2, lang)}%"),
                html.Td(f"{fmt_dec(avail, 3, lang)}%", style={"color": color, "fontWeight": 600}),
                html.Td(fmt_int(r["breach_days"], lang)),
                html.Td(f"{fmt_dec(r['lat_p95'], 0, lang)} ms"),
                html.Td(fmt_pct(r["error_rate"], 3, lang)),
            ]))
        tbl = dbc.Table([
            html.Thead(html.Tr([html.Th(t["col_service"]), html.Th(t["col_target"]), html.Th(t["col_avail"]),
                                 html.Th(t["col_breach"]), html.Th(t["col_lat"]), html.Th(t["col_error"])])),
            html.Tbody(rows),
        ], hover=True, className="data-table", style={"marginBottom": 0})

        return fig, tbl
    except Exception as e:
        log.error("sla tab failed: %s", e)
        return go.Figure(), html.Div(t["error"].format(e=e))


# ---------------------------------------------------------------------------
# Changes tab
# ---------------------------------------------------------------------------


@callback(Output("t-changes", "children"), Input("main-tabs", "active_tab"), State("lang-store", "data"))
def render_changes(active, lang):
    if active != "tab-changes":
        return no_update
    lang = lang_of(lang)
    t = tr(lang)
    try:
        ch = data.changes_by_team()
        rows = []
        for _, r in ch.iterrows():
            color = BRAND_GREEN if float(r["success_pct"]) >= 92 else (BRAND_AMBER if float(r["success_pct"]) >= 80 else BRAND_RED)
            rows.append(html.Tr([
                html.Td(r["owner_team"], style={"fontWeight": 600}),
                html.Td(fmt_int(r["total"], lang)),
                html.Td(fmt_int(r["ok"], lang)),
                html.Td(fmt_int(r["failed"], lang)),
                html.Td(fmt_int(r["rolled_back"], lang)),
                html.Td(fmt_pct(r["success_pct"], 1, lang), style={"color": color, "fontWeight": 600}),
            ]))
        return dbc.Table([
            html.Thead(html.Tr([html.Th(t["col_team"]), html.Th(t["col_total"]), html.Th(t["col_ok"]),
                                 html.Th(t["col_failed"]), html.Th(t["col_rollback"]), html.Th(t["col_success"])])),
            html.Tbody(rows),
        ], hover=True, className="data-table", style={"marginBottom": 0})
    except Exception as e:
        log.error("changes tab failed: %s", e)
        return html.Div(t["error"].format(e=e))


# ---------------------------------------------------------------------------
# Chat callbacks
# ---------------------------------------------------------------------------


def _chat_bubble_user(text: str):
    return html.Div(text, className="chat-bubble bubble-user")


def _last_user_bubble_text(messages: list) -> str:
    """Walk backward through chat-messages children and return the text of the
    last user bubble, used for de-duplication of repeated submissions."""
    if not messages:
        return ""
    for m in reversed(messages):
        # Each Dash component dict has shape {"props": {"className": ..., "children": ...}}
        if not isinstance(m, dict):
            continue
        props = m.get("props", {}) or {}
        cls = props.get("className", "") or ""
        if "bubble-user" in cls:
            child = props.get("children", "")
            if isinstance(child, str):
                return child
            if isinstance(child, list) and child and isinstance(child[0], str):
                return child[0]
            return ""
    return ""


def _chat_bubble_bot(elements, route: str):
    tag = html.Span(route, className=f"bubble-route-tag tag-{route}")
    children = [tag] if route else []
    if isinstance(elements, list):
        children.extend(elements)
    else:
        children.append(elements)
    return html.Div(children, className="chat-bubble bubble-bot")


def _humanize_col(name: str) -> str:
    """TOTAL_INCIDENTES_P1_LAST_30_DAYS -> 'Total incidentes p1 last 30 days'"""
    if not name:
        return ""
    s = name.replace("_", " ").strip().lower()
    return s[:1].upper() + s[1:] if s else s


def _format_metric_value(val, lang: str = "en") -> str:
    """Try to make raw values nicer: ints/floats with thousands separator."""
    if val is None:
        return "-"
    s = str(val).strip()
    try:
        if "." in s:
            return _num(f"{float(s):,.2f}", lang)
        return _num(f"{int(s):,}", lang)
    except (ValueError, TypeError):
        return s


def _format_response(resp: agent.CopilotResponse, lang: str = "en"):
    t = tr(lang)
    blocks = []
    if resp.ka:
        if resp.ka.error:
            blocks.append(html.Div(resp.ka.error, className="bubble-error"))
        else:
            blocks.append(dcc.Markdown(
                resp.ka.text,
                className="bubble-markdown",
                link_target="_blank",
            ))
    if resp.genie:
        if resp.genie.error:
            blocks.append(html.Div(resp.genie.error, className="bubble-error"))
        else:
            if resp.genie.text:
                blocks.append(dcc.Markdown(
                    resp.genie.text,
                    className="bubble-markdown",
                    link_target="_blank",
                    style={"marginTop": "6px"} if resp.ka else None,
                ))

            if resp.genie.has_table:
                cols = resp.genie.columns
                rows = resp.genie.rows[:50]
                # Single-value result -> render as a highlighted metric card
                # (much nicer than a one-cell table for "SELECT COUNT(*) ...")
                if len(cols) == 1 and len(rows) == 1:
                    blocks.append(html.Div([
                        html.Div(_humanize_col(cols[0]), className="metric-label"),
                        html.Div(_format_metric_value(rows[0][0], lang), className="metric-value"),
                    ], className="metric-card"))
                else:
                    # Regular table - humanize header names
                    blocks.append(html.Div(
                        dbc.Table([
                            html.Thead(html.Tr([html.Th(_humanize_col(c)) for c in cols])),
                            html.Tbody([
                                html.Tr([html.Td(_format_metric_value(c, lang)) for c in row])
                                for row in rows
                            ]),
                        ], hover=True, size="sm", className="data-table chat-table",
                           style={"marginBottom": 0}),
                        className="chat-table-wrap",
                    ))
            if resp.genie.sql:
                blocks.append(html.Details([
                    html.Summary(t["show_sql"], style={"fontSize": "11px", "color": "#667085",
                                                        "cursor": "pointer", "marginTop": "6px"}),
                    html.Div(resp.genie.sql, className="sql-block"),
                ]))
    if not blocks:
        blocks.append(html.Div(t["no_answer"], style={"color": "#98A2B3"}))
    return blocks


# ---------------------------------------------------------------------------
# Optimistic UI for the chat
#
# The chat callback that actually talks to Genie + KA can take 5-20s. We don't
# want the user to stare at a frozen UI during that time, so a clientside
# callback runs INSTANTLY on the same triggers and paints:
#   - The user bubble (in a separate "pending" area below chat-messages)
#   - A typing indicator with 3 bouncing dots
#   - Clears the input and shows the "fetching" message in the UI language
#
# The server callback then does the slow work, returns the FULL message list
# (including the user bubble) and the clientside reactively clears the
# pending area when chat-messages updates.
# ---------------------------------------------------------------------------

_CLIENT_SUGGESTIONS = json.dumps(SUGGESTIONS)
_CLIENT_FETCHING = json.dumps({code: T[code]["fetching"] for code in LANGS})

app.clientside_callback(
    """
    function(sendClicks, submitN, suggClicks, value, lang) {
        const SUG = """ + _CLIENT_SUGGESTIONS + """;
        const FETCHING = """ + _CLIENT_FETCHING + """;
        const ctx = window.dash_clientside.callback_context;
        const triggered = (ctx && ctx.triggered) || [];
        if (!triggered.length) return [window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];
        const propId = triggered[0].prop_id || "";
        const L = (lang === "pt") ? "pt" : "en";

        let question = null;
        if (propId.charAt(0) === "{") {
            if (!suggClicks || !suggClicks.some(c => (c || 0) > 0)) {
                return [window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];
            }
            try {
                const compIdStr = propId.slice(0, propId.lastIndexOf("."));
                const compId = JSON.parse(compIdStr);
                if (compId.type === "suggestion" && Number.isInteger(compId.index)) {
                    const labels = SUG[L];
                    if (compId.index >= 0 && compId.index < labels.length) {
                        question = labels[compId.index];
                    }
                }
            } catch (e) {
                return [window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];
            }
        } else {
            if (!value || !value.trim()) return [window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];
            question = value.trim();
        }
        if (!question) return [window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];

        const pendingChildren = [
            { namespace: "dash_html_components", type: "Div",
              props: { className: "chat-bubble bubble-user", children: question } },
            { namespace: "dash_html_components", type: "Div",
              props: {
                className: "chat-bubble bubble-bot typing-indicator-bubble",
                children: [{
                  namespace: "dash_html_components", type: "Div",
                  props: {
                    className: "typing-indicator",
                    children: [
                      {namespace:"dash_html_components", type:"Span", props:{className:"typing-dot"}},
                      {namespace:"dash_html_components", type:"Span", props:{className:"typing-dot"}},
                      {namespace:"dash_html_components", type:"Span", props:{className:"typing-dot"}},
                    ]
                  }
                }]
              } }
        ];

        setTimeout(() => {
            const c = document.querySelector('.chat-messages');
            if (c) c.scrollTop = c.scrollHeight;
        }, 0);

        return [pendingChildren, "", FETCHING[L]];
    }
    """,
    Output("chat-pending", "children"),
    Output("chat-input", "value", allow_duplicate=True),
    Output("chat-loading", "children", allow_duplicate=True),
    Input("chat-send", "n_clicks"),
    Input("chat-input", "n_submit"),
    Input({"type": "suggestion", "index": dash.ALL}, "n_clicks"),
    State("chat-input", "value"),
    State("lang-store", "data"),
    prevent_initial_call=True,
)


# When chat-messages updates (server finished), clear the pending bubble.
app.clientside_callback(
    """
    function(_messages) {
        return [];
    }
    """,
    Output("chat-pending", "children", allow_duplicate=True),
    Input("chat-messages", "children"),
    prevent_initial_call=True,
)


@callback(
    Output("chat-messages", "children"),
    Output("chat-input", "value"),
    Output("chat-loading", "children"),
    Output("chat-store", "data"),
    Input("chat-send", "n_clicks"),
    Input("chat-input", "n_submit"),
    Input({"type": "suggestion", "index": dash.ALL}, "n_clicks"),
    State("chat-input", "value"),
    State("chat-messages", "children"),
    State("chat-store", "data"),
    State("lang-store", "data"),
    prevent_initial_call=True,
)
def on_chat_send(n_clicks, n_submit, suggestion_clicks, value, current_messages, store, lang):
    lang = lang_of(lang)
    t = tr(lang)
    # Identify which input triggered this callback. Use ctx.triggered (raw)
    # because ctx.triggered_id can fail when a pattern-matching ID is involved
    # in some Dash versions / payload shapes.
    triggered_prop_id = ""
    try:
        triggered = ctx.triggered or []
        if triggered:
            triggered_prop_id = triggered[0].get("prop_id", "") or ""
        log.info("on_chat_send lang=%s triggered_prop_id=%r value=%r",
                 lang, triggered_prop_id, value)
    except Exception as e:
        log.warning("ctx.triggered unavailable: %s", e)

    question = None
    suggestions = SUGGESTIONS[lang]

    if triggered_prop_id.startswith("{"):
        # Pattern-matching id (suggestion). prop_id looks like:
        # '{"index":3,"type":"suggestion"}.n_clicks'.
        # Initial render also fires this callback with all-zero clicks, so we
        # ignore unless somebody actually clicked.
        if not any((c or 0) > 0 for c in (suggestion_clicks or [])):
            return no_update, no_update, "", no_update
        try:
            comp_id_str = triggered_prop_id.rsplit(".", 1)[0]
            comp_id = json.loads(comp_id_str)
            if comp_id.get("type") == "suggestion":
                idx = comp_id.get("index")
                if isinstance(idx, int) and 0 <= idx < len(suggestions):
                    question = suggestions[idx]
        except Exception as e:
            log.warning("could not parse suggestion id %r: %s", triggered_prop_id, e)
    else:
        # chat-send.n_clicks or chat-input.n_submit
        question = (value or "").strip()

    if not question:
        return no_update, no_update, "", no_update

    # De-dup: ignore if the same question was already the latest user bubble.
    try:
        last_user_text = _last_user_bubble_text(current_messages or [])
        if last_user_text and last_user_text.strip() == question:
            log.info("duplicate question, skipping: %r", question)
            return no_update, "", "", no_update
    except Exception:
        pass

    log.info("on_chat_send processing question=%r", question)

    msgs = list(current_messages or [])
    msgs.append(_chat_bubble_user(question))

    try:
        resp = agent.respond(
            question,
            ka_history=store.get("ka_history") if store else None,
            genie_conversation_id=store.get("genie_conversation_id") if store else None,
            lang=lang,
        )
    except Exception as e:
        log.error("agent.respond failed: %s\n%s", e, traceback.format_exc())
        msgs.append(_chat_bubble_bot(
            html.Div(t["unexpected"].format(e=e), className="bubble-error"),
            "RUNBOOK",
        ))
        return msgs, "", "", store

    msgs.append(_chat_bubble_bot(_format_response(resp, lang), resp.route))

    new_store = dict(store or {})
    if resp.ka:
        kah = list(new_store.get("ka_history") or [])
        kah.append({"role": "user", "content": question})
        kah.append({"role": "assistant", "content": resp.ka.text or ""})
        new_store["ka_history"] = kah[-12:]  # keep last 6 turns
    if resp.genie and resp.genie.conversation_id:
        new_store["genie_conversation_id"] = resp.genie.conversation_id

    return msgs, "", "", new_store


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.getenv("DATABRICKS_APP_PORT", os.getenv("PORT", "8080")))
    debug = os.getenv("APP_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
