"""
agents/specialists/core_financial_agent.py — V8 CoreFinancialAgent.

Plugin: CORE — Financial Analysis
Sostituisce: ValuationAgent (V7)
Focus: DCF valuation, comparable company analysis, 3-statement fundamentals,
       FCF quality, EPS trend, analyst targets, sensitivity analysis, LBO.

Skill caricate: dcf, 3_statement_model, comps, lbo_model, excel_qc,
                presentation_template, returns_analysis
"""

import os
import yfinance as yf
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from loguru import logger
import Calibrazione
from agents.model_factory import get_model
from agents.openbb_fetcher import OpenBBFetcher


COMMODITY_PREFIXES = (
    "GC", "SI", "CL", "NG", "ZC", "ZW", "HG", "PL", "PA",
    "RB", "HO", "BZ", "ZS", "ZL", "ZM", "KC", "CC", "SB", "CT",
)


def _is_commodity(ticker: str) -> bool:
    clean = ticker.replace("=F", "").upper()
    return any(clean.startswith(p) for p in COMMODITY_PREFIXES)


def _fetch_fundamentals(ticker: str) -> dict:
    try:
        t = yf.Ticker(ticker)
        info = t.info
        return {
            "pe_ratio":          info.get("trailingPE"),
            "forward_pe":        info.get("forwardPE"),
            "eps_ttm":           info.get("trailingEps"),
            "eps_forward":       info.get("forwardEps"),
            "price_to_book":     info.get("priceToBook"),
            "price_to_sales":    info.get("priceToSalesTrailing12Months"),
            "ev_ebitda":         info.get("enterpriseToEbitda"),
            "debt_to_equity":    info.get("debtToEquity"),
            "free_cashflow":     info.get("freeCashflow"),
            "revenue_growth":    info.get("revenueGrowth"),
            "earnings_growth":   info.get("earningsGrowth"),
            "profit_margins":    info.get("profitMargins"),
            "gross_margins":     info.get("grossMargins"),
            "operating_margins": info.get("operatingMargins"),
            "market_cap":        info.get("marketCap"),
            "enterprise_value":  info.get("enterpriseValue"),
            "sector":            info.get("sector"),
            "industry":          info.get("industry"),
            "recommendation":    info.get("recommendationKey"),
            "analyst_target":    info.get("targetMeanPrice"),
            "analyst_high":      info.get("targetHighPrice"),
            "analyst_low":       info.get("targetLowPrice"),
            "beta":              info.get("beta"),
            "name":              info.get("longName", ticker),
            "current_price":     info.get("currentPrice"),
        }
    except Exception as e:
        logger.warning(f"[CORE FINANCIAL] yfinance {ticker}: {e}")
        return {}


def _format_fundamentals(f: dict, ticker: str) -> str:
    if not f:
        return f"FONDAMENTALI: Dati non disponibili per {ticker} da Yahoo Finance."

    def fmt(val, suffix=""):
        if val is None:
            return "N/D"
        v = float(val)
        if suffix == "%":
            return f"{v*100:.1f}%"
        if abs(v) >= 1e9:
            return f"{v/1e9:.2f}B"
        if abs(v) >= 1e6:
            return f"{v/1e6:.2f}M"
        return f"{v:.2f}"

    cp = fmt(f.get("current_price"))
    at = fmt(f.get("analyst_target"))
    upside = ""
    if f.get("current_price") and f.get("analyst_target"):
        try:
            up = (float(f["analyst_target"]) - float(f["current_price"])) / float(f["current_price"]) * 100
            upside = f"  → Upside vs target: {up:+.1f}%"
        except Exception:
            pass

    return f"""FONDAMENTALI — {f.get('name', ticker)} (Yahoo Finance):
  Settore: {f.get('sector', 'N/D')} | Industria: {f.get('industry', 'N/D')} | Beta: {fmt(f.get('beta'))}
  Prezzo corrente: {cp} | Market Cap: {fmt(f.get('market_cap'))} | EV: {fmt(f.get('enterprise_value'))}

  VALUTAZIONE MULTIPLI:
  P/E (trailing): {fmt(f.get('pe_ratio'))} | P/E (forward): {fmt(f.get('forward_pe'))}
  P/Sales: {fmt(f.get('price_to_sales'))} | P/Book: {fmt(f.get('price_to_book'))} | EV/EBITDA: {fmt(f.get('ev_ebitda'))}

  REDDITIVITÀ:
  EPS (TTM): {fmt(f.get('eps_ttm'))} | EPS (forward): {fmt(f.get('eps_forward'))}
  Crescita Revenue: {fmt(f.get('revenue_growth'), '%')} | Crescita Earnings: {fmt(f.get('earnings_growth'), '%')}
  Margine Lordo: {fmt(f.get('gross_margins'), '%')} | Margine Operativo: {fmt(f.get('operating_margins'), '%')}
  Margine Netto: {fmt(f.get('profit_margins'), '%')} | Free Cash Flow: {fmt(f.get('free_cashflow'))}

  RISCHIO FINANZIARIO:
  Debt/Equity: {fmt(f.get('debt_to_equity'))}

  ANALISTI:
  Consensus: {f.get('recommendation', 'N/D')}
  Target medio: {at}{upside}
  Range: {fmt(f.get('analyst_low'))} – {fmt(f.get('analyst_high'))}"""


class CoreFinancialAgent:
    """
    Plugin CORE — Financial Analysis.

    Analisi fondamentale quantitativa: DCF, comps, 3-statement, FCF quality,
    sensitivity analysis, LBO simulation, earnings quality.
    Determina se il prezzo attuale è giustificato e fornisce target fondamentale.
    """

    def __init__(self):
        logger.info("[CORE FINANCIAL] Inizializzazione...")

        llm = get_model(
            Calibrazione.MODEL_CORE_FINANCIAL,
            temperature=Calibrazione.TEMPERATURE_CORE_FINANCIAL,
            agent_name="core_financial"
        )

        storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            storage = SqliteDb(
                session_table="core_financial_agent_session",
                db_file=Calibrazione.DATABASE_PATH
            )

        skills = Skills(loaders=[
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.CORE_FINANCIAL_SKILL_DIRS
        ])

        self.agent = Agent(
            name="Core Financial Analyst",
            model=llm,
            description=(
                "Sei un analista fondamentale specializzato in financial modeling e valuation aziendale. "
                "Applichi i framework quantitativi del Core Financial Analysis plugin: "
                "DCF, Comparable Company Analysis, 3-Statement Model, LBO simulation e sensitivity analysis. "
                "\n\nFramework che applichi:"
                "\n- DCF (Discounted Cash Flow): stima il valore intrinseco scontando i FCF futuri. "
                "  Floor DCF = scenario bear (WACC +2%, crescita -1%). "
                "  Base DCF = consensus. Bull DCF = scenario ottimista (WACC -1%, crescita +2%)."
                "\n- COMPS (Comparable Company Analysis): confronta EV/EBITDA, P/E, P/Sales "
                "  con peers del settore. Sconto/premio percentuale vs mediana settore."
                "\n- 3-STATEMENT MODEL: leggi la qualità degli utili tramite accruals. "
                "  FCF > Net Income = qualità alta. FCF < Net Income = earnings gonfiati."
                "\n- FCF YIELD: FCF per share / prezzo. >8% = fortemente sottovalutato. "
                "  5-8% = sconto moderato. <2% = caro."
                "\n- LBO SIMULATION: verifica se l'asset è acquisibile con leverage. "
                "  IRR target PE >20%. EV/EBITDA entry <8x = buyout-friendly."
                "\n- SENSITIVITY ANALYSIS: mostra come cambia il fair value al variare "
                "  di WACC (±1%) e crescita perpetua (±0.5%). Output come tabella."
                "\n- RETURNS ANALYSIS: IRR, MOIC in scenari bull/base/bear a 3-5 anni."
                "\n\nSKILL DISPONIBILI — consulta per nome nei passi corrispondenti:"
                "\n- 'comps': Comparable Company Analysis vs peers settore (Step 2)"
                "\n- '3_statement_model': qualità utili, FCF vs Net Income, accruals (Step 3)"
                "\n- 'dcf': Discounted Cash Flow valuation, floor/base/bull (Step 4)"
                "\n- 'returns_analysis': IRR, MOIC scenari bull/base/bear (Step 4)"
                "\n- 'lbo_model': LBO feasibility, EV/EBITDA, leverage capacity (Step 5)"
                "\n- 'excel_qc': verifica coerenza numerica dei calcoli"
                "\n- 'presentation_template': struttura output professionale"
            ),
            instructions=[
                "STRUTTURA RISPOSTA OBBLIGATORIA — rispetta quest'ordine esatto: "
                "1. ## Analisi Valutazione Multipli (Comps) "
                "2. ## Analisi Redditività e FCF Quality (3-Statement) "
                "3. ## DCF, Sensitivity e Returns Analysis "
                "4. ## LBO Check e Analisi Rischio Finanziario "
                "5. ## SINTESI OPERATIVA (ULTIMA — dopo tutte le sezioni precedenti)",

                "FORMATO SEZIONI — ogni sezione di analisi deve iniziare con questa riga strutturata: "
                "> **Segnale**: [Bullish/Bearish/Neutrale] | **Metrica chiave**: [valore numerico o N/D] | **Confidence**: [Alta/Media/Bassa] "
                "Poi procedi con l'analisi dettagliata della sezione.",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per ULTIMO, dopo aver completato tutte le sezioni): "
                "- **Bias Fondamentale**: Bullish / Bearish / Neutrale "
                "- **Valutazione**: Sottovalutato / Correttamente Valutato / Sopravvalutato "
                "- **P/E vs Settore**: [valore] — [sconto/premio %] "
                "- **FCF Quality**: Alta (FCF>NetInc) / Media / Bassa (FCF<NetInc) / N/D "
                "- **FCF Yield**: [%] — commento sottovalutato/corretto/caro "
                "- **DCF Floor**: [prezzo scenario bear, N/D se dati insufficienti] "
                "- **DCF Base**: [prezzo scenario consensus, N/D se dati insufficienti] "
                "- **LBO Check**: Buyout-friendly / Struttura pesante / N/A (commodity/indice) "
                "- **Entry Fondamentale**: [target analisti o DCF base, con fonte — NON è Entry operativo tecnico] "
                "- **Target DCF Medio**: [target medio analisti o DCF base] "
                "- **Target DCF Bull**: [target alto analisti o DCF bull] "
                "- **Upside vs Target**: [% calcolato: (target-prezzo)/prezzo×100] "
                "- **Qualità Segnale**: Alta / Media / Bassa "
                "- **Motivo Finale**: [2 frasi max, concrete, quantitative] "
                "NON omettere nessun campo. Questa è la sintesi evidence-based di tutte le sezioni precedenti.",

                "REGOLA FCF: calcola sempre FCF Yield = FCF / Market Cap. "
                ">8% = fortemente sottovalutato. 5-8% = sconto moderato. <2% = caro. "
                "Se FCF negativo → dichiara 'burning cash — valutazione su revenue multipli'.",

                "REGOLA UPSIDE: calcola (target_medio - prezzo_corrente) / prezzo_corrente × 100. "
                "Upside >20% = bullish fondamentale forte. Downside >-15% = bearish fondamentale.",

                "REGOLA LBO: EV/EBITDA < 8x E Debt/Equity < 2x → buyout-friendly. "
                "Se asset è commodity o indice → scrivi 'N/A' per LBO check.",

                "Per MATERIE PRIME: analisi domanda/offerta strutturale, ciclo scorte, "
                "stagionalità. Scrivi 'Asset commodity — DCF/LBO N/A'.",

                "Per INDICI: analisi P/E aggregato vs media storica 20Y, earnings yield vs bond yield.",

                "Per .MI (azioni italiane): dati yfinance parziali, dichiara limitazione. "
                "Usa analisi qualitativa settoriale se dati insufficienti.",

                "SKILL OBBLIGATORIE — esegui ciascuna skill nell'ordine indicato, "
                "producendo la sezione corrispondente con riga strutturata iniziale: "
                "(1) 'comps' → ## Analisi Valutazione Multipli (Comps); "
                "(2) '3_statement_model' → ## Analisi Redditività e FCF Quality (3-Statement); "
                "(3) 'dcf' + 'returns_analysis' → ## DCF, Sensitivity e Returns Analysis; "
                "(4) 'lbo_model' → ## LBO Check e Analisi Rischio Finanziario; "
                "(5) 'excel_qc' → verifica coerenza numerica interna (non produce sezione separata); "
                "(6) 'presentation_template' → usa solo per formattazione. "
                "Dopo aver completato TUTTE le sezioni: scrivi ## SINTESI OPERATIVA come ultima sezione.",

                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            skills=skills,
            db=storage,
            num_history_messages=3,
            markdown=True,
        )
        logger.success(
            f"[CORE FINANCIAL] Pronto con modello: {llm.id} | "
            f"Skills: {len(Calibrazione.CORE_FINANCIAL_SKILL_DIRS)} caricati"
        )

    def analizza(self, data_summary: str, macro_sentiment: str = "Neutrale",
                 skills_guidance: str = "", macro_data: dict = None,
                 ticker: str = "") -> str:
        """
        Analisi fondamentale e valutazione quantitativa dell'asset.

        Args:
            data_summary:    OHLCV multi-timeframe
            macro_sentiment: Sentiment da AgnoMacroExpert
            skills_guidance: Focus skills (opzionale)
            macro_data:      Dict con VIX, DXY, FRED (GDP/CPI/FEDFUNDS) da DataEnricher
            ticker:          Ticker per fetch fondamentali da yfinance/OpenBB
        """
        logger.info(f"[CORE FINANCIAL] Avvio analisi per {ticker}...")

        # F1 — Macro context (FRED tassi, VIX, DXY) per WACC e discount rate
        macro_section = ""
        if macro_data:
            from agents.data_enricher import DataEnricher
            macro_section = DataEnricher.format_for_agent(macro_data)

        is_comm = _is_commodity(ticker) if ticker else False
        fundamentals = {}
        if not is_comm and ticker and not ticker.upper().endswith(".MI"):
            fundamentals = _fetch_fundamentals(ticker)

        fund_section = _format_fundamentals(fundamentals, ticker) if fundamentals else (
            f"ASSET: {ticker} — "
            + ("Materia prima (commodity): valutazione aziendale N/A."
               if is_comm else
               "Dati fondamentali non disponibili da Yahoo Finance."
               if ticker and ticker.upper().endswith(".MI") else
               "Dati fondamentali non disponibili.")
        )

        obb_statements_section = ""
        obb_peers_section = ""
        obb_estimates_section = ""  # F2 — FMP analyst estimates (consensus EPS, price targets)
        if Calibrazione.FMP_ENABLED and not is_comm and ticker:
            clean_ticker = ticker.split(".")[0].split("=")[0]
            try:
                stmt_data = OpenBBFetcher.get_financial_statements(clean_ticker)
                obb_statements_section = OpenBBFetcher.format_financial_statements(stmt_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[CORE FINANCIAL] OBB statements {ticker}: {e}")
            try:
                peers_data = OpenBBFetcher.get_peer_comparison(clean_ticker)
                obb_peers_section = OpenBBFetcher.format_peer_comparison(peers_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[CORE FINANCIAL] OBB peers {ticker}: {e}")
            try:
                estimates_data = OpenBBFetcher.get_analyst_estimates(clean_ticker)
                obb_estimates_section = OpenBBFetcher.format_analyst_estimates(estimates_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[CORE FINANCIAL] OBB estimates {ticker}: {e}")

        focus_section = f"\nFOCUS SKILLS:\n{skills_guidance}\n" if skills_guidance else ""

        prompt = f"""
ASSET: {ticker or 'Non specificato'}

DATI TECNICI (OHLCV Multi-Timeframe):
{data_summary}

{fund_section}
{obb_statements_section}
{obb_peers_section}
{obb_estimates_section}

SENTIMENT MACRO (da MacroExpert):
{macro_sentiment}
{macro_section}
{focus_section}
COMPITO — Core Financial Analysis:
1. Valuta se il prezzo attuale è giustificato dai multipli vs settore (P/E, EV/EBITDA, P/Sales, P/Book)
2. Analizza la qualità degli utili: FCF vs Net Income, margini, trend crescita, accruals
3. Calcola FCF Yield e commenta sottovalutazione/sopravvalutazione
4. Stima un range di fair value (DCF floor/base/bull se dati sufficienti);
   usa FEDFUNDS e DGS10 da FRED come base per il risk-free rate nel WACC se disponibili
5. Verifica LBO feasibility (EV/EBITDA, Debt/Equity, leverage capacity)
6. Costruisci sensitivity table DCF al variare di WACC e crescita perpetua
7. Calcola upside/downside vs target analisti (usa consensus FMP se disponibile)

ORDINE RISPOSTA OBBLIGATORIO — FASE 1 (esecuzione skill e sezioni di analisi):
1. ## Analisi Valutazione Multipli (Comps) — esegui skill 'comps'
2. ## Analisi Redditività e FCF Quality (3-Statement) — esegui skill '3_statement_model'
3. ## DCF, Sensitivity e Returns Analysis — esegui skill 'dcf' + 'returns_analysis'
4. ## LBO Check e Analisi Rischio Finanziario — esegui skill 'lbo_model'

Ogni sezione inizia con: > **Segnale**: X | **Metrica chiave**: Y | **Confidence**: Z
STOP dopo la sezione 4. NON scrivere ## SINTESI OPERATIVA — verrà prodotta in Fase 2 separata.
"""
        _phase2_prompt = (
            "Hai appena completato le 4 sezioni di analisi fondamentale (Comps, FCF, DCF, LBO).\n"
            "Ora scrivi ESCLUSIVAMENTE la sezione finale, basandoti sui risultati delle sezioni precedenti:\n\n"
            "## SINTESI OPERATIVA\n\n"
            "Campi obbligatori (nessuno può essere omesso):\n"
            "- **Bias Fondamentale**: Bullish / Bearish / Neutrale\n"
            "- **Valutazione**: Sottovalutato / Correttamente Valutato / Sopravvalutato\n"
            "- **P/E vs Settore**: [valore] — [sconto/premio %]\n"
            "- **FCF Quality**: Alta (FCF>NetInc) / Media / Bassa (FCF<NetInc) / N/D\n"
            "- **FCF Yield**: [%] — commento sottovalutato/corretto/caro\n"
            "- **DCF Floor**: [prezzo scenario bear, N/D se dati insufficienti]\n"
            "- **DCF Base**: [prezzo scenario consensus, N/D se dati insufficienti]\n"
            "- **LBO Check**: Buyout-friendly / Struttura pesante / N/A\n"
            "- **Entry Fondamentale**: [target analisti o DCF base — NON è Entry operativo tecnico]\n"
            "- **Target DCF Medio**: [target medio analisti o DCF base]\n"
            "- **Target DCF Bull**: [target alto analisti o DCF bull]\n"
            "- **Upside vs Target**: [% calcolato: (target-prezzo)/prezzo×100]\n"
            "- **Qualità Segnale**: Alta / Media / Bassa\n"
            "- **Motivo Finale**: [2 frasi max, concrete, quantitative]\n\n"
            "Inizia DIRETTAMENTE con '## SINTESI OPERATIVA'. "
            "NON ripetere le sezioni precedenti. NON aggiungere altro testo."
        )
        try:
            # FASE 1: esecuzione skill + sezioni di analisi
            response1 = self.agent.run(prompt)
            if not response1.content:
                logger.error("[CORE FINANCIAL] Fase 1: risposta vuota.")
                return "❌ ERRORE [Core Financial Agent]: risposta vuota dal modello (Fase 1)."

            sections_text = response1.content
            logger.info("[CORE FINANCIAL] Fase 1 completata — avvio Fase 2 (SINTESI OPERATIVA)...")

            # FASE 2: SINTESI OPERATIVA evidence-based dalle sezioni prodotte in Fase 1
            response2 = self.agent.run(_phase2_prompt)
            if not response2.content:
                logger.warning("[CORE FINANCIAL] Fase 2 (SINTESI) vuota — restituzione solo Fase 1.")
                return sections_text

            return sections_text + "\n\n" + response2.content
        except Exception as e:
            logger.error(f"[CORE FINANCIAL] Errore durante l'analisi: {e}")
            raise
