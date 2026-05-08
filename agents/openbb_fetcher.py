"""
agents/openbb_fetcher.py — Layer centralizzato OpenBB per dati finanziari V7.

Copre:
- FMP  : financial statements (3-statement), earnings calendar, analyst estimates,
         peer comparison, key metrics (EV/EBITDA, FCF yield)
- FRED : macro series (GDP, CPI, FEDFUNDS, DGS10, UNRATE, PCE)
- SEC  : filings EDGAR (10-K, 10-Q) — opzionale

Graceful fallback: se openbb non installato o API key assente, ritorna dict vuoto.
I caller usano il dict vuoto come "nessun dato disponibile" senza crash.

Installazione:
    pip install openbb openbb-fmp openbb-fred
    # Opzionale: pip install openbb-sec
"""

import os
import csv
import io
import requests
from datetime import date, timedelta
from typing import Optional
from loguru import logger

import Calibrazione

# ---------------------------------------------------------------------------
# Import OpenBB con graceful fallback
# ---------------------------------------------------------------------------
try:
    from openbb import obb as _obb
    _OBB_INSTALLED = True
except ImportError:
    _obb = None
    _OBB_INSTALLED = False
    logger.warning(
        "[OBB FETCHER] openbb non installato. "
        "Esegui: pip install openbb openbb-fmp openbb-fred"
    )


def _setup_credentials() -> tuple:
    """
    Configura credenziali OBB da Calibrazione in modo indipendente.
    Ritorna (fmp_ok, fred_ok): True per ogni provider configurato con successo.
    """
    if not _OBB_INSTALLED:
        return False, False
    fmp_key  = Calibrazione.FMP_API_KEY
    fred_key = Calibrazione.FRED_API_KEY
    fmp_ok = False
    fred_ok = False
    try:
        if fmp_key:
            _obb.user.credentials.fmp_api_key = fmp_key
            fmp_ok = True
        if fred_key:
            _obb.user.credentials.fred_api_key = fred_key
            fred_ok = True
        if fmp_ok or fred_ok:
            parts = (["FMP"] if fmp_ok else []) + (["FRED"] if fred_ok else [])
            logger.info(f"[OBB FETCHER] Credenziali configurate: {' + '.join(parts)}")
        else:
            logger.warning("[OBB FETCHER] Nessuna API key FMP/FRED trovata.")
    except Exception as e:
        logger.warning(f"[OBB FETCHER] Errore configurazione credenziali: {e}")
    return fmp_ok, fred_ok


# Setup al momento dell'import
_FMP_CREDENTIALS_OK, _FRED_CREDENTIALS_OK = _setup_credentials()
_CREDENTIALS_OK = _FMP_CREDENTIALS_OK or _FRED_CREDENTIALS_OK  # backward compat

# Flag granulari per ogni fonte — usa questi nei singoli metodi
FMP_READY  = _OBB_INSTALLED and _FMP_CREDENTIALS_OK  and Calibrazione.FMP_ENABLED
FRED_READY = _OBB_INSTALLED and _FRED_CREDENTIALS_OK and Calibrazione.FRED_ENABLED
# Flag aggregato — backward compat per chiamanti che usano OBB_READY direttamente
OBB_READY  = FMP_READY or FRED_READY


# ---------------------------------------------------------------------------
# EQUITY DETECTION — skip FMP equity endpoints for futures/forex/commodity
# ---------------------------------------------------------------------------

_FUTURES_SUFFIXES = {"=F", "-F"}
_COMMODITY_FUTURES = {
    "GC", "SI", "CL", "NG", "HG", "PL", "PA",   # metals + energy
    "ZC", "ZW", "ZS", "ZL", "ZM",                 # grains
    "ES", "NQ", "RTY", "YM", "VX",                # index futures
    "6E", "6B", "6J", "6A", "6C", "6S",           # FX futures
}

def _is_equity_ticker(ticker: str) -> bool:
    """False for futures (=F), known commodity symbols, or 6-char forex pairs."""
    t = ticker.upper().strip()
    if any(t.endswith(s) for s in _FUTURES_SUFFIXES):
        return False
    base = t.split("=")[0].split("-")[0].split(".")[0]
    if base in _COMMODITY_FUTURES:
        return False
    # Forex pairs: 6 alpha chars (EURUSD, GBPJPY, etc.)
    if len(base) == 6 and base.isalpha():
        return False
    return True


# ---------------------------------------------------------------------------
# FRED SERIES IDS di default
# ---------------------------------------------------------------------------
FRED_SERIES = {
    "GDPC1":    "PIL USA reale (miliardi $, chained 2017)",
    "CPIAUCNS": "CPI USA (inflazione, non stagionalizzato)",
    "FEDFUNDS": "Fed Funds Rate (%)",
    "DGS10":    "US 10Y Yield (%)",
    "UNRATE":   "Tasso Disoccupazione USA (%)",
    "PCE":      "Personal Consumption Expenditures",
    "PCEPI":    "PCE Price Index (inflazione Fed preferita)",
}

# Fallback IDs per serie che occasionalmente falliscono su FRED/OpenBB.
# Chiave = ID primario; valore = lista di ID alternativi da provare in ordine.
FRED_FALLBACKS = {
    "CPIAUCNS": ["CPIAUCSL", "CPILFESL"],  # SA version (same release); core CPI as last resort
    "DGS10":    ["GS10", "DFII10"],        # Weekly 10Y nominal; 10Y real yield as proxy
    "PCEPI":    ["PCEPILFE"],              # Core PCE (esclude food/energy), stesso provider
}


# ---------------------------------------------------------------------------
# ALPHA VANTAGE HELPERS — Fallback earnings calendar + EPS history
# Usati solo quando FMP restituisce dati vuoti (free tier premium limitation)
# ---------------------------------------------------------------------------

_AV_BASE_URL = "https://www.alphavantage.co/query"


def _av_get_earnings_calendar(ticker: str, av_key: str, days_ahead: int = 60) -> dict:
    """
    Alpha Vantage fallback: prossimi earnings dalla EARNINGS_CALENDAR API (CSV).
    Ritorna dict con 'next_earnings' e 'eps_consensus', oppure {} se non trovato.
    Free tier: 25 call/day, 5/min.
    """
    try:
        url = (
            f"{_AV_BASE_URL}?function=EARNINGS_CALENDAR"
            f"&symbol={ticker}&horizon=3month&apikey={av_key}"
        )
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        reader = csv.DictReader(io.StringIO(resp.text))
        today = date.today()
        cutoff = today + timedelta(days=days_ahead)
        for row in reader:
            sym = row.get("symbol", "").upper()
            report_date_str = row.get("reportDate", "").strip()
            if sym == ticker.upper() and report_date_str:
                try:
                    rdate = date.fromisoformat(report_date_str)
                    if today <= rdate <= cutoff:
                        est_raw = row.get("estimate", "").strip()
                        eps_est = float(est_raw) if est_raw else None
                        logger.info(
                            f"[OBB FETCHER] AV earnings_calendar {ticker}: "
                            f"{report_date_str} | EPS est: {eps_est}"
                        )
                        return {"next_earnings": report_date_str, "eps_consensus": eps_est}
                except ValueError:
                    pass
    except Exception as e:
        logger.warning(f"[OBB FETCHER] AV earnings_calendar {ticker}: {e}")
    return {}


def _av_get_earnings_history(ticker: str, av_key: str, limit: int = 4) -> list:
    """
    Alpha Vantage fallback: storico beat/miss da EARNINGS API (JSON quarterly).
    Ritorna lista di dict compatibili con format_earnings_calendar().
    """
    try:
        url = (
            f"{_AV_BASE_URL}?function=EARNINGS"
            f"&symbol={ticker}&apikey={av_key}"
        )
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        quarterly = data.get("quarterlyEarnings", [])
        result = []
        for rec in quarterly[:limit]:
            reported_raw  = rec.get("reportedEPS", "").strip()
            estimated_raw = rec.get("estimatedEPS", "").strip()
            result.append({
                "date":          rec.get("reportedDate", rec.get("fiscalDateEnding", "N/D")),
                "eps_actual":    float(reported_raw)  if reported_raw  and reported_raw  != "None" else None,
                "eps_estimated": float(estimated_raw) if estimated_raw and estimated_raw != "None" else None,
            })
        logger.info(f"[OBB FETCHER] AV earnings_history {ticker}: {len(result)} trimestri")
        return result
    except Exception as e:
        logger.warning(f"[OBB FETCHER] AV earnings_history {ticker}: {e}")
    return []


def _av_get_news_sentiment(ticker: str, av_key: str, limit: int = 10) -> list:
    """
    Alpha Vantage NEWS_SENTIMENT API — sentiment score per ticker su news recenti.
    Ritorna lista di dict con title, source, time_published, sentiment_score,
    sentiment_label, relevance_score. Oppure [] se fallisce.
    Free tier: 1 call per invocazione (conta quota 25/day).
    """
    try:
        url = (
            f"{_AV_BASE_URL}?function=NEWS_SENTIMENT"
            f"&tickers={ticker}&limit={limit}&apikey={av_key}"
        )
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        # AV restituisce errore come dict con chiave "Information" o "Note"
        if "Information" in data or "Note" in data:
            msg = data.get("Information") or data.get("Note", "")
            logger.warning(f"[OBB FETCHER] AV news_sentiment {ticker}: quota o limite: {msg}")
            return []

        feed = data.get("feed", [])
        result = []
        for item in feed[:limit]:
            # Estrai sentiment specifico per questo ticker
            ticker_sentiments = item.get("ticker_sentiment", [])
            t_score = None
            t_label = None
            t_relevance = None
            for ts in ticker_sentiments:
                if ts.get("ticker", "").upper() == ticker.upper():
                    try:
                        t_score = float(ts.get("ticker_sentiment_score", 0))
                        t_label = ts.get("ticker_sentiment_label", "Neutral")
                        t_relevance = float(ts.get("relevance_score", 0))
                    except (ValueError, TypeError):
                        pass
                    break

            result.append({
                "title":             item.get("title", ""),
                "source":            item.get("source", "N/D"),
                "time_published":    item.get("time_published", ""),
                "overall_score":     item.get("overall_sentiment_score"),
                "overall_label":     item.get("overall_sentiment_label", "Neutral"),
                "ticker_score":      t_score,
                "ticker_label":      t_label,
                "ticker_relevance":  t_relevance,
            })

        logger.info(f"[OBB FETCHER] AV news_sentiment {ticker}: {len(result)} articoli")
        return result

    except Exception as e:
        logger.warning(f"[OBB FETCHER] AV news_sentiment {ticker}: {e}")
    return []


# ---------------------------------------------------------------------------
# OPENBB FETCHER
# ---------------------------------------------------------------------------

class OpenBBFetcher:
    """
    Layer centralizzato per dati finanziari via OpenBB SDK.
    Tutti i metodi sono statici. Fallback silenzioso se OBB non disponibile.
    """

    # -----------------------------------------------------------------------
    # FINANCIAL STATEMENTS (FMP / SEC)
    # -----------------------------------------------------------------------

    @staticmethod
    def get_financial_statements(ticker: str, limit: int = 8) -> dict:
        """
        Recupera i 3 bilanci: income statement, balance sheet, cash flow.

        Args:
            ticker: simbolo Yahoo Finance (es. AAPL, MSFT)
            limit:  numero di periodi trimestrali da recuperare

        Returns:
            dict con chiavi 'income', 'balance', 'cashflow', 'metrics'
            Ogni valore è una lista di dict oppure [] se non disponibile.
        """
        if not FMP_READY:
            return {}
        if not _is_equity_ticker(ticker):
            return {}

        result = {}
        clean = ticker.split(".")[0].upper()  # rimuovi suffissi (.MI, ecc.)

        for name, method_path in [
            ("income",  "equity.fundamental.income"),
            ("balance", "equity.fundamental.balance"),
            ("cashflow","equity.fundamental.cash"),
            ("metrics", "equity.fundamental.metrics"),
        ]:
            try:
                # Naviga il path (es. obb.equity.fundamental.income)
                obj = _obb
                for part in method_path.split("."):
                    obj = getattr(obj, part)
                raw = obj(clean, provider="fmp", limit=limit)
                df = raw.to_df()
                result[name] = df.to_dict("records") if not df.empty else []
                logger.debug(f"[OBB FETCHER] {name} {clean}: {len(result[name])} periodi")
            except Exception as e:
                logger.warning(f"[OBB FETCHER] {name} {clean}: {e}")
                result[name] = []

        return result

    # -----------------------------------------------------------------------
    # EARNINGS CALENDAR (FMP)
    # -----------------------------------------------------------------------

    @staticmethod
    def get_earnings_calendar(ticker: str, days_ahead: int = 60) -> dict:
        """
        Recupera la data dei prossimi earnings e l'EPS consensus.

        Args:
            ticker:     simbolo
            days_ahead: finestra futura in giorni

        Returns:
            dict con chiavi 'next_earnings', 'eps_consensus', 'revenue_consensus',
            'history' (lista beat/miss ultimi 4 trimestri)
        """
        clean = ticker.split(".")[0].upper()
        result = {"next_earnings": None, "eps_consensus": None,
                  "revenue_consensus": None, "history": []}

        if not _is_equity_ticker(ticker):
            return result

        # --- FMP path (quando FMP_READY) ---
        if FMP_READY:
            # --- Calendario futuro ---
            try:
                today = date.today()
                end = today + timedelta(days=days_ahead)
                raw = _obb.equity.calendar.earnings(
                    start_date=today.isoformat(),
                    end_date=end.isoformat(),
                    provider="fmp"
                )
                df = raw.to_df()
                if not df.empty:
                    # Filtra per il ticker specifico
                    if "symbol" in df.columns:
                        df = df[df["symbol"].str.upper() == clean]
                    if not df.empty:
                        row = df.iloc[0].to_dict()
                        # FMP ritorna 'report_date'; fallback su varianti alternative
                        raw_date = (
                            row.get("report_date") or
                            row.get("date") or
                            row.get("reporting_date")
                        )
                        result["next_earnings"] = str(raw_date) if raw_date else None
                        result["eps_consensus"] = row.get("eps_consensus") or row.get("eps_estimated")
                        result["revenue_consensus"] = row.get("revenue_consensus") or row.get("revenue_estimated")
            except Exception as e:
                logger.warning(f"[OBB FETCHER] earnings_calendar {clean}: {e}")

            # --- Storico beat/miss (EPS storico) ---
            try:
                raw = _obb.equity.fundamental.historical_eps(clean, provider="fmp", limit=4)
                df = raw.to_df()
                if not df.empty:
                    result["history"] = df.to_dict("records")
            except Exception as e:
                logger.warning(f"[OBB FETCHER] earnings_history {clean}: {e}")

        # --- Fallback Alpha Vantage se FMP non ha restituito dati (o non disponibile) ---
        av_key     = getattr(Calibrazione, "ALPHA_VANTAGE_API_KEY", None)
        av_enabled = getattr(Calibrazione, "ALPHA_VANTAGE_ENABLED", False)

        if av_enabled and av_key:
            _no_date = not result["next_earnings"] or result["next_earnings"] in ("N/D", "None", "")
            if _no_date:
                logger.info(
                    f"[OBB FETCHER] FMP earnings calendar vuoto → "
                    f"fallback Alpha Vantage per {clean}"
                )
                av_cal = _av_get_earnings_calendar(clean, av_key, days_ahead)
                if av_cal:
                    result["next_earnings"] = av_cal.get("next_earnings")
                    # AV fornisce solo EPS consensus, non revenue → usa se FMP mancante
                    if result["eps_consensus"] is None:
                        result["eps_consensus"] = av_cal.get("eps_consensus")

            if not result["history"]:
                logger.info(
                    f"[OBB FETCHER] FMP earnings history vuoto → "
                    f"fallback Alpha Vantage per {clean}"
                )
                result["history"] = _av_get_earnings_history(clean, av_key)

        return result

    # -----------------------------------------------------------------------
    # ANALYST ESTIMATES (FMP)
    # -----------------------------------------------------------------------

    @staticmethod
    def get_analyst_estimates(ticker: str) -> dict:
        """
        Recupera consensus analisti: EPS forward, price target, revisioni.

        Returns:
            dict con chiavi 'consensus', 'price_targets', 'revisions'
        """
        if not FMP_READY:
            return {}
        if not _is_equity_ticker(ticker):
            return {}

        clean = ticker.split(".")[0].upper()
        result = {"consensus": {}, "price_targets": [], "revisions": []}

        # Consensus EPS + revenue forward
        try:
            raw = _obb.equity.estimates.consensus(clean, provider="fmp")
            df = raw.to_df()
            if not df.empty:
                result["consensus"] = df.iloc[0].to_dict()
        except Exception as e:
            logger.warning(f"[OBB FETCHER] estimates_consensus {clean}: {e}")

        # Price targets storici (ultimi 10)
        try:
            raw = _obb.equity.estimates.price_target(clean, provider="fmp")
            df = raw.to_df()
            if not df.empty:
                result["price_targets"] = df.head(10).to_dict("records")
        except Exception as e:
            logger.warning(f"[OBB FETCHER] price_target {clean}: {e}")

        # Revisioni stime (storico)
        try:
            raw = _obb.equity.estimates.historical(clean, provider="fmp", limit=8)
            df = raw.to_df()
            if not df.empty:
                result["revisions"] = df.to_dict("records")
        except Exception as e:
            logger.warning(f"[OBB FETCHER] estimates_historical {clean}: {e}")

        return result

    # -----------------------------------------------------------------------
    # PEER COMPARISON (FMP)
    # -----------------------------------------------------------------------

    @staticmethod
    def get_peer_comparison(ticker: str) -> dict:
        """
        Recupera comparable peers con metriche chiave per comps analysis.

        Returns:
            dict con 'peers' (lista ticker) e 'metrics' (dict ticker → metriche)
        """
        if not FMP_READY:
            return {}
        if not _is_equity_ticker(ticker):
            return {}

        clean = ticker.split(".")[0].upper()
        result = {"peers": [], "metrics": {}}

        # Lista peers
        try:
            raw = _obb.equity.compare.peers(clean, provider="fmp")
            df = raw.to_df()
            if not df.empty:
                # peers_list può essere in colonna 'peers' come lista o righe separate
                if "peers_list" in df.columns:
                    result["peers"] = df["peers_list"].tolist()
                elif "symbol" in df.columns:
                    result["peers"] = df["symbol"].tolist()
        except Exception as e:
            logger.warning(f"[OBB FETCHER] peers {clean}: {e}")

        # Metriche per ogni peer (limita a 5 per risparmio API)
        all_tickers = [clean] + result["peers"][:4]
        for sym in all_tickers:
            try:
                raw = _obb.equity.fundamental.metrics(sym, provider="fmp", limit=1)
                df = raw.to_df()
                if not df.empty:
                    result["metrics"][sym] = df.iloc[0].to_dict()
            except Exception as e:
                logger.warning(f"[OBB FETCHER] metrics {sym}: {e}")

        return result

    # -----------------------------------------------------------------------
    # FRED MACRO SERIES
    # -----------------------------------------------------------------------

    @staticmethod
    def get_macro_series(
        series_ids: Optional[list] = None,
        start_date: str = "2020-01-01"
    ) -> dict:
        """
        Recupera serie macro da FRED.

        Args:
            series_ids: lista ID FRED (default: GDP, CPI, FEDFUNDS, DGS10, UNRATE, PCEPI)
            start_date: data inizio formato YYYY-MM-DD

        Returns:
            dict: {series_id: {'description': str, 'latest': float, 'date': str,
                               'prev': float, 'change': float}}
        """
        if not FRED_READY:
            return {}

        if series_ids is None:
            series_ids = list(FRED_SERIES.keys())

        result = {}
        for sid in series_ids:
            # Prova il sid primario, poi i fallback se definiti
            candidates = [sid] + FRED_FALLBACKS.get(sid, [])
            fetched = False
            for candidate in candidates:
                try:
                    raw = _obb.economy.fred_series(
                        symbol=candidate,
                        provider="fred",
                        start_date=start_date
                    )
                    df = raw.to_df()
                    if df.empty:
                        continue
                    df = df.sort_index()
                    latest_val = float(df.iloc[-1].values[0])
                    prev_val   = float(df.iloc[-2].values[0]) if len(df) > 1 else latest_val
                    latest_date = str(df.index[-1].date()) if hasattr(df.index[-1], "date") else str(df.index[-1])
                    if candidate != sid:
                        logger.info(f"[OBB FETCHER] FRED {sid}: fallback → {candidate}")
                    result[sid] = {
                        "description": FRED_SERIES.get(sid, sid),
                        "latest":  round(latest_val, 4),
                        "prev":    round(prev_val, 4),
                        "change":  round(latest_val - prev_val, 4),
                        "date":    latest_date,
                    }
                    logger.debug(f"[OBB FETCHER] FRED {sid} ({candidate}): {latest_val} @ {latest_date}")
                    fetched = True
                    break
                except Exception as e:
                    if candidate == sid:
                        logger.warning(f"[OBB FETCHER] FRED {sid}: {e}")
                    else:
                        logger.debug(f"[OBB FETCHER] FRED {sid} fallback {candidate}: {e}")
            if not fetched:
                logger.warning(f"[OBB FETCHER] FRED {sid}: tutti i candidati falliti {candidates}")

        return result

    # -----------------------------------------------------------------------
    # EDGAR FILINGS (SEC) — opzionale
    # -----------------------------------------------------------------------

    @staticmethod
    def get_sec_filings(ticker: str, filing_type: str = "10-K", limit: int = 5) -> list:
        """
        Recupera filing SEC/EDGAR per il ticker (10-K, 10-Q, 8-K, ecc.).

        Returns:
            lista di dict con 'filing_date', 'type', 'link'
        """
        if not OBB_READY:
            return []

        clean = ticker.split(".")[0].upper()
        try:
            raw = _obb.regulators.sec.filings(clean, type=filing_type, provider="sec")
            df = raw.to_df()
            if df.empty:
                return []
            return df.head(limit).to_dict("records")
        except Exception as e:
            logger.warning(f"[OBB FETCHER] SEC filings {clean}: {e}")
            return []

    # -----------------------------------------------------------------------
    # FORMAT HELPERS — output stringa per prompt LLM
    # -----------------------------------------------------------------------

    @staticmethod
    def format_financial_statements(data: dict, ticker: str) -> str:
        """Formatta 3-statement come testo leggibile per il prompt."""
        if not data:
            return ""

        lines = [f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
                 f"FINANCIAL STATEMENTS — {ticker.upper()} (via FMP/OpenBB):"]

        def _fmt_val(v):
            if v is None:
                return "N/D"
            try:
                f = float(v)
                if abs(f) >= 1e9:
                    return f"{f/1e9:.2f}B"
                if abs(f) >= 1e6:
                    return f"{f/1e6:.1f}M"
                return f"{f:.2f}"
            except Exception:
                return str(v)

        # Income Statement (ultimi 2 periodi)
        income = data.get("income", [])
        if income:
            lines.append("\nINCOME STATEMENT (ultimi 2 periodi):")
            for rec in income[:2]:
                period = rec.get("date", rec.get("period", "N/D"))
                lines.append(
                    f"  [{period}] Revenue: {_fmt_val(rec.get('revenue'))} | "
                    f"Gross Profit: {_fmt_val(rec.get('gross_profit'))} | "
                    f"EBITDA: {_fmt_val(rec.get('ebitda'))} | "
                    f"Net Income: {_fmt_val(rec.get('net_income'))} | "
                    f"EPS: {_fmt_val(rec.get('eps'))}"
                )

        # Balance Sheet (ultimo periodo)
        balance = data.get("balance", [])
        if balance:
            rec = balance[0]
            period = rec.get("date", rec.get("period", "N/D"))
            lines.append(f"\nBALANCE SHEET [{period}]:")
            lines.append(
                f"  Total Assets: {_fmt_val(rec.get('total_assets'))} | "
                f"Total Liabilities: {_fmt_val(rec.get('total_liabilities_net_minority_interest', rec.get('total_liabilities')))} | "
                f"Total Debt: {_fmt_val(rec.get('total_debt'))} | "
                f"Cash: {_fmt_val(rec.get('cash_and_short_term_investments', rec.get('cash_and_equivalents')))} | "
                f"Equity: {_fmt_val(rec.get('stockholders_equity', rec.get('total_equity_gross_minority_interest')))}"
            )

        # Cash Flow (ultimo periodo)
        cashflow = data.get("cashflow", [])
        if cashflow:
            rec = cashflow[0]
            period = rec.get("date", rec.get("period", "N/D"))
            lines.append(f"\nCASH FLOW [{period}]:")
            lines.append(
                f"  Operating CF: {_fmt_val(rec.get('net_cash_provided_by_operating_activities', rec.get('operating_cash_flow')))} | "
                f"Capex: {_fmt_val(rec.get('capital_expenditure'))} | "
                f"Free Cash Flow: {_fmt_val(rec.get('free_cash_flow'))} | "
                f"Dividendi: {_fmt_val(rec.get('common_stock_dividend_paid', rec.get('dividends_paid')))}"
            )

        # Key Metrics (ultimo periodo)
        metrics = data.get("metrics", [])
        if metrics:
            rec = metrics[0]
            lines.append("\nKEY METRICS:")
            lines.append(
                f"  P/E: {_fmt_val(rec.get('pe_ratio'))} | "
                f"EV/EBITDA: {_fmt_val(rec.get('ev_to_ebitda', rec.get('enterprise_value_over_ebitda')))} | "
                f"FCF Yield: {_fmt_val(rec.get('free_cash_flow_yield'))} | "
                f"ROIC: {_fmt_val(rec.get('roic'))} | "
                f"Debt/Equity: {_fmt_val(rec.get('debt_to_equity'))}"
            )

        lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        return "\n".join(lines)

    @staticmethod
    def format_earnings_calendar(data: dict, ticker: str) -> str:
        """Formatta earnings calendar come testo per il prompt."""
        if not data:
            return ""

        source = "FMP + Alpha Vantage" if data.get("history") or data.get("next_earnings") else "FMP"
        lines = [f"\nEARNINGS CALENDAR — {ticker.upper()} (via {source}):"]

        if data.get("next_earnings"):
            lines.append(f"  Prossimi Earnings: {data['next_earnings']}")
        if data.get("eps_consensus") is not None:
            lines.append(f"  EPS Consensus: {data['eps_consensus']:.2f}")
        if data.get("revenue_consensus") is not None:
            rev = data["revenue_consensus"]
            try:
                f = float(rev)
                rev_str = f"{f/1e9:.2f}B" if abs(f) >= 1e9 else f"{f/1e6:.1f}M"
                lines.append(f"  Revenue Consensus: {rev_str}")
            except Exception:
                lines.append(f"  Revenue Consensus: {rev}")

        history = data.get("history", [])
        if history:
            lines.append("  Storico Beat/Miss (ultimi 4 trimestri):")
            for rec in history[:4]:
                eps_act  = rec.get("eps_actual", rec.get("actual_eps"))
                eps_est  = rec.get("eps_estimated", rec.get("estimated_eps"))
                period   = rec.get("date", rec.get("period_of_report", "N/D"))
                if eps_act is not None and eps_est is not None:
                    try:
                        surprise = (float(eps_act) - float(eps_est)) / abs(float(eps_est)) * 100
                        verdict = "BEAT" if surprise > 0 else "MISS"
                        lines.append(
                            f"    [{period}] EPS Actual: {float(eps_act):.2f} | "
                            f"Est: {float(eps_est):.2f} | {verdict} {surprise:+.1f}%"
                        )
                    except Exception:
                        pass

        return "\n".join(lines)

    @staticmethod
    def format_analyst_estimates(data: dict, ticker: str) -> str:
        """Formatta analyst estimates come testo per il prompt."""
        if not data:
            return ""

        lines = [f"\nANALYST ESTIMATES — {ticker.upper()} (via FMP):"]

        consensus = data.get("consensus", {})
        if consensus:
            lines.append(f"  EPS Forward Consensus: {consensus.get('eps_consensus_mean', 'N/D')}")
            lines.append(f"  Revenue Forward Consensus: {consensus.get('revenue_consensus_mean', 'N/D')}")

        pt = data.get("price_targets", [])
        if pt:
            targets = [r.get("price_target") for r in pt if r.get("price_target")]
            if targets:
                try:
                    avg_t = sum(float(t) for t in targets) / len(targets)
                    lines.append(f"  Price Target medio analisti (ultimi {len(targets)}): {avg_t:.2f}")
                    lines.append(f"  Range: {min(float(t) for t in targets):.2f} – {max(float(t) for t in targets):.2f}")
                except Exception:
                    pass
            # Ultime 3 revisioni
            lines.append("  Ultime revisioni price target:")
            for rec in pt[:3]:
                firm = rec.get("analyst_firm", rec.get("publisher_name", "N/D"))
                tgt  = rec.get("price_target", "N/D")
                action = rec.get("action", "")
                dt   = rec.get("published_date", rec.get("date", ""))
                lines.append(f"    [{dt}] {firm}: {tgt} {action}")

        revisions = data.get("revisions", [])
        if revisions:
            lines.append("  Trend revisioni EPS (ultimi periodi):")
            for rec in revisions[:4]:
                period = rec.get("date", "N/D")
                eps_up = rec.get("estimated_eps_plus", rec.get("eps_avg", "N/D"))
                lines.append(f"    [{period}] EPS Est: {eps_up}")

        return "\n".join(lines)

    @staticmethod
    def format_peer_comparison(data: dict, ticker: str) -> str:
        """Formatta peer comparison come testo per il prompt."""
        if not data or not data.get("metrics"):
            return ""

        lines = [f"\nPEER COMPARISON — {ticker.upper()} vs settore (via FMP):"]
        metrics = data.get("metrics", {})

        header = f"  {'Ticker':<8} {'P/E':>8} {'EV/EBITDA':>10} {'FCF Yield':>10} {'ROIC':>8} {'D/E':>8}"
        lines.append(header)
        lines.append("  " + "-" * 55)

        def _fv(v, pct=False):
            if v is None:
                return "N/D"
            try:
                f = float(v)
                return f"{f*100:.1f}%" if pct else f"{f:.1f}"
            except Exception:
                return str(v)

        for sym, m in metrics.items():
            marker = " ◄" if sym == ticker.split(".")[0].upper() else ""
            lines.append(
                f"  {sym:<8} "
                f"{_fv(m.get('pe_ratio')):>8} "
                f"{_fv(m.get('ev_to_ebitda', m.get('enterprise_value_over_ebitda'))):>10} "
                f"{_fv(m.get('free_cash_flow_yield'), pct=True):>10} "
                f"{_fv(m.get('roic'), pct=True):>8} "
                f"{_fv(m.get('debt_to_equity')):>8}"
                f"{marker}"
            )

        return "\n".join(lines)

    @staticmethod
    def format_macro_series(data: dict) -> str:
        """Formatta FRED macro series come testo per il prompt."""
        if not data:
            return ""

        lines = ["\nDATA MACRO FRED (Federal Reserve):"]
        for sid, d in data.items():
            change_sign = "▲" if d["change"] > 0 else ("▼" if d["change"] < 0 else "→")
            lines.append(
                f"  {d['description']}: {d['latest']} "
                f"{change_sign} ({d['change']:+.4f}) @ {d['date']}"
            )
        return "\n".join(lines)

    # -----------------------------------------------------------------------
    # NEWS SENTIMENT (Alpha Vantage) — ticker-level news sentiment scores
    # -----------------------------------------------------------------------

    @staticmethod
    def get_news_sentiment(ticker: str, limit: int = 10) -> list:
        """
        Recupera news recenti con sentiment score per ticker via Alpha Vantage.

        Args:
            ticker: simbolo equity (es. AAPL, MSFT)
            limit:  numero massimo articoli (default 10)

        Returns:
            lista di dict con title, source, time_published,
            ticker_score (-1.0→+1.0), ticker_label, ticker_relevance
            oppure [] se AV non configurata o fallisce.
        """
        av_key     = getattr(Calibrazione, "ALPHA_VANTAGE_API_KEY", None)
        av_enabled = getattr(Calibrazione, "ALPHA_VANTAGE_ENABLED", False)

        if not av_enabled or not av_key:
            return []
        if not _is_equity_ticker(ticker):
            return []

        clean = ticker.split(".")[0].split("=")[0].upper()
        return _av_get_news_sentiment(clean, av_key, limit=limit)

    @staticmethod
    def format_news_sentiment(data: list, ticker: str) -> str:
        """Formatta news sentiment come testo leggibile per il prompt LLM."""
        if not data:
            return ""

        # Calcola sentiment medio su articoli con score ticker disponibile
        scored = [d for d in data if d.get("ticker_score") is not None]
        avg_score = (
            sum(d["ticker_score"] for d in scored) / len(scored)
            if scored else None
        )

        # Label aggregata
        if avg_score is not None:
            if avg_score >= 0.35:
                agg_label = "Bullish"
            elif avg_score >= 0.15:
                agg_label = "Somewhat-Bullish"
            elif avg_score <= -0.35:
                agg_label = "Bearish"
            elif avg_score <= -0.15:
                agg_label = "Somewhat-Bearish"
            else:
                agg_label = "Neutral"
            agg_str = f"{agg_label} (score medio: {avg_score:+.2f})"
        else:
            agg_str = "N/D (nessun score ticker disponibile)"

        lines = [
            f"\nNEWS SENTIMENT — {ticker.upper()} (via Alpha Vantage, ultimi {len(data)} articoli):",
            f"  Sentiment Aggregato: {agg_str}",
            "  Articoli recenti:",
        ]

        for item in data[:5]:  # mostra max 5 nel prompt per non inflazionare context
            score  = item.get("ticker_score")
            label  = item.get("ticker_label", item.get("overall_label", "N/D"))
            rel    = item.get("ticker_relevance")
            source = item.get("source", "N/D")
            title  = item.get("title", "")[:120]  # tronca titoli lunghi
            ts     = item.get("time_published", "")[:8]  # YYYYMMDD

            score_str = f"{score:+.2f}" if score is not None else "N/D"
            rel_str   = f"{rel:.0%}" if rel is not None else ""
            lines.append(
                f"    [{ts}] [{label} {score_str}] {rel_str} {source}: {title}"
            )

        return "\n".join(lines)
