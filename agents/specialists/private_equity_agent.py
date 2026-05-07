"""
agents/specialists/private_equity_agent.py — V8 PrivateEquityAgent.

Plugin: ADD-ON — Private Equity
Sostituisce: RiskAgent (V7) — fase checklist e IC memo
Focus: pre-trade due diligence, IC memo formale, deal sourcing,
       KPI monitoring, portfolio ops, value creation, unit economics.

Skill caricate: deal_sourcing, dd_meeting_prep, ic_memo,
                portfolio_monitoring, ai_readiness, value_creation_plan,
                unit_economics
"""

import os
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from loguru import logger
import Calibrazione
from agents.model_factory import get_model
from agents.openbb_fetcher import OpenBBFetcher, OBB_READY


class PrivateEquityAgent:
    """
    Plugin ADD-ON — Private Equity.

    Dominio esclusivo: due diligence pre-trade, IC memo professionale,
    deal sourcing per settore/paese, KPI monitoring portafoglio,
    value creation levers, unit economics per SaaS/tech.
    Non calcola Entry/SL/TP — valida la qualità della tesi con checklist PE.
    """

    def __init__(self):
        logger.info("[PRIVATE EQUITY] Inizializzazione...")

        llm = get_model(
            Calibrazione.MODEL_PRIVATE_EQUITY,
            temperature=Calibrazione.TEMPERATURE_PRIVATE_EQUITY,
            agent_name="private_equity"
        )

        storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            storage = SqliteDb(
                session_table="private_equity_agent_session",
                db_file=Calibrazione.DATABASE_PATH
            )

        skills = Skills(loaders=[
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.PRIVATE_EQUITY_SKILL_DIRS
        ])

        self.agent = Agent(
            name="Private Equity Analyst",
            model=llm,
            description=(
                "Sei un analista private equity specializzato in due diligence pre-trade, "
                "investment committee memo e KPI monitoring. Il tuo ruolo è validare la "
                "qualità della tesi di investimento con la disciplina rigorosa del PE. "
                "\n\nFramework che applichi:"
                "\n- IC MEMO (Investment Committee): struttura professionale della tesi: "
                "  Executive Summary, Investment Rationale, Key Risks, Return Profile, "
                "  Exit Strategy, Timeline. Standard utilizzato dai fondi istituzionali."
                "\n- DD CHECKLIST (Pre-Trade Due Diligence): 10 item sistemici prima di "
                "  ogni posizione rilevante: business quality, management, financials, "
                "  competitive moat, regulatory, macro, catalysts, valuation, timing, sizing."
                "\n- DEAL SOURCING: identifica asset nel settore con profilo rischio/rendimento "
                "  ottimale per lo screening. Filtri: settore, paese, dimensione, redditività."
                "\n- KPI MONITOR: alert su deterioramento fondamentale QoQ — margini, "
                "  revenue growth, churn (SaaS), FCF conversion, leverage."
                "\n- VALUE CREATION: identifica leve operative per migliorare i margini — "
                "  pricing power, cost reduction, geographic expansion, product mix."
                "\n- UNIT ECONOMICS (SaaS/tech): LTV/CAC >3x, Payback period <18 mesi, "
                "  Gross margin >60%, Rule of 40 (revenue growth% + EBITDA% ≥ 40)."
                "\n- AI READINESS: valuta adozione AI per aziende tech/digitali — "
                "  competitivo vantaggio o rischio di disruption."
                "\n\nSKILL DISPONIBILI — consulta per nome nei passi corrispondenti:"
                "\n- 'dd_meeting_prep': Pre-Trade Due Diligence checklist 10 item pass/fail (Step 1)"
                "\n- 'ic_memo': IC Memo formale Executive Summary/Rationale/Risks/Return/Exit (Step 2)"
                "\n- 'portfolio_monitoring': KPI alert deterioramento QoQ, FCF conversion (Step 3)"
                "\n- 'value_creation_plan': leve operative pricing/cost/expansion/product mix (Step 4)"
                "\n- 'unit_economics': LTV/CAC, Rule of 40, Payback per SaaS/tech (Step 5)"
                "\n- 'deal_sourcing': screening asset simili nel settore, filtri PE (Step 6)"
                "\n- 'ai_readiness': valutazione adozione AI, competitive advantage o disruption risk"
            ),
            instructions=[
                "STRUTTURA RISPOSTA OBBLIGATORIA — rispetta quest'ordine esatto: "
                "1. ## SINTESI OPERATIVA (PRIMA di tutto) "
                "2. ## Pre-Trade Due Diligence Checklist (10 item) "
                "3. ## IC Memo — Tesi Formale del Trade "
                "4. ## KPI Monitor e Value Creation Assessment "
                "5. ## Deal Sourcing — Opportunità nel Settore",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per primo, nessuno omessi): "
                "- **Bias PE**: Bullish (tesi solida) / Bearish (tesi debole) / Neutrale "
                "- **DD Score**: Superata (≥8/10) / Parziale (5-7/10) / Fallita (<5/10) "
                "- **Item Critico DD**: [item più debole della checklist] "
                "- **IC Memo Verdict**: Invest / Pass / Monitor "
                "- **Business Quality**: Alta / Media / Bassa "
                "- **Competitive Moat**: Forte / Moderato / Debole / N/D "
                "- **KPI Alert**: Sì [specificare deterioramento] / No "
                "- **Unit Economics**: Positivi / Negativi / N/A (non SaaS) "
                "- **AI Readiness**: Leader / Follower / Laggard / N/A "
                "- **Value Creation Levers**: [1-2 leve principali identificate] "
                "- **Qualità Segnale**: Alta / Media / Bassa "
                "- **Motivo Finale**: [2 frasi max, concrete] "
                "NON omettere nessun campo. NON scrivere altro prima di questa sezione.",

                "REGOLA IC MEMO: struttura sempre con: "
                "(1) Executive Summary in 3 bullet, "
                "(2) Investment Rationale — perché ora, (3) Key Risks top 3, "
                "(4) Return Profile — IRR scenario bull/base/bear, "
                "(5) Exit Strategy — catalyst di uscita.",

                "REGOLA DD CHECKLIST — valuta 10 item con pass/fail: "
                "□ Business model sostenibile e comprensibile "
                "□ Management track record verificabile "
                "□ Bilanci puliti (FCF positivo, no restatements) "
                "□ Competitive moat identificabile "
                "□ Regulatory risk basso o gestibile "
                "□ Macro regime supporta il settore "
                "□ Catalyst identificato e temporizzabile "
                "□ Valutazione giustificata da fondamentali "
                "□ Timing tecnico allineato con tesi fondamentale "
                "□ Liquidità sufficiente per la size pianificata",

                "REGOLA UNIT ECONOMICS: applica solo se asset è SaaS/tech. "
                "LTV/CAC <3x → scalabilità debole. Rule of 40 <30 → deterioramento.",

                "Per MATERIE PRIME: DD check su supply chain, geopolitica, capex ciclo. "
                "IC Memo basato su tesi macro e supply/demand gap.",

                "SKILL OBBLIGATORIE — consulta queste skill per nome nei rispettivi step: "
                "(1) 'dd_meeting_prep' → Step 1 DD checklist 10 item; "
                "(2) 'ic_memo' → Step 2 IC Memo formale; "
                "(3) 'portfolio_monitoring' → Step 3 KPI alert deterioramento; "
                "(4) 'value_creation_plan' → Step 4 leve value creation; "
                "(5) 'unit_economics' → Step 5 LTV/CAC Rule of 40 (se SaaS/tech); "
                "(6) 'deal_sourcing' → Step 6 opportunità settore; "
                "(7) 'ai_readiness' → valutazione AI advantage/disruption risk. "
                "Non saltare nessuna di queste invocazioni.",

                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            skills=skills,
            db=storage,
            num_history_messages=3,
            markdown=True,
        )
        logger.success(
            f"[PRIVATE EQUITY] Pronto con modello: {llm.id} | "
            f"Skills: {len(Calibrazione.PRIVATE_EQUITY_SKILL_DIRS)} caricati"
        )

    def analizza(self, data_summary: str, macro_sentiment: str = "Neutrale",
                 skills_guidance: str = "", macro_data: dict = None,
                 ticker: str = "", data_dict: dict = None) -> str:
        """
        Analisi PE: due diligence, IC memo, KPI monitoring, value creation.

        Args:
            data_summary:    OHLCV multi-timeframe
            macro_sentiment: Sentiment da AgnoMacroExpert (include livelli specialisti)
            skills_guidance: Focus skills (opzionale)
            macro_data:      Dict con dati macro da DataEnricher
            ticker:          Ticker dell'asset
            data_dict:       Dict OHLCV grezzo (compatibilità)
        """
        logger.info(f"[PRIVATE EQUITY] Avvio analisi per {ticker}...")

        macro_section = ""
        if macro_data:
            from agents.data_enricher import DataEnricher
            macro_section = DataEnricher.format_for_agent(macro_data)

        # --- Fondamentali aziendali (yfinance) + FMP + SEC ---
        from agents.specialists.core_financial_agent import (
            _fetch_fundamentals, _format_fundamentals, _is_commodity
        )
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
        obb_sec_section = ""
        if ticker:
            clean_ticker = ticker.split(".")[0].split("=")[0]
            if Calibrazione.FMP_ENABLED and not is_comm:
                try:
                    stmt_data = OpenBBFetcher.get_financial_statements(clean_ticker)
                    obb_statements_section = OpenBBFetcher.format_financial_statements(stmt_data, clean_ticker)
                except Exception as e:
                    logger.warning(f"[PRIVATE EQUITY] OBB statements {ticker}: {e}")
                try:
                    peers_data = OpenBBFetcher.get_peer_comparison(clean_ticker)
                    obb_peers_section = OpenBBFetcher.format_peer_comparison(peers_data, clean_ticker)
                except Exception as e:
                    logger.warning(f"[PRIVATE EQUITY] OBB peers {ticker}: {e}")
            if OBB_READY and not is_comm:
                try:
                    sec_data = OpenBBFetcher.get_sec_filings(clean_ticker, filing_type="10-K", limit=3)
                    if sec_data:
                        sec_lines = "\n".join(
                            f"  - {r.get('filing_date', 'N/D')}: {r.get('type', 'N/D')} {r.get('link', '')}"
                            for r in sec_data
                        )
                        obb_sec_section = f"\nSEC FILINGS (ultimi 10-K per DD):\n{sec_lines}"
                except Exception as e:
                    logger.warning(f"[PRIVATE EQUITY] SEC filings {ticker}: {e}")

        focus_section = f"\nFOCUS SKILLS:\n{skills_guidance}\n" if skills_guidance else ""

        prompt = f"""
ASSET: {ticker or 'Non specificato'}

DATI TECNICI (OHLCV Multi-Timeframe):
{data_summary}

{fund_section}
{obb_statements_section}
{obb_peers_section}
{obb_sec_section}

ANALISI DA ALTRI SPECIALISTI (usa per validare la tesi):
{macro_sentiment}
{macro_section}
{focus_section}
COMPITO — Private Equity Analysis:
1. Esegui la Pre-Trade Due Diligence Checklist completa (10 item) — pass/fail per ciascuno
2. Redigi un IC Memo formale con: Executive Summary, Investment Rationale, Key Risks,
   Return Profile (IRR bull/base/bear), Exit Strategy
3. Identifica KPI in deterioramento rispetto ai trimestri precedenti (se dati disponibili)
4. Valuta le leve di Value Creation: pricing power, cost cuts, M&A bolt-on, geographic expansion
5. Se asset SaaS/tech: calcola/stima Unit Economics (LTV/CAC, Rule of 40)
6. Deal sourcing: ci sono altri asset simili nel settore con profilo migliore?

ORDINE RISPOSTA OBBLIGATORIO:
1. ## SINTESI OPERATIVA — tutti i campi, PRIMA di qualsiasi altra sezione
2. ## Pre-Trade Due Diligence Checklist (10 item)
3. ## IC Memo — Tesi Formale del Trade
4. ## KPI Monitor e Value Creation Assessment
5. ## Deal Sourcing — Opportunità nel Settore

Non scrivere nulla prima della ## SINTESI OPERATIVA.
"""
        try:
            response = self.agent.run(prompt)
            if not response.content:
                logger.error("[PRIVATE EQUITY] Risposta vuota.")
                return "❌ ERRORE [Private Equity Agent]: risposta vuota dal modello."
            return response.content
        except Exception as e:
            logger.error(f"[PRIVATE EQUITY] Errore durante l'analisi: {e}")
            raise
