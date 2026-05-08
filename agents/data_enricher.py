"""
agents/data_enricher.py — Arricchimento dati macro per i nuovi agenti specialisti V7.

Recupera dati che vanno oltre l'OHLCV:
- DXY (forza dollaro USA)
- VIX (indice paura Wall Street)
- US 10Y Yield (tassi obbligazioni USA)
- Fear & Greed Index (psicologia collettiva del mercato)
- Settori USA (ETF SPDR — dove vanno i capitali)
- Materie prime (prezzi e performance)
- FRED Macro Series: GDP, CPI, FEDFUNDS, DGS10, UNRATE, PCE (V7 — se OpenBB configurato)

Fonti: yfinance + alternative.me API (gratuiti) + FRED via OpenBB (V7, opzionale).
"""

import yfinance as yf
import requests
from loguru import logger
import Calibrazione


SECTOR_ETFS = {
    "XLF": "Financial",
    "XLK": "Technology",
    "XLE": "Energy",
    "XLU": "Utilities",
    "XLP": "Consumer Staples",
    "XLV": "Healthcare",
    "XLI": "Industrials",
}

COMMODITY_TICKERS = {
    "GC=F": "Gold",
    "SI=F": "Silver",
    "CL=F": "Oil WTI",
    "NG=F": "Natural Gas",
    "ZC=F": "Corn",
    "ZW=F": "Wheat",
    "HG=F": "Copper",
}


class DataEnricher:
    """
    Recupera dati macro complementari per IntermarketAgent, SentimentAgent, VolatilityAgent.
    Graceful fallback: se un dato non è disponibile, ritorna 'N/D' senza eccezioni.
    """

    @staticmethod
    def _safe_yf_fetch(ticker: str, period: str = "1mo") -> dict:
        """Fetch sicuro da yfinance. Ritorna dict vuoto se fallisce."""
        try:
            hist = yf.Ticker(ticker).history(period=period)
            if hist.empty:
                return {}
            close = hist["Close"]
            current = float(close.iloc[-1])
            prev = float(close.iloc[0])
            pct_change = (current - prev) / prev * 100
            return {
                "current": round(current, 2),
                "pct_change_period": round(pct_change, 2),
                "series": close,
            }
        except Exception as e:
            logger.warning(f"[DATA ENRICHER] yfinance {ticker}: {e}")
            return {}

    @staticmethod
    def _vix_regime(vix_val: float) -> str:
        if vix_val < 15:
            return "COMPIACENZA (< 15)"
        elif vix_val < 25:
            return "NORMALITÀ (15–25)"
        elif vix_val < 30:
            return "PAURA (25–30)"
        elif vix_val < 40:
            return "PANICO (30–40)"
        return "CRISI SISTEMICA (> 40)"

    @staticmethod
    def _dxy_trend(pct_change: float) -> str:
        if pct_change > 1.5:
            return "FORTE RIALZO"
        elif pct_change > 0.3:
            return "RIALZO MODERATO"
        elif pct_change > -0.3:
            return "LATERALE"
        elif pct_change > -1.5:
            return "RIBASSO MODERATO"
        return "FORTE RIBASSO"

    @classmethod
    def get_fear_greed(cls) -> dict:
        """Fear & Greed Index da alternative.me (gratuito, no auth)."""
        try:
            resp = requests.get(
                "https://api.alternative.me/fng/?limit=2&format=json",
                timeout=5
            )
            resp.raise_for_status()
            if not resp.text or not resp.text.strip():
                raise ValueError("Empty response body")
            data = resp.json()["data"]
            current = data[0]
            prev = data[1] if len(data) > 1 else current
            return {
                "value": int(current["value"]),
                "label": current["value_classification"],
                "prev_value": int(prev["value"]),
                "trend": "CRESCENTE" if int(current["value"]) > int(prev["value"]) else "DECRESCENTE",
            }
        except Exception as e:
            logger.warning(f"[DATA ENRICHER] Fear&Greed API: {e}")
            return {"value": None, "label": "N/D", "prev_value": None, "trend": "N/D"}

    @classmethod
    def get_macro_data(cls, asset_ticker: str = "", days: int = 30) -> dict:
        """
        Recupera tutti i dati macro necessari ai nuovi agenti.

        Returns:
            dict con chiavi: dxy, vix, us10y, fear_greed, sectors, commodities
        """
        logger.info("[DATA ENRICHER] Recupero dati macro arricchiti...")

        period_str = f"{days}d"

        # DXY (Indice Dollaro USA)
        dxy_data = cls._safe_yf_fetch("DX-Y.NYB", period=period_str)
        dxy = {
            "current": dxy_data.get("current", "N/D"),
            "pct_change": dxy_data.get("pct_change_period", 0),
            "trend": cls._dxy_trend(dxy_data.get("pct_change_period", 0)) if dxy_data else "N/D",
        }

        # VIX (Indice Paura Wall Street)
        vix_data = cls._safe_yf_fetch("^VIX", period="5d")
        vix_val = vix_data.get("current", None)
        vix = {
            "current": vix_val,
            "regime": cls._vix_regime(vix_val) if vix_val else "N/D",
            "pct_change": vix_data.get("pct_change_period", 0),
        }

        # US 10Y Yield (^TNX = CBOE 10-Year Treasury Note)
        us10y_data = cls._safe_yf_fetch("^TNX", period="5d")
        us10y = {
            "current": us10y_data.get("current", "N/D"),
            "pct_change": us10y_data.get("pct_change_period", 0),
        }

        # Fear & Greed
        fear_greed = cls.get_fear_greed()

        # Settori USA (ETF SPDR)
        sectors = {}
        for ticker, name in SECTOR_ETFS.items():
            d = cls._safe_yf_fetch(ticker, period=f"{min(days, 30)}d")
            if d:
                sectors[name] = {
                    "ticker": ticker,
                    "pct_change": d.get("pct_change_period", 0),
                }

        # Materie prime
        commodities = {}
        for ticker, name in COMMODITY_TICKERS.items():
            d = cls._safe_yf_fetch(ticker, period=f"{min(days, 30)}d")
            if d:
                commodities[name] = {
                    "ticker": ticker,
                    "current": d.get("current"),
                    "pct_change": d.get("pct_change_period", 0),
                }

        # --- FRED Macro Series (V7, opzionale) ---
        fred_data = {}
        if Calibrazione.FRED_ENABLED:
            try:
                from agents.openbb_fetcher import OpenBBFetcher
                fred_data = OpenBBFetcher.get_macro_series()
                logger.info(f"[DATA ENRICHER] FRED data: {len(fred_data)} serie recuperate")
            except Exception as e:
                logger.warning(f"[DATA ENRICHER] FRED fetch fallito: {e}")

        macro_data = {
            "dxy": dxy,
            "vix": vix,
            "us10y": us10y,
            "fear_greed": fear_greed,
            "sectors": sectors,
            "commodities": commodities,
            "asset_ticker": asset_ticker,
            "fred": fred_data,
        }

        logger.success(
            f"[DATA ENRICHER] Macro data pronto | "
            f"DXY: {dxy['current']} ({dxy['trend']}) | "
            f"VIX: {vix['current']} ({vix['regime']}) | "
            f"US10Y: {us10y['current']}% | "
            f"Fear&Greed: {fear_greed['value']} ({fear_greed['label']}) | "
            f"FRED series: {len(fred_data)}"
        )
        return macro_data

    @staticmethod
    def format_for_agent(macro_data: dict) -> str:
        """Formatta macro_data come stringa leggibile per il prompt LLM."""
        dxy = macro_data.get("dxy", {})
        vix = macro_data.get("vix", {})
        us10y = macro_data.get("us10y", {})
        fg = macro_data.get("fear_greed", {})
        sectors = macro_data.get("sectors", {})
        commodities = macro_data.get("commodities", {})

        sector_lines = "\n".join(
            f"  - {name}: {d.get('pct_change', 0):+.2f}%"
            for name, d in sorted(sectors.items(), key=lambda x: x[1].get("pct_change", 0), reverse=True)
        )
        commodity_lines = "\n".join(
            f"  - {name}: ${d.get('current', 'N/D')} ({d.get('pct_change', 0):+.2f}%)"
            for name, d in commodities.items()
        )

        fred = macro_data.get("fred", {})
        fred_section = ""
        if fred:
            try:
                from agents.openbb_fetcher import OpenBBFetcher
                fred_section = OpenBBFetcher.format_macro_series(fred)
            except Exception:
                pass

        dxy_pct = dxy.get('pct_change', 0)
        us10y_pct = us10y.get('pct_change', 0)

        return f"""
DATI MACRO ARRICCHITI (DataEnricher V7):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DXY (Forza Dollaro USA):
  Livello attuale: {dxy.get('current', 'N/D')}
  Variazione periodo: {dxy_pct:+.2f}%
  Trend: {dxy.get('trend', 'N/D')}
  [DXY alto = pressione su materie prime, oro e mercati emergenti]

VIX (Indice Paura Wall Street):
  Livello attuale: {vix.get('current', 'N/D')}
  Regime: {vix.get('regime', 'N/D')}
  [<15 = calma | 15-25 = normale | 25-30 = paura | 30-40 = panico | >40 = crisi]

US 10Y Treasury Yield (Tassi USA):
  Livello attuale: {us10y.get('current', 'N/D')}%
  Variazione: {us10y_pct:+.2f}%
  [Yield alto = pressione su azioni growth e oro]

Fear & Greed Index (Psicologia Mercato):
  Valore: {fg.get('value', 'N/D')}/100
  Classificazione: {fg.get('label', 'N/D')}
  Tendenza: {fg.get('trend', 'N/D')}
  [0-24 Paura Estrema | 25-44 Paura | 45-55 Neutro | 56-74 Avidità | 75-100 Avidità Estrema]
  [Contrarian: paura estrema = possibile fondo | avidità estrema = possibile top]

Settori USA — Performance Periodo (ordine decrescente):
{sector_lines or '  Dati non disponibili'}

Materie Prime — Prezzi e Performance:
{commodity_lines or '  Dati non disponibili'}
{fred_section}"""
