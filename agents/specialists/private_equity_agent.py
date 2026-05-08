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
                "1. ## Pre-Trade Due Diligence Checklist (10 item) "
                "2. ## IC Memo — Tesi Formale del Trade "
                "3. ## KPI Monitor e Value Creation Assessment "
                "4. ## Deal Sourcing — Opportunità nel Settore "
                "5. ## SINTESI OPERATIVA (ULTIMA — dopo tutte le sezioni precedenti)",

                "FORMATO SEZIONI — ogni sezione di analisi deve iniziare con questa riga strutturata: "
                "> **Segnale**: [Bullish/Bearish/Neutrale] | **Metrica chiave**: [valore o N/D] | **Confidence**: [Alta/Media/Bassa] "
                "Poi procedi con l'analisi dettagliata della sezione.",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per ULTIMO, dopo aver completato tutte le sezioni): "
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
                "NON omettere nessun campo. Questa è la sintesi evidence-based di tutte le sezioni precedenti.",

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

                "SKILL OBBLIGATORIE — esegui ciascuna skill nell'ordine indicato, "
                "producendo la sezione corrispondente con riga strutturata iniziale: "
                "(1) 'dd_meeting_prep' → ## Pre-Trade Due Diligence Checklist (10 item); "
                "(2) 'ic_memo' → ## IC Memo — Tesi Formale del Trade; "
                "(3) 'portfolio_monitoring' + 'value_creation_plan' + 'unit_economics' + 'ai_readiness' → ## KPI Monitor e Value Creation Assessment; "
                "(4) 'deal_sourcing' → ## Deal Sourcing — Opportunità nel Settore. "
                "Dopo aver completato TUTTE le sezioni: scrivi ## SINTESI OPERATIVA come ultima sezione.",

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

ORDINE RISPOSTA OBBLIGATORIO — FASE 1 (esecuzione skill e sezioni di analisi):
1. ## Pre-Trade Due Diligence Checklist (10 item) — esegui skill 'dd_meeting_prep'
2. ## IC Memo — Tesi Formale del Trade — esegui skill 'ic_memo'
3. ## KPI Monitor e Value Creation Assessment — esegui skill 'portfolio_monitoring' + 'value_creation_plan' + 'unit_economics' + 'ai_readiness'
4. ## Deal Sourcing — Opportunità nel Settore — esegui skill 'deal_sourcing'

Ogni sezione inizia con: > **Segnale**: X | **Metrica chiave**: Y | **Confidence**: Z
STOP dopo la sezione 4. NON scrivere ## SINTESI OPERATIVA — verrà prodotta in Fase 2 separata.
"""
        _phase2_prompt = (
            "Hai appena completato le 4 sezioni di analisi private equity "
            "(Due Diligence Checklist, IC Memo, KPI Monitor, Deal Sourcing).\n"
            "Ora scrivi ESCLUSIVAMENTE la sezione finale, basandoti sui risultati delle sezioni precedenti:\n\n"
            "## SINTESI OPERATIVA\n\n"
            "Campi obbligatori (nessuno può essere omesso):\n"
            "- **Bias PE**: Bullish (tesi solida) / Bearish (tesi debole) / Neutrale\n"
            "- **DD Score**: Superata (≥8/10) / Parziale (5-7/10) / Fallita (<5/10)\n"
            "- **Item Critico DD**: [item più debole della checklist]\n"
            "- **IC Memo Verdict**: Invest / Pass / Monitor\n"
            "- **Business Quality**: Alta / Media / Bassa\n"
            "- **Competitive Moat**: Forte / Moderato / Debole / N/D\n"
            "- **KPI Alert**: Sì [specificare deterioramento] / No\n"
            "- **Unit Economics**: Positivi / Negativi / N/A (non SaaS)\n"
            "- **AI Readiness**: Leader / Follower / Laggard / N/A\n"
            "- **Value Creation Levers**: [1-2 leve principali identificate]\n"
            "- **Qualità Segnale**: Alta / Media / Bassa\n"
            "- **Motivo Finale**: [2 frasi max, concrete]\n\n"
            "Inizia DIRETTAMENTE con '## SINTESI OPERATIVA'. "
            "NON ripetere le sezioni precedenti. NON aggiungere altro testo."
        )
        try:
            # FASE 1: esecuzione skill + sezioni di analisi
            response1 = self.agent.run(prompt)
            if not response1.content:
                logger.error("[PRIVATE EQUITY] Fase 1: risposta vuota.")
                return "❌ ERRORE [Private Equity Agent]: risposta vuota dal modello (Fase 1)."

            sections_text = response1.content
            logger.info("[PRIVATE EQUITY] Fase 1 completata — avvio Fase 2 (SINTESI OPERATIVA)...")

            # FASE 2: SINTESI OPERATIVA evidence-based dalle sezioni prodotte in Fase 1
            response2 = self.agent.run(_phase2_prompt)
            if not response2.content:
                logger.warning("[PRIVATE EQUITY] Fase 2 (SINTESI) vuota — restituzione solo Fase 1.")
                return sections_text

            return sections_text + "\n\n" + response2.content
        except Exception as e:
            logger.error(f"[PRIVATE EQUITY] Errore durante l'analisi: {e}")
            raise
