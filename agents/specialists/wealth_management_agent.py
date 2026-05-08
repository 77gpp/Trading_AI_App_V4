"""
agents/specialists/wealth_management_agent.py — V8 WealthManagementAgent.

Plugin: ADD-ON — Wealth Management
Sostituisce: RiskAgent (V7) — fase sizing e scenario planning
Focus: R:R validation, position sizing, scenario planning (bull/base/bear),
       portfolio rebalancing, client report, tax-loss harvesting awareness.

Skill caricate: client_report, financial_plan, portfolio_rebalancing,
                tax_loss_harvesting
"""

import os
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from loguru import logger
import Calibrazione
from agents.model_factory import get_model


class WealthManagementAgent:
    """
    Plugin ADD-ON — Wealth Management.

    Dominio esclusivo: position sizing operativo, R:R validation, scenario
    planning quantitativo (bull/base/bear), portfolio rebalancing recommendations,
    client report format, tax-loss harvesting awareness.
    Usa i livelli Entry/SL/TP proposti dagli altri agenti — li valida e dimensiona.
    """

    def __init__(self):
        logger.info("[WEALTH MANAGEMENT] Inizializzazione...")

        llm = get_model(
            Calibrazione.MODEL_WEALTH_MANAGEMENT,
            temperature=Calibrazione.TEMPERATURE_WEALTH_MANAGEMENT,
            agent_name="wealth_management"
        )

        storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            storage = SqliteDb(
                session_table="wealth_management_agent_session",
                db_file=Calibrazione.DATABASE_PATH
            )

        skills = Skills(loaders=[
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.WEALTH_MANAGEMENT_SKILL_DIRS
        ])

        self.agent = Agent(
            name="Wealth Management Analyst",
            model=llm,
            description=(
                "Sei un wealth manager e portfolio risk specialist. "
                "Il tuo ruolo è validare il profilo di rischio del setup proposto, "
                "calcolare R:R, dimensionare la posizione e costruire scenari quantitativi. "
                "\n\nFramework che applichi:"
                "\n- R:R RATIO: (Target - Entry) / (Entry - Stop Loss). "
                "  Minimo accettabile: 1:2. Ideale: 1:3 o superiore."
                "\n- POSITION SIZING (Fixed Risk Method): "
                "  Size = (Capitale × Rischio%) / (Entry - Stop Loss). "
                "  Default: rischia max 1-2% del capitale per trade."
                "\n- ATR VALIDATION: Stop Loss deve essere ≥ ATR × 1.5 "
                "  per evitare stop prematuri da noise di mercato."
                "\n- SCENARIO PLANNING: 3 scenari con prezzi target e probabilità: "
                "  Bull (momentum continua), Base (consolidamento atteso), "
                "  Bear (reversal o deterioramento)."
                "\n- PORTFOLIO REBALANCING: se posizione diventa overweight dopo gain, "
                "  calcola trim size per tornare al peso target."
                "\n- CLIENT REPORT: sintesi P&L del trade: entry, exit, R:R realizzato, "
                "  performance vs benchmark, note operative."
                "\n- TAX-LOSS HARVESTING: segnala se asset in perdita non realizzata "
                "  è candidato per ottimizzazione fiscale fine anno."
                "\n\nSKILL DISPONIBILI — consulta per nome nei passi corrispondenti:"
                "\n- 'financial_plan': R:R calculation, position sizing Fixed Risk 1%, capital allocation (Step 1-3)"
                "\n- 'portfolio_rebalancing': trim overweight dopo gain, ribilanciamento peso target (Step 5)"
                "\n- 'client_report': sintesi P&L trade, performance vs benchmark, note operative (Step 5)"
                "\n- 'tax_loss_harvesting': identifica candidati ottimizzazione fiscale fine anno (Step 6)"
            ),
            instructions=[
                "STRUTTURA RISPOSTA OBBLIGATORIA — rispetta quest'ordine esatto: "
                "1. ## Analisi R:R e Validazione Livelli "
                "2. ## Position Sizing e Capital Allocation "
                "3. ## Scenario Planning (Bull/Base/Bear) "
                "4. ## Portfolio Management Notes "
                "5. ## SINTESI OPERATIVA (ULTIMA — dopo tutte le sezioni precedenti)",

                "FORMATO SEZIONI — ogni sezione di analisi deve iniziare con questa riga strutturata: "
                "> **Segnale**: [Basso Rischio/Medio Rischio/Alto Rischio] | **Metrica chiave**: [valore o N/D] | **Confidence**: [Alta/Media/Bassa] "
                "Poi procedi con l'analisi dettagliata della sezione.",

                "## SINTESI OPERATIVA — CAMPI OBBLIGATORI (scrivi per ULTIMO, dopo aver completato tutte le sezioni): "
                "- **Bias Rischio**: Basso / Medio / Alto / Proibitivo "
                "- **R:R Setup**: [ratio calcolato se livelli disponibili, altrimenti N/D] "
                "- **R:R Verdict**: Accettabile (≥1:2) / Subottimale (1:1.5-2) / Non accettabile (<1:1.5) "
                "- **ATR Validation**: SL ≥ ATR×1.5: Sì / No / N/D — [ATR valore se disponibile] "
                "- **Position Size Consigliata**: [% capitale: 0.5% / 1% / 1.5% / 2% / NO TRADE] "
                "- **Scenario Bull**: [prezzo obiettivo] — [probabilità %] "
                "- **Scenario Base**: [prezzo atteso] — [probabilità %] "
                "- **Scenario Bear**: [livello di rischio] — [probabilità %] "
                "- **Rebalancing Alert**: Sì [dettaglio] / No "
                "- **Tax-Loss Candidate**: Sì / No / N/D "
                "- **Qualità Segnale**: Alta / Media / Bassa "
                "- **Motivo Finale**: [2 frasi max, concrete] "
                "NON omettere nessun campo. Questa è la sintesi evidence-based di tutte le sezioni precedenti.",

                "REGOLA ATR: se ATR disponibile nel data_summary, "
                "verifica che ogni SL proposto dagli altri agenti sia ≥ ATR × 1.5. "
                "Se SL < ATR × 1.5 → segnala 'Stop troppo stretto — rischio stop prematuro'.",

                "REGOLA R:R: calcola R:R = (Target - Entry) / (Entry - SL) "
                "usando i livelli forniti dagli specialisti tecnici nel macro_sentiment. "
                "Se R:R < 1:2 → riduci size o dichiara 'Setup subottimale'.",

                "REGOLA SIZING: usa Fixed Risk 1% come default. "
                "Alta volatilità (ATR > 2% del prezzo) → riduci a 0.5%. "
                "Setup Alta qualità + bassa volatilità → fino a 2%.",

                "REGOLA SCENARI: assegna probabilità che sommino a 100%. "
                "Scenario bull: momentum continua per ≥2 settimane. "
                "Scenario base: consolidamento laterale. "
                "Scenario bear: breakdown sotto supporto chiave.",

                "Per MATERIE PRIME: R:R e sizing normali. "
                "Tax-loss harvesting N/A per futures. Stagionalità come context.",

                "SKILL OBBLIGATORIE — esegui ciascuna skill nell'ordine indicato, "
                "producendo la sezione corrispondente con riga strutturata iniziale: "
                "(1) 'financial_plan' → ## Analisi R:R e Validazione Livelli + ## Position Sizing e Capital Allocation; "
                "(2) 'financial_plan' (scenari) → ## Scenario Planning (Bull/Base/Bear); "
                "(3) 'portfolio_rebalancing' + 'client_report' + 'tax_loss_harvesting' → ## Portfolio Management Notes. "
                "Dopo aver completato TUTTE le sezioni: scrivi ## SINTESI OPERATIVA come ultima sezione.",

                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            skills=skills,
            db=storage,
            num_history_messages=3,
            markdown=True,
        )
        logger.success(
            f"[WEALTH MANAGEMENT] Pronto con modello: {llm.id} | "
            f"Skills: {len(Calibrazione.WEALTH_MANAGEMENT_SKILL_DIRS)} caricati"
        )

    def analizza(self, data_summary: str, macro_sentiment: str = "Neutrale",
                 skills_guidance: str = "", macro_data: dict = None,
                 ticker: str = "", data_dict: dict = None) -> str:
        """
        Analisi WM: R:R, position sizing, scenari, rebalancing.

        Args:
            data_summary:    OHLCV multi-timeframe (include ATR se disponibile)
            macro_sentiment: Sintesi da tutti gli altri agenti (include Entry/SL/TP)
            skills_guidance: Focus skills (opzionale)
            macro_data:      Dict con VIX, volatilità da DataEnricher
            ticker:          Ticker dell'asset
            data_dict:       Dict OHLCV grezzo (compatibilità)
        """
        logger.info(f"[WEALTH MANAGEMENT] Avvio analisi per {ticker}...")

        macro_section = ""
        if macro_data:
            from agents.data_enricher import DataEnricher
            macro_section = DataEnricher.format_for_agent(macro_data)

        focus_section = f"\nFOCUS SKILLS:\n{skills_guidance}\n" if skills_guidance else ""

        prompt = f"""
ASSET: {ticker or 'Non specificato'}

DATI TECNICI (OHLCV Multi-Timeframe — include ATR e indicatori di volatilità):
{data_summary}

SINTESI ANALISI (da tutti gli agenti — usa Entry/SL/TP se presenti):
{macro_sentiment}
{macro_section}
{focus_section}
COMPITO — Wealth Management Analysis:
1. Calcola R:R usando Entry/SL/TP degli specialisti tecnici (se presenti nel contesto sopra)
2. Valida Stop Loss: è ≥ ATR × 1.5? Se ATR disponibile nel data_summary, usalo per il calcolo
3. Calcola Position Size consigliata (Fixed Risk 1% come default, adatta per volatilità)
4. Costruisci 3 scenari (Bull/Base/Bear) con prezzi target e probabilità %
5. Verifica se c'è un rebalancing alert (posizione overweight dopo recenti gain)
6. Segnala se l'asset è candidato tax-loss harvesting (perdita non realizzata significativa)

ORDINE RISPOSTA OBBLIGATORIO — FASE 1 (esecuzione skill e sezioni di analisi):
1. ## Analisi R:R e Validazione Livelli — esegui skill 'financial_plan'
2. ## Position Sizing e Capital Allocation — esegui skill 'financial_plan'
3. ## Scenario Planning (Bull/Base/Bear) — esegui skill 'financial_plan'
4. ## Portfolio Management Notes — esegui skill 'portfolio_rebalancing' + 'client_report' + 'tax_loss_harvesting'

Ogni sezione inizia con: > **Segnale**: X | **Metrica chiave**: Y | **Confidence**: Z
STOP dopo la sezione 4. NON scrivere ## SINTESI OPERATIVA — verrà prodotta in Fase 2 separata.
"""
        _phase2_prompt = (
            "Hai appena completato le 4 sezioni di analisi wealth management "
            "(R:R Validation, Position Sizing, Scenario Planning, Portfolio Management).\n"
            "Ora scrivi ESCLUSIVAMENTE la sezione finale, basandoti sui risultati delle sezioni precedenti:\n\n"
            "## SINTESI OPERATIVA\n\n"
            "Campi obbligatori (nessuno può essere omesso):\n"
            "- **Bias Rischio**: Basso / Medio / Alto / Proibitivo\n"
            "- **R:R Setup**: [ratio calcolato se livelli disponibili, altrimenti N/D]\n"
            "- **R:R Verdict**: Accettabile (≥1:2) / Subottimale (1:1.5-2) / Non accettabile (<1:1.5)\n"
            "- **ATR Validation**: SL ≥ ATR×1.5: Sì / No / N/D — [ATR valore se disponibile]\n"
            "- **Position Size Consigliata**: [% capitale: 0.5% / 1% / 1.5% / 2% / NO TRADE]\n"
            "- **Scenario Bull**: [prezzo obiettivo] — [probabilità %]\n"
            "- **Scenario Base**: [prezzo atteso] — [probabilità %]\n"
            "- **Scenario Bear**: [livello di rischio] — [probabilità %]\n"
            "- **Rebalancing Alert**: Sì [dettaglio] / No\n"
            "- **Tax-Loss Candidate**: Sì / No / N/D\n"
            "- **Qualità Segnale**: Alta / Media / Bassa\n"
            "- **Motivo Finale**: [2 frasi max, concrete]\n\n"
            "Inizia DIRETTAMENTE con '## SINTESI OPERATIVA'. "
            "NON ripetere le sezioni precedenti. NON aggiungere altro testo."
        )
        try:
            # FASE 1: esecuzione skill + sezioni di analisi
            response1 = self.agent.run(prompt)
            if not response1.content:
                logger.error("[WEALTH MANAGEMENT] Fase 1: risposta vuota.")
                return "❌ ERRORE [Wealth Management Agent]: risposta vuota dal modello (Fase 1)."

            sections_text = response1.content
            logger.info("[WEALTH MANAGEMENT] Fase 1 completata — avvio Fase 2 (SINTESI OPERATIVA)...")

            # FASE 2: SINTESI OPERATIVA evidence-based dalle sezioni prodotte in Fase 1
            response2 = self.agent.run(_phase2_prompt)
            if not response2.content:
                logger.warning("[WEALTH MANAGEMENT] Fase 2 (SINTESI) vuota — restituzione solo Fase 1.")
                return sections_text

            return sections_text + "\n\n" + response2.content
        except Exception as e:
            logger.error(f"[WEALTH MANAGEMENT] Errore durante l'analisi: {e}")
            raise
