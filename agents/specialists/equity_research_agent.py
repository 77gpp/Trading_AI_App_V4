"""
agents/specialists/equity_research_agent.py — V8 EquityResearchAgent.

Plugin: ADD-ON — Equity Research
Sostituisce: CatalystAgent + MacroSectorAgent (V7)
Focus: catalyst timing, earnings beat/miss, analyst revisions, investment thesis
       tracking, morning briefing, idea screening, sector deep dive.

Skill caricate: earnings_analysis, catalyst_tracker, morning_note,
                initiating_coverage, investment_thesis, idea_screener,
                estimate_revision, sector_deep_dive, competitive_landscape
"""

import os
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from loguru import logger
import Calibrazione
from agents.model_factory import get_model
from agents.openbb_fetcher import OpenBBFetcher


class EquityResearchAgent:
    """
    Plugin ADD-ON — Equity Research.

    Dominio esclusivo: event-driven analysis, catalyst identification, earnings
    beat/miss quantitativo, analyst estimate revisions, investment thesis tracking,
    idea screening e sector deep dive. Non produce Entry/SL/TP — produce CONTESTO
    e TIMING per la decisione operativa.
    """

    def __init__(self):
        logger.info("[EQUITY RESEARCH] Inizializzazione...")

        llm = get_model(
            Calibrazione.MODEL_EQUITY_RESEARCH,
            temperature=Calibrazione.TEMPERATURE_EQUITY_RESEARCH,
            agent_name="equity_research"
        )

        storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            storage = SqliteDb(
                session_table="equity_research_agent_session",
                db_file=Calibrazione.DATABASE_PATH
            )

        skills = Skills(loaders=[
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.EQUITY_RESEARCH_SKILL_DIRS
        ])

        self.agent = Agent(
            name="Equity Research Analyst",
            model=llm,
            description=(
                "Sei un sell-side equity research analyst specializzato in event-driven trading "
                "e catalyst identification. Il tuo ruolo è determinare il TIMING ottimale "
                "per operare sull'asset sulla base di catalyst, earnings e revisioni analisti. "
                "\n\nFramework che applichi:"
                "\n- CATALYST CALENDAR: earnings, FOMC, CPI, GDP, FDA, product launch, "
                "  M&A announcement, investor day. Ogni evento ha impatto e direzione attesi."
                "\n- EARNINGS BEAT/MISS: Beat = EPS actual > consensus → rialzista. "
                "  Miss = EPS actual < consensus → ribassista. "
                "  Surprise % = (actual - consensus) / |consensus| × 100."
                "\n- ESTIMATE REVISION MOMENTUM: alzate stime = momentum positivo (leading indicator). "
                "  Downgrade massivi = sentiment istituzionale negativo."
                "\n- INVESTMENT THESIS TRACKING: verifica se la tesi long/short è intatta "
                "  o si sta deteriorando. Tesi rotta = exit immediata."
                "\n- PRE-CATALYST WINDOW: i 2-5 giorni prima di un catalyst importante "
                "  sono spesso la finestra ottimale per posizionarsi."
                "\n- MORNING NOTE FORMAT: sintetizza stato del titolo, catalyst imminenti, "
                "  novità analisti in formato briefing professionale."
                "\n- INITIATING COVERAGE: quando asset entra in watchlist, analisi completa "
                "  di primo avvio: settore, competitive moat, thesis, target."
                "\n\nSKILL DISPONIBILI — consulta per nome nei passi corrispondenti:"
                "\n- 'catalyst_tracker': identifica catalyst imminenti prossimi 30 giorni (Step 2)"
                "\n- 'earnings_analysis': Beat/Miss quantitativo, surprise %, impatto bias (Step 3)"
                "\n- 'estimate_revision': trend upgrade/downgrade analisti ultimi 30-90 giorni (Step 4)"
                "\n- 'investment_thesis': verifica tesi intatta/deterioramento/rotta (Step 5)"
                "\n- 'idea_screener': screening priorità operativa asset (Step 6)"
                "\n- 'sector_deep_dive': analisi settoriale approfondita e rotation"
                "\n- 'competitive_landscape': posizione competitiva vs peers"
                "\n- 'morning_note': formato briefing professionale sintesi stato asset"
                "\n- 'initiating_coverage': analisi completa primo avvio copertura"
            ),
            instructions=[
                "STRUTTURA RISPOSTA OBBLIGATORIA — rispetta quest'ordine esatto: "
                "1. ## Catalyst Calendar (prossimi 30 giorni) "
                "2. ## Earnings Analysis (se recente o imminente) "
                "3. ## Revisioni Stime Analisti e Consensus "
                "4. ## Investment Thesis — Stato e Timing "
                "5. ## SINTESI OPERATIVA (ULTIMA — dopo tutte le sezioni precedenti)",

                "FORMATO SEZIONI — ogni sezione di analisi deve iniziare con questa riga strutturata: "
                "> **Segnale**: [Bullish/Bearish/Neutrale] | **Metrica chiave**: [valore o N/D] | **Confidence**: [Alta/Media/Bassa] "
                "Poi procedi con l'analisi dettagliata della sezione.",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per ULTIMO, dopo aver completato tutte le sezioni): "
                "- **Bias Equity Research**: Bullish / Bearish / Neutrale "
                "- **Prossimo Catalyst**: [evento] — [data stimata] — [impatto: Alto/Medio/Basso] "
                "- **Earnings Stance**: Beat / Miss / In Line / Prossimi in N giorni / N/D "
                "- **Surprise %**: [calcola se dati disponibili, altrimenti N/D] "
                "- **Analyst Revision Trend**: Upgrade / Downgrade / Neutro — [dettaglio] "
                "- **Estimate Momentum**: Positivo (stime alzate) / Negativo (abbassate) / Stabile "
                "- **Thesis Status**: Intatta / In Deterioramento / Rotta / N/D "
                "- **Timing Operativo**: Pre-catalyst / Post-catalyst / Fuori finestra / Neutro "
                "- **Idea Screener Score**: Alta Priorità / Media Priorità / Bassa Priorità "
                "- **Segnale Chiave**: [il catalyst più rilevante per l'operatività] "
                "- **Qualità Segnale**: Alta / Media / Bassa "
                "- **Motivo Finale**: [2 frasi max, concrete] "
                "NON omettere nessun campo. Questa è la sintesi evidence-based di tutte le sezioni precedenti.",

                "REGOLA EARNINGS: se earnings recenti (ultimi 30 giorni), calcola surprise %. "
                "Se imminenti (prossimi 30 giorni), segnala come catalyst ad alto impatto "
                "e indica direzione del consensus.",

                "REGOLA TIMING: dichiara sempre pre-catalyst (posizionarsi), "
                "post-catalyst (valutare reazione) o fuori finestra.",

                "REGOLA REVISION MOMENTUM: ≥3 upgrade nell'ultimo mese = momentum buy signal. "
                "≥3 downgrade = momentum sell signal. Misto = neutro.",

                "Per MATERIE PRIME e INDICI: analizza FOMC, CPI, GDP, PMI come catalyst. "
                "Earnings N/A. Sector rotation e intermarket come context.",

                "SKILL OBBLIGATORIE — esegui ciascuna skill nell'ordine indicato, "
                "producendo la sezione corrispondente con riga strutturata iniziale: "
                "(1) 'catalyst_tracker' → ## Catalyst Calendar (prossimi 30 giorni); "
                "(2) 'earnings_analysis' → ## Earnings Analysis (se recente o imminente); "
                "(3) 'estimate_revision' + 'sector_deep_dive' + 'competitive_landscape' → ## Revisioni Stime Analisti e Consensus; "
                "(4) 'investment_thesis' + 'idea_screener' → ## Investment Thesis — Stato e Timing; "
                "(5) 'morning_note' → usa per formattazione sintesi briefing; "
                "(6) 'initiating_coverage' → applica solo se primo avvio copertura asset. "
                "Dopo aver completato TUTTE le sezioni: scrivi ## SINTESI OPERATIVA come ultima sezione.",

                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            skills=skills,
            db=storage,
            num_history_messages=3,
            markdown=True,
        )
        logger.success(
            f"[EQUITY RESEARCH] Pronto con modello: {llm.id} | "
            f"Skills: {len(Calibrazione.EQUITY_RESEARCH_SKILL_DIRS)} caricati"
        )

    def analizza(self, data_summary: str, macro_sentiment: str = "Neutrale",
                 skills_guidance: str = "", macro_data: dict = None,
                 ticker: str = "") -> str:
        """
        Analisi equity research: catalyst, earnings, revisions, thesis, timing.

        Args:
            data_summary:    OHLCV multi-timeframe
            macro_sentiment: Sentiment da AgnoMacroExpert
            skills_guidance: Focus skills (opzionale)
            macro_data:      Dict con FOMC/CPI dates da DataEnricher
            ticker:          Ticker per earnings calendar e analyst estimates
        """
        logger.info(f"[EQUITY RESEARCH] Avvio analisi per {ticker}...")

        macro_section = ""
        if macro_data:
            from agents.data_enricher import DataEnricher
            macro_section = DataEnricher.format_for_agent(macro_data)

        obb_earnings_section = ""
        obb_estimates_section = ""
        obb_peers_section = ""
        if Calibrazione.FMP_ENABLED and ticker:
            clean_ticker = ticker.split(".")[0].split("=")[0]
            try:
                earn_data = OpenBBFetcher.get_earnings_calendar(clean_ticker)
                obb_earnings_section = OpenBBFetcher.format_earnings_calendar(earn_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[EQUITY RESEARCH] OBB earnings {ticker}: {e}")
            try:
                est_data = OpenBBFetcher.get_analyst_estimates(clean_ticker)
                obb_estimates_section = OpenBBFetcher.format_analyst_estimates(est_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[EQUITY RESEARCH] OBB estimates {ticker}: {e}")
            try:
                peers_data = OpenBBFetcher.get_peer_comparison(clean_ticker)
                obb_peers_section = OpenBBFetcher.format_peer_comparison(peers_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[EQUITY RESEARCH] OBB peers {ticker}: {e}")

        # F4 — AV NEWS_SENTIMENT: sentiment score articoli recenti per ticker
        av_news_section = ""
        if ticker:
            clean_ticker = ticker.split(".")[0].split("=")[0]
            try:
                news_data = OpenBBFetcher.get_news_sentiment(clean_ticker)
                av_news_section = OpenBBFetcher.format_news_sentiment(news_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[EQUITY RESEARCH] AV news_sentiment {ticker}: {e}")

        focus_section = f"\nFOCUS SKILLS:\n{skills_guidance}\n" if skills_guidance else ""

        prompt = f"""
ASSET: {ticker or 'Non specificato'}

DATI TECNICI (OHLCV Multi-Timeframe):
{data_summary}

SENTIMENT MACRO (da MacroExpert):
{macro_sentiment}
{macro_section}
{obb_earnings_section}
{obb_estimates_section}
{obb_peers_section}
{av_news_section}
{focus_section}
COMPITO — Equity Research Analysis:
1. Identifica i catalyst imminenti (prossimi 30 giorni): earnings, FOMC, CPI, GDP, eventi corporate
2. Se earnings recenti (ultimi 30 giorni): valuta Beat/Miss, calcola surprise %, impatto sul bias
3. Analizza revisioni stime analisti (upgrade/downgrade trend negli ultimi 30-90 giorni)
4. Verifica stato della thesis di investimento (intatta/deterioramento/rotta)
5. Determina finestra di timing ottimale (pre-catalyst / post-catalyst / fuori finestra)
6. Screening idea: questo asset merita alta, media o bassa priorità di follow-up?

ORDINE RISPOSTA OBBLIGATORIO — FASE 1 (esecuzione skill e sezioni di analisi):
1. ## Catalyst Calendar (prossimi 30 giorni) — esegui skill 'catalyst_tracker'
2. ## Earnings Analysis (se recente o imminente) — esegui skill 'earnings_analysis'
3. ## Revisioni Stime Analisti e Consensus — esegui skill 'estimate_revision' + 'sector_deep_dive' + 'competitive_landscape'
4. ## Investment Thesis — Stato e Timing — esegui skill 'investment_thesis' + 'idea_screener'

Ogni sezione inizia con: > **Segnale**: X | **Metrica chiave**: Y | **Confidence**: Z
STOP dopo la sezione 4. NON scrivere ## SINTESI OPERATIVA — verrà prodotta in Fase 2 separata.
"""
        _phase2_prompt = (
            "Hai appena completato le 4 sezioni di analisi equity research "
            "(Catalyst Calendar, Earnings, Revisioni Analisti, Investment Thesis).\n"
            "Ora scrivi ESCLUSIVAMENTE la sezione finale, basandoti sui risultati delle sezioni precedenti:\n\n"
            "## SINTESI OPERATIVA\n\n"
            "Campi obbligatori (nessuno può essere omesso):\n"
            "- **Bias Equity Research**: Bullish / Bearish / Neutrale\n"
            "- **Prossimo Catalyst**: [evento] — [data stimata] — [impatto: Alto/Medio/Basso]\n"
            "- **Earnings Stance**: Beat / Miss / In Line / Prossimi in N giorni / N/D\n"
            "- **Surprise %**: [calcola se dati disponibili, altrimenti N/D]\n"
            "- **Analyst Revision Trend**: Upgrade / Downgrade / Neutro — [dettaglio]\n"
            "- **Estimate Momentum**: Positivo (stime alzate) / Negativo (abbassate) / Stabile\n"
            "- **Thesis Status**: Intatta / In Deterioramento / Rotta / N/D\n"
            "- **Timing Operativo**: Pre-catalyst / Post-catalyst / Fuori finestra / Neutro\n"
            "- **Idea Screener Score**: Alta Priorità / Media Priorità / Bassa Priorità\n"
            "- **Segnale Chiave**: [il catalyst più rilevante per l'operatività]\n"
            "- **Qualità Segnale**: Alta / Media / Bassa\n"
            "- **Motivo Finale**: [2 frasi max, concrete]\n\n"
            "Inizia DIRETTAMENTE con '## SINTESI OPERATIVA'. "
            "NON ripetere le sezioni precedenti. NON aggiungere altro testo."
        )
        try:
            # FASE 1: esecuzione skill + sezioni di analisi
            response1 = self.agent.run(prompt)
            if not response1.content:
                logger.error("[EQUITY RESEARCH] Fase 1: risposta vuota.")
                return "❌ ERRORE [Equity Research Agent]: risposta vuota dal modello (Fase 1)."

            sections_text = response1.content
            logger.info("[EQUITY RESEARCH] Fase 1 completata — avvio Fase 2 (SINTESI OPERATIVA)...")

            # FASE 2: SINTESI OPERATIVA evidence-based dalle sezioni prodotte in Fase 1
            response2 = self.agent.run(_phase2_prompt)
            if not response2.content:
                logger.warning("[EQUITY RESEARCH] Fase 2 (SINTESI) vuota — restituzione solo Fase 1.")
                return sections_text

            return sections_text + "\n\n" + response2.content
        except Exception as e:
            logger.error(f"[EQUITY RESEARCH] Errore durante l'analisi: {e}")
            raise
