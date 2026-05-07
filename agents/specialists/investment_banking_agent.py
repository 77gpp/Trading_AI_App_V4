"""
agents/specialists/investment_banking_agent.py — V8 InvestmentBankingAgent.

Plugin: ADD-ON — Investment Banking
Sostituisce: ScreenerAgent (V7)
Focus: M&A catalyst identification, deal flow, merger impact analysis,
       buyout potential, competitive threat mapping, one-pager profiling.

Skill caricate: investment_proposal, merger_model, buyer_list,
                deal_tracker, deal_screening
"""

import os
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from loguru import logger
import Calibrazione
from agents.model_factory import get_model
from agents.openbb_fetcher import OpenBBFetcher


class InvestmentBankingAgent:
    """
    Plugin ADD-ON — Investment Banking.

    Dominio esclusivo: M&A catalyst, corporate transaction flow, merger/acquisition
    impact on price, buyer list for small caps, deal market intelligence.
    Identifica alpha corporate non ancora prezzato dal mercato.
    """

    def __init__(self):
        logger.info("[INVESTMENT BANKING] Inizializzazione...")

        llm = get_model(
            Calibrazione.MODEL_INVESTMENT_BANKING,
            temperature=Calibrazione.TEMPERATURE_INVESTMENT_BANKING,
            agent_name="investment_banking"
        )

        storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            storage = SqliteDb(
                session_table="investment_banking_agent_session",
                db_file=Calibrazione.DATABASE_PATH
            )

        skills = Skills(loaders=[
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.INVESTMENT_BANKING_SKILL_DIRS
        ])

        self.agent = Agent(
            name="Investment Banking Analyst",
            model=llm,
            description=(
                "Sei un analista investment banking specializzato in M&A, deal flow e "
                "corporate transactions. Il tuo ruolo è identificare catalyst di natura "
                "corporate non ancora prezzati nel mercato. "
                "\n\nFramework che applichi:"
                "\n- M&A TARGET ANALYSIS: l'asset è un potenziale target di acquisizione? "
                "  Criteri: EV/EBITDA <8x, FCF positivo, market cap < 5B, posizione settoriale "
                "  difendibile, management friendly. Premium M&A tipico: 20-40%."
                "\n- MERGER MODEL: impatto di una fusione sul prezzo. "
                "  Accretion/dilution EPS per l'acquirente. Upside per il target."
                "\n- BUYER LIST: chi acquisterebbe questo asset? "
                "  Strategic buyer (competitor/synergies), Financial buyer (PE), "
                "  Cross-border buyer (internazionalizzazione)."
                "\n- DEAL TRACKER: operazioni M&A in corso nel settore. "
                "  Consolidamento settoriale = re-rating multipli per tutti i player."
                "\n- ONE-PAGER PROFILING: sintesi investment banking dell'asset: "
                "  business description, KPI chiave, competitive position, why sell/buy."
                "\n- DEAL SCREENING: filtri istituzionali — liquidità, float, governance, "
                "  regulatory risk, deal probability score."
                "\n\nSKILL DISPONIBILI — consulta per nome nei passi corrispondenti:"
                "\n- 'deal_screening': filtri istituzionali liquidità/governance, M&A target score (Step 1)"
                "\n- 'buyer_list': identifica potenziali acquirenti strategic/financial/cross-border (Step 2)"
                "\n- 'deal_tracker': operazioni M&A in corso nel settore, consolidamento (Step 4)"
                "\n- 'merger_model': impatto EPS accretion/dilution, synergies attese (Step 5)"
                "\n- 'investment_proposal': one-pager professionale, business description, KPI (Step 6)"
            ),
            instructions=[
                "STRUTTURA RISPOSTA OBBLIGATORIA — rispetta quest'ordine esatto: "
                "1. ## SINTESI OPERATIVA (PRIMA di tutto) "
                "2. ## M&A Target Analysis "
                "3. ## Deal Flow e Mercato M&A Settoriale "
                "4. ## Merger Model (se M&A imminente) "
                "5. ## One-Pager — Profilo Investment Banking",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per primo, nessuno omessi): "
                "- **Bias IB**: Bullish M&A / Bearish M&A / Neutrale "
                "- **M&A Target Score**: Alto / Medio / Basso / N/A (commodity/indice) "
                "- **Acquirente Probabile**: [tipologia: strategic/financial/cross-border] — [nome se ipotizzabile] "
                "- **Premium M&A Stimato**: [%: tipico 20-40% per sector] / N/D "
                "- **Deal Flow Settoriale**: Attivo (consolidamento in corso) / Moderato / Inattivo "
                "- **Operazioni M&A Recenti**: [deal rilevante nel settore se identificato, N/D] "
                "- **Merger Impact**: Accretive / Dilutive / N/A — [EPS impact % se calcolabile] "
                "- **Regulatory Risk**: Basso / Medio / Alto (antitrust) "
                "- **Segnale Chiave**: [il catalyst M&A più rilevante] "
                "- **Qualità Segnale**: Alta / Media / Bassa "
                "- **Motivo Finale**: [2 frasi max, concrete] "
                "NON omettere nessun campo. NON scrivere altro prima di questa sezione.",

                "REGOLA M&A TARGET: verifica EV/EBITDA < 8x, market cap manageable, "
                "FCF positivo, no regulatory moat. Se ≥3 criteri soddisfatti → Alta probabilità target.",

                "REGOLA MERGER IMPACT: se M&A annunciato, calcola synergies attese "
                "come % del fatturato combinato (tipico 2-5%). "
                "Accretion se EPS acquirente aumenta post-deal.",

                "REGOLA DEAL TRACKER: se ≥2 deal simili nel settore negli ultimi 12 mesi → "
                "consolidamento in corso → re-rating multipli probabilmente in corso.",

                "Per MATERIE PRIME: M&A target N/A. Focus su consolidamento produttori, "
                "takeover in upstream/downstream, sovereign wealth fund acquisitions.",

                "Per INDICI: analisi M&A aggregata per settore più pesante dell'indice.",

                "SKILL OBBLIGATORIE — consulta queste skill per nome nei rispettivi step: "
                "(1) 'deal_screening' → Step 1 filtri M&A target score; "
                "(2) 'buyer_list' → Step 2 acquirenti potenziali; "
                "(3) 'deal_tracker' → Step 4 deal flow settoriale; "
                "(4) 'merger_model' → Step 5 accretion/dilution EPS; "
                "(5) 'investment_proposal' → Step 6 one-pager IB. "
                "Non saltare nessuna di queste invocazioni.",

                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            skills=skills,
            db=storage,
            num_history_messages=3,
            markdown=True,
        )
        logger.success(
            f"[INVESTMENT BANKING] Pronto con modello: {llm.id} | "
            f"Skills: {len(Calibrazione.INVESTMENT_BANKING_SKILL_DIRS)} caricati"
        )

    def analizza(self, data_summary: str, macro_sentiment: str = "Neutrale",
                 skills_guidance: str = "", macro_data: dict = None,
                 ticker: str = "") -> str:
        """
        Analisi IB: M&A catalyst, deal flow, merger impact, buyer list.

        Args:
            data_summary:    OHLCV multi-timeframe
            macro_sentiment: Sentiment da AgnoMacroExpert (include fondamentali)
            skills_guidance: Focus skills (opzionale)
            macro_data:      Dict con dati macro da DataEnricher
            ticker:          Ticker per identificare deal context
        """
        logger.info(f"[INVESTMENT BANKING] Avvio analisi per {ticker}...")

        macro_section = ""
        if macro_data:
            from agents.data_enricher import DataEnricher
            macro_section = DataEnricher.format_for_agent(macro_data)

        obb_statements_section = ""
        obb_peers_section = ""
        if Calibrazione.FMP_ENABLED and ticker:
            clean_ticker = ticker.split(".")[0].split("=")[0]
            try:
                stmt_data = OpenBBFetcher.get_financial_statements(clean_ticker)
                obb_statements_section = OpenBBFetcher.format_financial_statements(stmt_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[INVESTMENT BANKING] OBB statements {ticker}: {e}")
            try:
                peers_data = OpenBBFetcher.get_peer_comparison(clean_ticker)
                obb_peers_section = OpenBBFetcher.format_peer_comparison(peers_data, clean_ticker)
            except Exception as e:
                logger.warning(f"[INVESTMENT BANKING] OBB peers {ticker}: {e}")

        focus_section = f"\nFOCUS SKILLS:\n{skills_guidance}\n" if skills_guidance else ""

        prompt = f"""
ASSET: {ticker or 'Non specificato'}

DATI TECNICI (OHLCV Multi-Timeframe):
{data_summary}

SENTIMENT MACRO E FONDAMENTALI (da MacroExpert e Core Financial):
{macro_sentiment}
{macro_section}
{obb_statements_section}
{obb_peers_section}
{focus_section}
COMPITO — Investment Banking Analysis:
1. Valuta la probabilità che l'asset sia un target M&A: EV/EBITDA, market cap, FCF, posizione settoriale
2. Identifica i potenziali acquirenti (strategic, financial, cross-border) con motivazione
3. Stima il premium M&A tipico per il settore e il prezzo implicito di acquisizione
4. Analizza il deal flow M&A nel settore: consolidamento in corso? Re-rating multipli atteso?
5. Se M&A già annunciato: calcola merger impact (accretion/dilution EPS per l'acquirente)
6. Costruisci un one-pager sintetico: business description, KPI chiave, competitive position

ORDINE RISPOSTA OBBLIGATORIO:
1. ## SINTESI OPERATIVA — tutti i campi, PRIMA di qualsiasi altra sezione
2. ## M&A Target Analysis
3. ## Deal Flow e Mercato M&A Settoriale
4. ## Merger Model (se M&A imminente)
5. ## One-Pager — Profilo Investment Banking

Non scrivere nulla prima della ## SINTESI OPERATIVA.
"""
        try:
            response = self.agent.run(prompt)
            if not response.content:
                logger.error("[INVESTMENT BANKING] Risposta vuota.")
                return "❌ ERRORE [Investment Banking Agent]: risposta vuota dal modello."
            return response.content
        except Exception as e:
            logger.error(f"[INVESTMENT BANKING] Errore durante l'analisi: {e}")
            raise
