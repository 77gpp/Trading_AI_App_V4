import os
from dotenv import load_dotenv

load_dotenv()

# --- PROVIDER SELEZIONATO (Scegli tra 'gemma4', 'qwen' o 'gemini') ---
# 'gemma4'  = Gemma 4 locale su http://localhost:8080 (default, nessuna API key richiesta)
# 'qwen'    = Qwen 3 su Groq via API
# 'gemini'  = Google Gemini via API
LLM_PROVIDER = "qwen"

# --- CONFIGURAZIONE MODELLI ---
# Per Gemma 4 locale (tutti gli agent usano lo stesso modello)
GEMMA4_BASE_URL = "http://localhost:8080/v1"
MODEL_GEMMA4 = "gemma4"  # Nome del modello servito da localhost:8080

# Modelli per il provider attivo (LLM_PROVIDER in Calibrazione.py)
# Default: Gemma 4 locale su http://localhost:8080
MODEL_MACRO_EXPERT = "qwen/qwen3-32b"
MODEL_TECH_ORCHESTRATOR = "qwen/qwen3-32b"
MODEL_TECH_SPECIALISTS = "qwen/qwen3-32b"
# Modelli V8: 5 agenti plugin (1 per plugin financial-analysis)
MODEL_CORE_FINANCIAL      = "qwen/qwen3-32b"   # CoreFinancialAgent: DCF, comps, 3-statement, valuation
MODEL_EQUITY_RESEARCH     = "qwen/qwen3-32b"   # EquityResearchAgent: earnings, catalyst, thesis
MODEL_INVESTMENT_BANKING  = "qwen/qwen3-32b"   # InvestmentBankingAgent: M&A, deal flow, one-pager
MODEL_PRIVATE_EQUITY      = "qwen/qwen3-32b"   # PrivateEquityAgent: IC memo, DD, deal sourcing, KPI
MODEL_WEALTH_MANAGEMENT   = "qwen/qwen3-32b"   # WealthManagementAgent: R:R, sizing, rebalancing
# Modello per Skill Selector: senza thinking mode, ottimizzato per output JSON puro
MODEL_SKILL_SELECTOR = "llama-3.3-70b-versatile"
MODEL_KNOWLEDGE_SEARCH = "gemini-2.0-flash"  # Ricerca intelligente nei libri (Agentic Search)

# --- MODELLI ALTERNATIVI (remoti) ---
# Se vuoi usare provider remoti, commenta MODEL_* sopra e decommentali qui
# Qwen 3 su Groq
# MODEL_MACRO_EXPERT = "qwen/qwen3-32b"
# MODEL_TECH_ORCHESTRATOR = "qwen/qwen3-32b"
# MODEL_TECH_SPECIALISTS = "qwen/qwen3-32b"
# MODEL_SKILL_SELECTOR = "llama-3.3-70b-versatile"
# MODEL_KNOWLEDGE_SEARCH = "gemini-2.0-flash"

# --- THINKING MODE (solo per modelli Qwen 3 su Groq) ---
# True  = il modello ragiona in profondità prima di rispondere (più lento, analisi più ricca)
# False = ragionamento disabilitato (risposta diretta, più veloce, testo senza preamble inglese)
# Nota: il post-processing rimuove il preamble inglese anche con thinking attivo,
#       ma disabilitarlo elimina il problema alla radice.
QWEN_THINKING_ENABLED = True

# --- CONFIGURAZIONE TEMPERATURE ---
# 0.0 = Determinismo (nessuna casualità, ideale per estrazione dati e selezione tool)
# 0.7 = Default (bilanciato tra logica e creatività linguistica, ideale per report)
TEMPERATURE_KNOWLEDGE_SEARCH = 0  # Ricerca nei libri: precisione massima
TEMPERATURE_MACRO_EXPERT = 0.3  # Analisi Macro: deve saper argomentare
TEMPERATURE_TECH_ORCHESTRATOR = 0.3  # Orchestrator: gestione team equilibrata
TEMPERATURE_TECH_SPECIALISTS = 0.2  # Specialisti (Pattern, SR, etc.): analisi tecnica
TEMPERATURE_SKILL_SELECTOR = 0  # Scelta Strumenti: stabilità e ripetibilità
# Temperature agenti V7
TEMPERATURE_CORE_FINANCIAL     = 0.2   # CoreFinancialAgent: calcoli valutativi deterministici
TEMPERATURE_EQUITY_RESEARCH    = 0.2   # EquityResearchAgent: precisione eventi + catalyst
TEMPERATURE_INVESTMENT_BANKING = 0.3   # InvestmentBankingAgent: deal flow + ricerca M&A
TEMPERATURE_PRIVATE_EQUITY     = 0.2   # PrivateEquityAgent: IC memo + checklist pre-trade
TEMPERATURE_WEALTH_MANAGEMENT  = 0.2   # WealthManagementAgent: sizing + R:R precisi

# --- CONFIGURAZIONE STORAGE LOCALE ---
STORAGE_LOCATION = "local"
DATABASE_PATH = "storage/memory/trading_system.db"

# --- ATTIVAZIONE AGENTI (Metti True per attivare, False per disattivare) ---
AGENT_MACRO_ENABLED = True  # Analisi Notizie e Sentiment Globale
DEFAULT_PROJECTION_DAYS = 5  # Giorni di proiezione futura predefiniti (es. 30 giorni)
ALPACA_NEWS_LIMIT = 5000  # Numero massimo di notizie da scaricare da Alpaca Markets
DUCKDUCKGO_NEWS_LIMIT = 5000  # Numero massimo di risultati di ricerca da DuckDuckGo

# --- VOLUME AGENT: contesto da altri specialisti ---
# Numero massimo di caratteri per-specialista passati al Volume Agent
# come input da validare volumetricamente.
# None  = nessun limite (consigliato con Gemma4 locale: nessun rate limit)
# 8000  = ~1500-2000 token per specialista, sicuro con Groq qwen3-32b
# 1500  = valore legacy (tronca la maggior parte degli output → non consigliato)
VOLUME_AGENT_CHARS_PER_SPECIALIST = None  # None = nessun limite


AGENT_PATTERN_ENABLED = True  # Analisi Pattern Candele (Joe Ross/Nison)
AGENT_TREND_ENABLED = True  # Analisi Trend e Medie Mobili
AGENT_SR_ENABLED = True  # Analisi Supporti e Resistenze
AGENT_VOLUME_ENABLED = True  # Analisi Volumi (Wyckoff/VSA)

# --- V8: AGENTI PLUGIN (1 per plugin financial-analysis) ---
# Core Financial: DCF, comps, 3-statement, fair value, sensitivity analysis
AGENT_CORE_FINANCIAL_ENABLED      = True
# Equity Research: earnings, catalyst, morning note, thesis, analyst revisions
AGENT_EQUITY_RESEARCH_ENABLED     = True
# Investment Banking: M&A catalyst, deal flow, one-pager, merger model
AGENT_INVESTMENT_BANKING_ENABLED  = True
# Private Equity: IC memo, DD checklist, deal sourcing, KPI monitoring
AGENT_PRIVATE_EQUITY_ENABLED      = True
# Wealth Management: R:R, position sizing, scenario planning, rebalancing
AGENT_WEALTH_MANAGEMENT_ENABLED   = True

# --- PERCORSI LIBRERIE ---
SKILLS_LIBRARY_DIR = "skills_library"

# Skill per l'agente Macro Strategist
MACRO_SKILL_DIR = os.path.join(SKILLS_LIBRARY_DIR, "macro-strategist")

# Skill professionale per la sintesi del verdetto finale
# Contiene: decision-framework, risk-management, no-trade-filters
VERDICT_SKILL_DIR = os.path.join(SKILLS_LIBRARY_DIR, "trading-verdict-synthesizer")

# Skill per gli agenti del Technical Trading Desk:
# tutti e 4 gli specialisti (Pattern, Trend, SR, Volume) condividono gli stessi 6 libri.
# Ogni cartella contiene un SKILL.md con frontmatter Agno + contenuto del libro.
TECHNICAL_SKILLS_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "encyclopedia_of_chart_patterns"),         # Bulkowski
    os.path.join(SKILLS_LIBRARY_DIR, "japanese_candlestick_charting"),           # Nison
    os.path.join(SKILLS_LIBRARY_DIR, "joe_ross_daytrading"),                     # Joe Ross
    os.path.join(SKILLS_LIBRARY_DIR, "larry_williams_long_term_secrets"),        # L. Williams
    os.path.join(SKILLS_LIBRARY_DIR, "murphy_analisi_tecnica"),                  # Murphy
    os.path.join(SKILLS_LIBRARY_DIR, "technical_analysis_multiple_timeframes"),  # B. Shannon
]

# ---------------------------------------------------------------------------
# SKILL FINANZIARIE V7 — Anthropic financial-services (originali, non adattate)
# Le 5 skill homemade (financial_analyst, variance_analysis, financial_statements,
# financial_modeling, comparable_company_analysis) sono state ELIMINATE.
# Sostituite da skill originali Anthropic installate in FASE 0 del piano V7.
#
# ARCHITETTURA: MacroExpert usa DUE set separati (analizza vs verdetto).
# I 5 agenti V7 (MacroSector, Catalyst, Valuation, Risk, Screener) usano
# i propri subset dedicati definiti in FASE 1 del piano V7.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# MACRO EXPERT — due set lean, no overlap con agenti plugin V8
# ---------------------------------------------------------------------------

# self.agent → analizza() → Macro Sentiment
# Solo skill macro-specifiche; earnings/catalyst/thesis delegate a EquityResearch
MACRO_ANALIZZA_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "morning_note"),      # Struttura briefing macro
    os.path.join(SKILLS_LIBRARY_DIR, "sector_deep_dive"),  # Contesto macro settoriale
    os.path.join(SKILLS_LIBRARY_DIR, "earnings_preview"),  # Segnali forward-looking macro
    os.path.join(SKILLS_LIBRARY_DIR, "portfolio_monitoring"),  # Alert regime macro
]

# self.verdict_agent → sintetizza_verdetto() → Verdetto investment-grade
# Framework decisionale professionale; sizing delegate a WealthManagement
MACRO_VERDICT_SKILL_DIRS = [
    # trading-verdict-synthesizer già caricato via VERDICT_SKILL_DIR in agno_macro_expert.py — non duplicare
    os.path.join(SKILLS_LIBRARY_DIR, "conditional_setup_synthesis"),   # Setup condizionali NO TRADE con trigger prezzo+volume
    os.path.join(SKILLS_LIBRARY_DIR, "technical_analysis_multiple_timeframes"),  # Shannon: MTF hierarchy, staging, context alignment
    os.path.join(SKILLS_LIBRARY_DIR, "dd_meeting_prep"),               # No-trade filter + checklist
    os.path.join(SKILLS_LIBRARY_DIR, "ic_memo"),                       # Formato IC memo professionale
    os.path.join(SKILLS_LIBRARY_DIR, "returns_analysis"),              # Scenari R:R target
    os.path.join(SKILLS_LIBRARY_DIR, "presentation_template"),         # Output HTML strutturato
    os.path.join(SKILLS_LIBRARY_DIR, "financial_plan"),                # Scenari bull/base/bear
]

# ---------------------------------------------------------------------------
# AGENTI V8 — 1 agente per plugin financial-analysis, zero overlap skill
# ---------------------------------------------------------------------------

# Plugin CORE — Financial Analysis
CORE_FINANCIAL_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "dcf"),                  # DCF valuation
    os.path.join(SKILLS_LIBRARY_DIR, "3_statement_model"),    # Tre bilanci ufficiali
    os.path.join(SKILLS_LIBRARY_DIR, "comps"),                # Comparable company analysis
    os.path.join(SKILLS_LIBRARY_DIR, "lbo_model"),            # Buyout simulation
    os.path.join(SKILLS_LIBRARY_DIR, "excel_qc"),             # Verifica numeri modelli
    os.path.join(SKILLS_LIBRARY_DIR, "presentation_template"),# Report HTML formattato
    os.path.join(SKILLS_LIBRARY_DIR, "returns_analysis"),     # Sensitivity/scenario analysis
]

# Plugin ADD-ON — Equity Research
EQUITY_RESEARCH_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "earnings_analysis"),    # Beat/Miss/In Line ★★
    os.path.join(SKILLS_LIBRARY_DIR, "catalyst_tracker"),     # Catalyst calendar ★★
    os.path.join(SKILLS_LIBRARY_DIR, "morning_note"),         # Briefing mattutino ★★
    os.path.join(SKILLS_LIBRARY_DIR, "initiating_coverage"),  # Coverage initiation
    os.path.join(SKILLS_LIBRARY_DIR, "investment_thesis"),    # Thesis tracking
    os.path.join(SKILLS_LIBRARY_DIR, "idea_screener"),        # Idea generation
    os.path.join(SKILLS_LIBRARY_DIR, "estimate_revision"),    # Analyst revisions
    os.path.join(SKILLS_LIBRARY_DIR, "sector_deep_dive"),     # Sector analysis
    os.path.join(SKILLS_LIBRARY_DIR, "competitive_landscape"),# Competitor mapping
]

# Plugin ADD-ON — Investment Banking
INVESTMENT_BANKING_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "investment_proposal"),  # One-pager aziendale
    os.path.join(SKILLS_LIBRARY_DIR, "merger_model"),         # Impatto fusioni su prezzo
    os.path.join(SKILLS_LIBRARY_DIR, "buyer_list"),           # Potenziali acquirenti
    os.path.join(SKILLS_LIBRARY_DIR, "deal_tracker"),         # M&A in corso nel mercato
    os.path.join(SKILLS_LIBRARY_DIR, "deal_screening"),       # Screening deal flow
]

# Plugin ADD-ON — Private Equity
PRIVATE_EQUITY_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "deal_sourcing"),        # Ricerca per settore/paese
    os.path.join(SKILLS_LIBRARY_DIR, "dd_meeting_prep"),      # Checklist pre-trade
    os.path.join(SKILLS_LIBRARY_DIR, "ic_memo"),              # Tesi formale del trade
    os.path.join(SKILLS_LIBRARY_DIR, "portfolio_monitoring"), # KPI monitoring
    os.path.join(SKILLS_LIBRARY_DIR, "ai_readiness"),         # AI adoption scan
    os.path.join(SKILLS_LIBRARY_DIR, "value_creation_plan"),  # Leve operative margini
    os.path.join(SKILLS_LIBRARY_DIR, "unit_economics"),       # Sostenibilità SaaS/tech
]

# Plugin ADD-ON — Wealth Management
WEALTH_MANAGEMENT_SKILL_DIRS = [
    os.path.join(SKILLS_LIBRARY_DIR, "client_report"),        # P&L, rischio, posizioni
    os.path.join(SKILLS_LIBRARY_DIR, "financial_plan"),       # Scenari recessione/rally
    os.path.join(SKILLS_LIBRARY_DIR, "portfolio_rebalancing"),# Correzione pesi
    os.path.join(SKILLS_LIBRARY_DIR, "tax_loss_harvesting"),  # Ottimizzazione fiscale
]

# Nota: MACRO_SECTOR, CATALYST, VALUATION, RISK, SCREENER rimossi in V8 — plugin agents sostituiscono.

MACRO_LIBRARY_DIR = "macro_library"
BOOKS_DIR = "data/books"

# --- API KEYS ---
# Assicurati di aggiungere GROQ_API_KEY nel tuo file .env
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
ALPACA_API_KEY = os.getenv("ALPACA_API_KEY")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY")

# --- OPENBB DATA LAYER (V7) ---
# FMP: registrati su financialmodelingprep.com (free: 250 call/day)
# FRED: registrati su fred.stlouisfed.org (free, no limiti pratici)
FMP_API_KEY = os.getenv("FMP_API_KEY")
FRED_API_KEY = os.getenv("FRED_API_KEY")

# Abilita fonti dati in modo indipendente:
# FMP_ENABLED  = True se FMP_API_KEY presente → financial statements, earnings, peers, analyst estimates
# FRED_ENABLED = True se FRED_API_KEY presente → macro series (GDP, CPI, FEDFUNDS, DGS10, UNRATE, PCE)
# OPENBB_ENABLED = OR dei due → backward compat con codice legacy che controlla solo questo flag
FMP_ENABLED  = bool(FMP_API_KEY)
FRED_ENABLED = bool(FRED_API_KEY)
OPENBB_ENABLED = FMP_ENABLED or FRED_ENABLED

# Alpha Vantage: fallback per earnings calendar + EPS beat/miss history
# FMP free tier NON include earnings calendar → AV lo copre gratuitamente
# Free tier: 25 call/day, 5/min — usato SOLO come fallback quando FMP restituisce vuoto
# Registrati su: https://www.alphavantage.co/support/#api-key
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")
ALPHA_VANTAGE_ENABLED = bool(ALPHA_VANTAGE_API_KEY)

# --- CATALOGO MODELLI DISPONIBILI (per il frontend) ---
AVAILABLE_MODELS = {
    "gemma4":  ["gemma4"],
    "qwen":    ["qwen/qwen3-32b", "qwen/qwen3-8b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
    "gemini":  ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
}

def _provider_for_model(model: str) -> str:
    """Ritorna il provider corretto per un dato modello, cercando in AVAILABLE_MODELS."""
    for provider, models in AVAILABLE_MODELS.items():
        if model in models:
            return provider
    return LLM_PROVIDER  # fallback al provider globale

# --- CONFIGURAZIONE LLM PER-AGENTE ---
AGENT_LLM_CONFIG = {
    "macro_expert":      {"provider": _provider_for_model(MODEL_MACRO_EXPERT),      "model": MODEL_MACRO_EXPERT},
    "tech_orchestrator": {"provider": _provider_for_model(MODEL_TECH_ORCHESTRATOR), "model": MODEL_TECH_ORCHESTRATOR},
    "tech_specialists":  {"provider": _provider_for_model(MODEL_TECH_SPECIALISTS),  "model": MODEL_TECH_SPECIALISTS},
    "skill_selector":    {"provider": _provider_for_model(MODEL_SKILL_SELECTOR),    "model": MODEL_SKILL_SELECTOR},
    "knowledge_search":  {"provider": _provider_for_model(MODEL_KNOWLEDGE_SEARCH),  "model": MODEL_KNOWLEDGE_SEARCH},
    # V8 plugin agents (1 per plugin financial-analysis)
    "core_financial":      {"provider": _provider_for_model(MODEL_CORE_FINANCIAL),      "model": MODEL_CORE_FINANCIAL},
    "equity_research":     {"provider": _provider_for_model(MODEL_EQUITY_RESEARCH),     "model": MODEL_EQUITY_RESEARCH},
    "investment_banking":  {"provider": _provider_for_model(MODEL_INVESTMENT_BANKING),  "model": MODEL_INVESTMENT_BANKING},
    "private_equity":      {"provider": _provider_for_model(MODEL_PRIVATE_EQUITY),      "model": MODEL_PRIVATE_EQUITY},
    "wealth_management":   {"provider": _provider_for_model(MODEL_WEALTH_MANAGEMENT),   "model": MODEL_WEALTH_MANAGEMENT},
}
