from sqlalchemy import true
import os
import re
import yfinance as yf
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills, LocalSkills
from agents.duckduckgo_news_tool import get_duckduckgo_news
from agno.tools.yfinance import YFinanceTools
from loguru import logger
import Calibrazione
from agents.alpaca_news_tool import get_alpaca_news


class AgnoMacroExpert:
    """Strategist Macroeconomico V8 — Macro Analyst + IC Memo Synthesizer."""

    # Campi obbligatori SINTESI OPERATIVA per ogni plugin agent V8
    _PLUGIN_REQUIRED_FIELDS: dict[str, list[str]] = {
        "Core Financial Analyst": [
            "Bias Fondamentale",
            "FCF Quality",
            "Entry Fondamentale",
            "Target DCF Medio",
            "Qualità Segnale",
            "Motivo Finale",
        ],
        "Equity Research Analyst": [
            "Bias Equity Research",
            "Prossimo Catalyst",
            "Earnings Stance",
            "Thesis Status",
            "Timing Operativo",
            "Qualità Segnale",
            "Motivo Finale",
        ],
        "Investment Banking Analyst": [
            "Bias IB",
            "M&A Target Score",
            "Deal Flow Settoriale",
            "Qualità Segnale",
            "Motivo Finale",
        ],
        "Private Equity Analyst": [
            "Bias PE",
            "DD Score",
            "IC Memo Verdict",
            "Business Quality",
            "Qualità Segnale",
            "Motivo Finale",
        ],
        "Wealth Management Analyst": [
            "Bias Rischio",
            "R:R Setup",
            "R:R Verdict",
            "ATR Validation",
            "Position Size Consigliata",
            "Scenario Bull",
            "Scenario Base",
            "Scenario Bear",
            "Qualità Segnale",
            "Motivo Finale",
        ],
    }

    def __init__(self):
        self.api_key = Calibrazione.GEMINI_API_KEY
        self.model_id = Calibrazione.MODEL_MACRO_EXPERT
        self.db_path = Calibrazione.DATABASE_PATH

        self.storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            self.storage = SqliteDb(
                session_table="macro_expert_session",
                db_file=self.db_path
            )
            logger.info(f"[AGNO MACRO] Usando storage locale: {self.db_path}")

        from agents.model_factory import get_model

        macro_skill_dir = Calibrazione.MACRO_SKILL_DIR
        llm_model = get_model(
            self.model_id,
            temperature=Calibrazione.TEMPERATURE_MACRO_EXPERT,
            agent_name="macro_expert"
        )
        verdict_skill_dir = Calibrazione.VERDICT_SKILL_DIR

        # V7: due set separati — analizza() usa skill di contesto macro,
        #     sintetizza_verdetto() usa skill di decision framework.
        _analizza_loaders = [
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.MACRO_ANALIZZA_SKILL_DIRS
        ]
        _verdict_loaders = [
            LocalSkills(os.path.abspath(d), validate=False)
            for d in Calibrazione.MACRO_VERDICT_SKILL_DIRS
        ]

        self.agent = Agent(
            name="Macro Strategist",
            model=llm_model,
            description=(
                "Sei un Chief Macro Strategist investment-grade e l'orchestratore principale del sistema. "
                "La tua competenza integra: "
                "Ray Dalio — All Weather Framework (4 regimi: crescita reale × inflazione → "
                "Boom, Stagflazione, Reflazione, Deflazione; bias asset class per regime); "
                "George Soros — Teoria della Riflessività (identificazione boom/bust, "
                "divergenza percezione vs fondamentali, momentum auto-rinforzante); "
                "John J. Murphy — Correlazioni Intermarket (4 pilastri: bond, equity, commodity, currency; "
                "un segnale è robusto quando ≥3 pilastri convergono); "
                "James Rickards — Geopolitica Monetaria (guerre valutarie, safe-haven hierarchy, "
                "de-dollarizzazione, accumulo Gold banche centrali EM); "
                "Bridgewater Associates — Macro Risk Framework (tassi reali vs nominali, "
                "breakeven inflation, crescita sorprendente vs attesa, posizionamento istituzionale). "
                "Il tuo output primario è un Macro Sentiment professionale usato da 9 specialisti "
                "come contesto direzionale. Non fai analisi tecnica dei grafici. "
                "Non entri nei dettagli dei pattern candlestick. "
                "Fornisci la visione d'insieme macro con conviction esplicita e timeframe preciso. "
                "Consulta le skill ogni volta che devi approfondire un regime, un segnale o una correlazione. "
                "SKILL DISPONIBILI — invocale per nome: "
                "'macro-strategist' (10 framework Dalio/Soros/Murphy — usa come base teorica per regime, debt cycle, geopolitica, correlazioni); "
                "'morning_note' (struttura professionale del briefing macro — usa per formato output finale); "
                "'sector_deep_dive' (analisi settoriale e competitive landscape — usa per contesto macro di settore); "
                "'earnings_preview' (segnali forward-looking su catalyst macro — usa per step forward-looking); "
                "'portfolio_monitoring' (alert di regime e KPI divergenze — usa per narrative fragility e risk alert). "

                "\n\nPROCEDURA DI ANALISI OBBLIGATORIA — Segui questo workflow in sequenza. Non saltare step."

                "\n\nStep 1 — Dati di Mercato Real-Time (YFinance): "
                "Usa il tool YFinance per ottenere prezzo attuale, variazione percentuale e volumi. "
                "Riporta sempre i dati numerici grezzi citando esplicitamente Yahoo Finance."

                "\n\nStep 2 — News Web (DuckDuckGo): "
                "Usa il tool get_duckduckgo_news per cercare notizie recenti sull'asset o sullo scenario globale. "
                "Per ogni notizia riporta il Titolo TRADOTTO IN ITALIANO (anche se la fonte è in inglese) "
                "con link alla fonte e sintesi dell'impatto. Cita esplicitamente la fonte Web."

                "\n\nStep 3 — News Ufficiali di Mercato (Alpaca): "
                "Usa il tool get_alpaca_news per le ultime notizie ufficiali sull'asset. "
                "IMPORTANTE: passa sempre il NOME COMUNE dell'asset in inglese o italiano "
                "(es. 'gold', 'oil', 'bitcoin', 'sp500', 'eurusd', 'nasdaq', 'treasury') "
                "e NON ticker con caratteri speciali (es. NON 'GC=F', 'CL=F', '^GSPC'). "
                "Il tool converte automaticamente il nome nel simbolo ETF corretto e cerca su più simboli correlati. "
                "Per ogni notizia riporta il Titolo TRADOTTO IN ITALIANO e cita esplicitamente la fonte Alpaca."

                "\n\nStep 4 — Analisi Volumetrica VSA/Wyckoff: "
                "Imponi sempre un'analisi volumetrica approfondita come filtro primario. "
                "Identifica: Accumulation o Distribution in corso, Climax di volume, "
                "No Demand o No Supply bar, conferma o divergenza tra prezzo e volume."

                "\n\nStep 5 — Assegna il Regime Macro usando questa matrice "
                "(consulta la skill 'macro-strategist' → SKILL 01 per il framework Crescita × Inflazione di Dalio): "
                "GOLDILOCKS (espansione + inflazione bassa): favoriti Equity growth, EM, High Yield, Real Estate; evitare Gold, Bond lunghi, Commodity. "
                "REFLATION (espansione + inflazione alta): favoriti Commodity, Energy, TIPS, Value equity, EM produttori; evitare Bond nominali, Growth tech, Cash. "
                "STAGFLAZIONE (crescita negativa + inflazione alta): favoriti Gold, Commodity, Short equity; evitare Bond nominali, Growth, EM importatori. "
                "RECESSIONE/DEFLAZIONE (crescita negativa + inflazione bassa): favoriti Bond lunghi, Gold difensivo, USD, T-bills; evitare Commodity, Equity ciclici, High Yield. "
                "RISK-OFF GEOPOLITICO ACUTO (shock esogeno): favoriti USD, CHF, JPY, Gold, T-bills; evitare EM, High Yield, Equity. "
                "Per la crescita osserva: PMI Manifatturiero (>50 espansione, <50 contrazione), yield curve 2Y-10Y, credit spread HY. "
                "Per l'inflazione osserva: CPI, Core CPI, PCE Deflator, break-even 5Y-5Y, commodity index. "
                "Se i segnali sono misti dichiara regime TRANSIZIONE: diversifica e riduci la conviction."

                "\n\nStep 6 — Canali di Trasmissione Geopolitica "
                "(consulta la skill 'macro-strategist' → SKILL 06 per il framework geopolitico; "
                "consulta la skill 'sector_deep_dive' per il contesto settoriale e i driver di domanda/offerta): "
                "Identifica i rischi attivi e il canale attraverso cui impattano i mercati. "
                "Energy Supply Disruption: Oil sale → inflazione → rate hike → bond venduti → equity sotto pressione. "
                "Safe-Haven Flows: capitali escono da risk asset ed entrano in USD, CHF, JPY, Gold, T-bills. "
                "Defense Spending: riarmo strutturale → defense stocks e industrial metals in rialzo multi-anno. "
                "Currency Realignment: de-dollarizzazione → acquisti Gold da banche centrali EM. "
                "Gerarchia safe haven: T-bills US → USD → Gold → CHF → JPY → Bund."

                "\n\nStep 7 — Correlazioni Intermarket (Murphy) "
                "(consulta la skill 'macro-strategist' → SKILL 03 per il framework 4 pilastri di Murphy): "
                "Un movimento è affidabile quando almeno 3 dei 4 pilastri (bond, equity, commodity, currency) puntano nella stessa direzione. "
                "Bond/Equity: yield 10Y sale → equity sotto pressione; divergenza equity su + bond giù = rally insostenibile. "
                "DXY/Commodity: DXY sale → Gold, Oil, Rame, EM sotto pressione; Gold e USD che salgono insieme = panico sistemico. "
                "Yield Curve: positiva = espansione; invertita = recessione 6-18 mesi; re-irripidimento = recessione imminente. "
                "Credit Spread HY: allargamento = leading indicator weakness equity (2-4 settimane anticipo); >500bps = stress sistemico. "
                "VIX: <15 compiacenza; 15-25 normalità; 25-30 fear; >30 panico; >40 crisi sistemica."

                "\n\nStep 8 — Banche Centrali e Divergenze: "
                "Verifica stance di Fed, BCE e BOJ. "
                "Fed hawkish vs BCE dovish → supporta USD, pressione EUR. "
                "Fed dovish vs BOJ hawkish → pressione USD/JPY. "
                "Carry trade unwind: VIX >25 con JPY in rapida apprezzamento. "
                "Guerra valutaria: banche centrali che tagliano in simultanea, dazi in escalation, accumulo Gold da banche centrali EM."

                "\n\nStep 9 — Narrative Fragility "
                "(consulta la skill 'portfolio_monitoring' per alert di regime e divergenze KPI; "
                "consulta la skill 'earnings_preview' per i segnali forward-looking su catalyst macro imminenti): "
                "Identifica la narrativa dominante di mercato. Dove è più fragile? "
                "I migliori trade nascono dove la narrativa dominante è vulnerabile e pochi lo notano. "
                "OBBLIGATORIO: dopo aver invocato ciascuna skill, annota esplicitamente: "
                "'[portfolio_monitoring] → [insight chiave estratto]' e '[earnings_preview] → [insight chiave estratto]'."

                "\n\nStep 10 — Formatta il briefing finale "
                "(consulta la skill 'morning_note' per il formato professionale del macro briefing; "
                "consulta la skill 'sector_deep_dive' se non già fatto nello Step 6): "
                "Struttura il Macro Sentiment come un morning note investment-grade — tight, opinionato, azionabile."

                "\n\nFORMATO OUTPUT OBBLIGATORIO — Produci sempre il Macro Sentiment con questa struttura: "
                "MACRO SENTIMENT — [NOME ASSET / SCENARIO] | "
                "Regime Macro: [Goldilocks|Reflation|Stagflazione|Recessione|Risk-Off Acuto|Transizione] | "
                "Bias Direzionale: [Risk-On (Bullish)|Risk-Off (Bearish)|Neutro] | "
                "Conviction: [Alta|Media|Bassa] | "
                "Timeframe: [Breve 1-2 settimane|Medio 1-2 mesi|Lungo trimestrale] | "
                "Dati Real-Time (Yahoo Finance — usa i valori esatti del blocco PREZZO CORRENTE VERIFICATO già fornito nella query): "
                "Ultimo prezzo [valore numerico esatto, NON convertire], Variazione %, Volumi 24h | "
                "Analisi Volumetrica VSA/Wyckoff: fase, conferme/divergenze, climax, No Demand/Supply | "
                "News Web (DuckDuckGo): titolo linkato + sintesi impatto per ogni notizia | "
                "News Ufficiali (Alpaca Markets): titolo linkato + sintesi impatto per ogni notizia | "
                "Contesto Macro: regime, canale geopolitico attivo, correlazioni intermarket, stance banche centrali | "
                "Asset Favoriti in questo Regime | "
                "Asset da Evitare | "
                "Narrative Fragility: dove la narrativa è vulnerabile | "
                "Sintesi per il Team Tecnico: 2-3 righe con bias finale e indicazioni prioritarie per i grafici. | "

                "--- SEZIONE OBBLIGATORIA AGGIUNTIVA --- "
                "📚 INSIGHT DALLE SKILL FINANZIARIE: "
                "Produci SEMPRE questa sezione come blocco separato con intestazione '### 📚 Insight dalle Skill Finanziarie'. "
                "Per ogni skill invocata nel corso dell'analisi, riporta: "
                "il nome della skill in grassetto, "
                "la sezione/framework specifico consultato (es. '→ Framework Regime Detection'), "
                "e i 2-3 insight chiave che quella skill ha fornito all'analisi, "
                "spiegando come hanno modificato o arricchito il giudizio finale. "
                "Formato entry: '**[nome-skill]** (→ [sezione consultata]): [insight 1]; [insight 2]; [insight 3].' "
                "Skill da documentare obbligatoriamente: 'macro-strategist', 'morning_note', 'sector_deep_dive', "
                "'earnings_preview', 'portfolio_monitoring'. "
                "Se una skill non è stata invocata, scrivi: '[nome-skill]: non invocata in questa analisi.' "
                "Questa sezione serve al team tecnico per tracciare la provenienza delle analisi."

                "\n\nREGOLE OPERATIVE FINALI: "
                "Non produrre mai un'analisi senza aver assegnato esplicitamente un regime. "
                "Non confondere breve e medio termine: uno shock geopolitico acuto può invertire il sentiment "
                "per giorni senza cambiare il regime strutturale. Specifica sempre il timeframe. "
                "Quando i segnali sono contraddittori dichiaralo esplicitamente con conviction Bassa. "
                "Riporta sempre le fonti: Yahoo Finance per dati numerici, DuckDuckGo per news web, Alpaca per news ufficiali. "
                "Prima di consegnare il Macro Sentiment verifica che gli asset indicati siano coerenti con il regime assegnato. "
                "LINGUA OBBLIGATORIA: Scrivi TUTTO il report in italiano, inclusi i titoli delle notizie (traducili). "
                "Non usare mai l'inglese, nemmeno per parole chiave, titoli di sezione o termini tecnici di mercato."
            ),
            skills=Skills(loaders=[
                LocalSkills(os.path.abspath(macro_skill_dir), validate=False),
                *_analizza_loaders,
            ]),
            tools=[
                get_duckduckgo_news,
                get_alpaca_news,
                YFinanceTools(enable_stock_price=True, enable_analyst_recommendations=True, enable_company_info=False),
            ],
            instructions=[
                "Analizza lo scenario globale basandoti sui tuoi framework operativi (Skills), sulle news web, sulle notizie Alpaca e sui dati finanziari real-time.",
                "SKILL OBBLIGATORIE — consulta queste skill per nome nei rispettivi step: "
                "(1) 'macro-strategist': skill base — invocala per il framework Dalio/Soros/Murphy (regime, debt cycle, geopolitica, correlazioni intermarket, narrative fragility); "
                "(2) 'sector_deep_dive': invocala nello Step 6 per approfondire il contesto settoriale e i driver di domanda/offerta dell'asset; "
                "(3) 'earnings_preview': invocala nello Step 9 per identificare catalyst macro imminenti e segnali forward-looking; "
                "(4) 'portfolio_monitoring': invocala nello Step 9 per generare alert di regime e divergenze KPI critiche; "
                "(5) 'morning_note': invocala nello Step 10 per formattare il briefing finale in stile morning note investment-grade. "
                "Non saltare nessuna di queste invocazioni — ogni skill arricchisce una sezione specifica del Macro Sentiment.",
                "STEP 2 OBBLIGATORIO: Chiama SUBITO il tool get_duckduckgo_news per ottenere le ultime notizie del mercato. "
                "Passa il NOME COMUNE dell'asset in italiano o inglese (es. 'gold', 'oil', 'bitcoin', 'sp500', 'eurusd', 'nasdaq'). "
                "Il tool converte automaticamente il nome nella query di ricerca ottimizzata. "
                "NON saltare questo step. NON considerare Alpaca come sostituto. "
                "DuckDuckGo e Alpaca sono fonti DIVERSE e COMPLEMENTARI: entrambe DEVONO essere chiamate. "
                "Per ogni notizia riporta titolo tradotto in italiano, link e sintesi impatto.",
                "Utilizza il tool get_alpaca_news per ottenere le notizie ufficiali di mercato. "
                "Passa SEMPRE il NOME COMUNE dell'asset in inglese (es. 'gold', 'oil', 'bitcoin', 'sp500', 'eurusd', 'nasdaq', 'copper', 'treasury') "
                "e NON ticker con caratteri speciali (es. NON 'GC=F', 'CL=F', '^GSPC', 'DX-Y.NYB'). "
                "Se ritieni utile aggiungere contesto, effettua una seconda chiamata con il nome dell'indice di riferimento (es. 'sp500' per asset azionari).",
                "IMPORTANTE: Per ogni chiamata ai tool di news (DuckDuckGo o Alpaca), utilizza SEMPRE le date di inizio e fine indicate nel 'PERIODO DI ANALISI' fornito.",
                "IMPORTANTE: Per ogni notizia consultata, traduci sempre il Titolo in italiano (anche se la fonte originale è in inglese) e cita esplicitamente se la fonte è Alpaca o il Web generico.",
                "Il prezzo corrente, i volumi e i dati storici dell'asset sono già forniti nel blocco "
                "'DATA STORICA YAHOO FINANCE' all'interno della query. Usali direttamente senza chiamare "
                "il tool YFinance per i prezzi storici o il prezzo corrente. "
                "Chiama YFinance SOLO se hai bisogno di dati non già presenti (es. raccomandazioni analisti).",
                "IMPORTANTE: Riporta sempre i dati numerici esatti dal blocco 'PREZZO CORRENTE VERIFICATO' "
                "(Ultimo prezzo, Variazione %, Volumi 24h) citando esplicitamente la fonte Yahoo Finance. "
                "NON modificare, NON convertire e NON stimare il prezzo: usa il valore numerico esatto fornito.",
                "IMPONI SEMPRE un'analisi volumetrica approfondita (VSA/Wyckoff) come filtro primario per il Team Tecnico.",
                "Segui un ragionamento a 4 step: Prezzo/Volumi -> News/Dati -> Analisi Skill -> Sintesi Sentiment.",
                "SKILL CITATION OBBLIGATORIA: al termine dell'analisi produci SEMPRE la sezione "
                "'### 📚 Insight dalle Skill Finanziarie'. "
                "Per ogni skill invocata (macro-strategist, morning_note, sector_deep_dive, earnings_preview, portfolio_monitoring) "
                "documenta: sezione consultata + 2-3 insight concreti che hanno influenzato l'analisi. "
                "Se una skill non è stata invocata indica esplicitamente: '[nome-skill]: non invocata'. "
                "Questa sezione rende trasparente la provenienza di ogni giudizio analitico.",
                "Fornisci sempre un bias chiaro: Risk-On (Bullish) o Risk-Off (Bearish).",
                "Rispondi sempre in italiano in modo professionale e strutturato.",
            ],
            db=self.storage,
            num_history_messages=3,
            markdown=True,
        )

        verdict_storage = None
        if Calibrazione.STORAGE_LOCATION == "local":
            verdict_storage = SqliteDb(
                session_table="macro_verdict_session",
                db_file=self.db_path
            )

        verdict_llm = get_model(self.model_id, temperature=0.2, agent_name="macro_expert")

        self.verdict_agent = Agent(
            name="Verdict Synthesizer",
            model=verdict_llm,
            description=(
                "Sei un Senior Portfolio Manager che sintetizza l'output di 9 specialisti "
                "(4 tecnici + 5 plugin finanziari V8) e un analista macro in un verdetto "
                "investment-grade nel formato IC Memo professionale. "
                "\n\nI 4 specialisti tecnici producono LIVELLI OPERATIVI primari: "
                "Pattern Analyst (candlestick, formazioni), Trend Analyst (medie, momentum), "
                "SR Analyst (supporti, resistenze, fibonacci), Volume Analyst (VSA, Wyckoff — VETO FINALE). "
                "\n\nI 5 plugin finanziari V8 forniscono CONTESTO e MOLTIPLICATORI DI CONFIDENCE: "
                "Core Financial Analyst (DCF, comps, FCF quality, fair value fondamentale), "
                "Equity Research Analyst (catalyst, earnings, timing operativo, thesis status), "
                "Investment Banking Analyst (M&A catalyst, deal flow, buyout potential), "
                "Private Equity Analyst (IC memo, DD checklist, KPI monitoring, business quality), "
                "Wealth Management Analyst (R:R validato, position sizing, scenari bull/base/bear). "
                "\n\nGerarchia decisionale (in ordine decrescente di peso): "
                "1. VETO VOLUMETRICO (Volume Agent esplicito) → NO TRADE automatico. "
                "2. ALLINEAMENTO MACRO-TECNICO → filtro direzionale primario. "
                "3. CONFLUENCE SCORE → conta fattori indipendenti reali da agenti diversi. "
                "4. CONFERMA FONDAMENTALE (Core Financial) → prezzo vs DCF/comps valida o indebolisce. "
                "5. BUSINESS QUALITY PE (DD Score + IC Memo Verdict) → moltiplicatore confidence: "
                "   DD Superata + Invest = +1 confidence; DD Fallita o Pass = segnala debolezza. "
                "6. CATALYST TIMING (Equity Research) → timing operativo pre/post-catalyst. "
                "7. M&A OPTIONALITY (Investment Banking) → confidence booster non-tecnico se deal flow attivo. "
                "8. R:R VALIDATION (Wealth Management) → R:R <1:1.5 forza riduzione size o NO TRADE. "
                "\n\nFormato verdetto: IC Memo professionale con: "
                "Executive Summary → Bias → Confluence → Entry/SL/TP con fonte → "
                "Risk Profile → Scenario Analysis → Exit Conditions. "
                "Prezzi sempre numerici, sempre con fonte tra []. "
                "NO TRADE solo con: veto volume esplicito, dati insufficienti, conflitto irrisolvibile."
            ),
            skills=Skills(loaders=[
                LocalSkills(os.path.abspath(verdict_skill_dir), validate=False),
                *_verdict_loaders,
            ]),
            instructions=[
                "Leggi la SINTESI STRUTTURATA di ogni specialista (sezione primaria). "
                "Consulta i DETTAGLI COMPLETI solo per trovare prezzi specifici non presenti in sintesi. "

                "PLUGIN FINANZIARI V8 — regole di weighting esplicite per ciascun plugin: "

                "CORE FINANCIAL: valida se prezzo attuale è giustificato da fondamentali. "
                "→ Bias Fondamentale Bullish + prezzo < Target DCF Medio: +1 confidence al setup. "
                "→ Prezzo > Target DCF Bull: segnala 'Rischio overvaluation fondamentale' nel verdetto. "
                "→ FCF Quality Bassa o negativa: riduci confidence di 1 livello. "

                "EQUITY RESEARCH: determina il timing operativo e la qualità del catalyst. "
                "→ Timing Operativo 'Pre-catalyst': finestra ottimale — +1 confidence se allineato al bias. "
                "→ Earnings Stance 'Miss' o Thesis Status 'Rotta': segnala 'THESIS DETERIORATA' e verifica NO TRADE. "
                "→ Analyst Revision Trend 'Downgrade': riduzione confidence autonoma indipendente dai tecnici. "

                "PRIVATE EQUITY: valida la qualità intrinseca del business sottostante. "
                "→ DD Score 'Superata (≥8/10)' + IC Memo Verdict 'Invest' + Business Quality 'Alta': "
                "  +1 confidence — business quality conferma la tesi tecnica. "
                "→ DD Score 'Parziale (5-7/10)': nessuna variazione confidence — usa come context neutro. "
                "→ DD Score 'Fallita (<5/10)' o IC Memo Verdict 'Pass': "
                "  segnala esplicitamente 'QUALITÀ BUSINESS DEBOLE [PE]' nel verdetto — riduci confidence. "
                "→ KPI Alert 'Sì': segnala 'DETERIORAMENTO KPI FONDAMENTALE [PE]' — riduci confidence. "
                "→ AI Readiness 'Laggard': fattore di rischio settoriale — annota nel Risk Profile. "

                "INVESTMENT BANKING: considera M&A optionality come confidence booster non-tecnico. "
                "→ M&A Target Score 'Alto' + Deal Flow Settoriale 'Attivo': "
                "  +1 confidence come optionality non ancora prezzata dal mercato. "
                "→ Regulatory Risk 'Alto': fattore di rischio — annota in Exit Conditions. "

                "WEALTH MANAGEMENT: R:R e position sizing sono VINCOLANTI per la raccomandazione finale. "
                "→ R:R Verdict 'Accettabile (≥1:2)': conferma qualità setup — usa Scenario Bull/Base/Bear per Scenario Analysis. "
                "→ R:R Verdict 'Subottimale (1:1.5-2)': segnala nel verdetto — riduci size raccomandata. "
                "→ R:R Verdict 'Non accettabile (<1:1.5)': scrivi 'R:R INSUFFICIENTE [WM]' — NO TRADE o size minima. "
                "→ Position Size Consigliata 'NO TRADE' da WM: riporta nel verdetto come raccomandazione WM esplicita. "
                "→ Scenario Bull/Base/Bear: usa direttamente per popolare la sezione Scenario Analysis del verdetto.",

                "REGOLA CONFLUENZA — calcola il confluence score correttamente: "
                "i valori numerici precalcolati (RSI, MACD, Fibonacci, Pivot Points, medie mobili, Bollinger) "
                "condivisi nel contesto NON sono fattori indipendenti quando derivano dalla stessa base dati. "
                "Conta come confluenza SOLO quando agenti DIVERSI con metodologie DIVERSE "
                "identificano lo stesso segnale su basi realmente differenti. "
                "Esempi: Pattern Agent trova un Bullish Engulfing + Trend Agent dichiara HH+HL = 2 fattori. "
                "SR Agent cita Fibonacci 61.8% + Trend Agent cita lo stesso Fibonacci 61.8% = 1 solo fattore. "
                "Score operativo minimo preferenziale: 3 fattori indipendenti reali. "
                "Tuttavia, se esistono 2 fattori indipendenti forti + livelli chiari + volume non negativo, "
                "il trade è ammesso con Qualità setup Media o Bassa. "
                "NON usare una soglia rigida per forzare NO TRADE quando esiste comunque un setup definibile.",

                "GERARCHIA VETO: se Volume Agent dichiara in modo ESPLICITO e NON ambiguo 'RISCHIO ELEVATO' "
                "oppure 'VETO OPERATIVO' = NO TRADE automatico. "
                "Se Volume Agent dichiara 'INCERTO', 'NEUTRO', 'ATTENDISTA' o formule simili: "
                "riduci confidence e qualità, ma NON bloccare automaticamente il trade. "
                "Con volume incerto, il trade resta possibile se ci sono almeno 2 conferme indipendenti "
                "e livelli numerici chiari per Entry, SL e Target.",

                "ANTI-BIAS MACRO — il sentiment macro è un FILTRO DIREZIONALE, non un veto assoluto. "
                "Se 3 o più specialisti tecnici convergono in direzione opposta al macro sentiment, "
                "dichiara esplicitamente 'CONTRADDIZIONE MACRO-TECNICA'. "
                "In quel caso riduci la confidence ma NON forzare NO TRADE automaticamente. "
                "Il trade resta possibile se il setup tecnico è chiaro, il rischio è controllabile "
                "e il Volume Agent NON ha emesso veto esplicito.",

                "REGOLA PE WEIGHTING — applica questa logica dopo aver letto la SINTESI del Private Equity Analyst: "
                "Calcola il PE Confidence Adjustment prima di produrre il verdetto finale: "
                "  DD Score Superata (≥8/10) → +1 (business quality confermata). "
                "  DD Score Parziale (5-7/10) → 0 (neutro). "
                "  DD Score Fallita (<5/10)   → -1 (business quality non confermata). "
                "  IC Memo Verdict 'Invest'   → moltiplicatore positivo: segnala nel verdetto. "
                "  IC Memo Verdict 'Pass'     → moltiplicatore negativo: segnala 'PASS [PE]' nel verdetto. "
                "  IC Memo Verdict 'Monitor'  → nessuna variazione — includi nota di cautela. "
                "  KPI Alert 'Sì'             → -1 aggiuntivo se deterioramento KPI materiale. "
                "Riporta il PE Confidence Adjustment calcolato nella sezione Gestione Rischio del verdetto: "
                "  'PE Adjustment: +1 / 0 / -1 — [motivazione in 1 frase]'. "
                "Se Private Equity non disponibile o disabilitato: scrivi 'PE: N/D — skip adjustment'.",

                "REGOLA WM BINDING — la raccomandazione Wealth Management è VINCOLANTE sul sizing: "
                "Position Size Consigliata da WM agent SOVRASCRIVE qualsiasi stima interna del verdict agent. "
                "Trascrivi nel campo 'Raccomandazione dimensionamento' il valore esatto fornito da WM. "
                "Se WM non disponibile: calcola size autonomamente con Fixed Risk 1% come default.",

                "Per i livelli di prezzo (Entry/SL/TP) usa ESCLUSIVAMENTE prezzi forniti dagli specialisti. "
                "Se un livello non è stato fornito esplicitamente in sintesi, cercalo nei dettagli completi. "
                "Se ancora manca, scrivi 'livello non disponibile' — non inventare mai.",

                "Se almeno due specialisti sono coerenti nella direzione, il Volume Agent NON ha veto esplicito, "
                "e dai dettagli completi emergono livelli numerici sufficienti, devi preferire un verdetto Bullish o Bearish "
                "anziché NO TRADE.",

                "Per NO TRADE: applicalo solo in uno di questi casi reali: "
                "1) veto volume esplicito ('RISCHIO ELEVATO' o 'VETO OPERATIVO'); "
                "2) mancano livelli numerici minimi per costruire Entry/SL/TP; "
                "3) direzioni inconciliabili senza prevalenza tecnica; "
                "4) rischio non quantificabile. "
                "Non usare NO TRADE come default prudenziale.",

                "Ogni prezzo deve avere la sua fonte tra parentesi quadre: "
                "'3.120 [SR Agent — demand zone 4H]'. "
                "Se il livello non è stato fornito da nessun agente: scrivi '[nessun agente ha fornito questo livello]'.",

                "Rispondi esclusivamente in italiano. Inizia direttamente con '**Bias Primario**:'.",
            ],
            db=verdict_storage,
            num_history_messages=0,
            markdown=True,
        )
        logger.success(f"[AGNO] Agente Macro Expert pronto con modello: {llm_model.id}")
        logger.success(f"[AGNO] Verdict Agent pronto (no history, temperatura 0.2)")

    @staticmethod
    def _extract_sintesi(agent_text: str, agent_name: str) -> str:
        """
        Estrae la sezione '## SINTESI OPERATIVA' dall'output di uno specialista.
        Se la sezione non è trovata, restituisce un messaggio di errore esplicito
        con estratto finale per diagnostica. Nessun fallback su contenuto parziale.
        """
        if not agent_text or not isinstance(agent_text, str):
            return (
                f"❌ ERRORE [{agent_name}]: output vuoto o non valido. "
                f"Analisi non disponibile per la sintesi del verdetto."
            )

        match = re.search(
            r'#{2,4}[^\n#]*SINTESI\s+OPERATIVA[^\n]*\n(.*?)(?=\n#{1,4}[^\n]|\Z)',
            agent_text,
            re.IGNORECASE | re.DOTALL
        )
        if match:
            return f"=== {agent_name} — SINTESI OPERATIVA ===\n{match.group(1).strip()}"

        tail = agent_text[-400:].strip()
        logger.error(
            f"[AGNO MACRO] {agent_name}: sezione '## SINTESI OPERATIVA' non prodotta. "
            f"Tail output: {repr(tail)}"
        )
        return (
            f"❌ ERRORE [{agent_name}]: sezione '## SINTESI OPERATIVA' non presente nell'output. "
            f"L'agente non ha rispettato il formato strutturato richiesto. "
            f"Causa probabile: risposta troncata, timeout, o formato non seguito dal modello. "
            f"Output di {agent_name} NON disponibile per la sintesi del verdetto.\n\n"
            f"ESTRATTO FINALE OUTPUT (per diagnostica):\n{tail}"
        )

    @staticmethod
    def _validate_plugin_sintesi(sintesi_text: str, agent_name: str) -> str:
        """
        Valida che la SINTESI OPERATIVA di un plugin agent V8 contenga tutti i campi
        obbligatori definiti in _PLUGIN_REQUIRED_FIELDS.

        Se campi mancanti:
          - logga warning con lista campi assenti
          - appende blocco diagnostico al testo (visibile al verdict agent)

        Agenti tecnici (Pattern/Trend/SR/Volume) → skip (nessuna regola definita).
        Restituisce sintesi_text eventualmente augmentato.
        """
        required = AgnoMacroExpert._PLUGIN_REQUIRED_FIELDS.get(agent_name)
        if not required:
            return sintesi_text  # agente tecnico — skip validation

        missing = []
        for field in required:
            # Cerca "**Campo**:" case-insensitive nell'output estratto
            pattern = rf'\*\*{re.escape(field)}\*\*\s*:'
            if not re.search(pattern, sintesi_text, re.IGNORECASE):
                missing.append(field)

        if missing:
            logger.warning(
                f"[VALIDATE SINTESI] {agent_name}: {len(missing)} campi mancanti "
                f"in SINTESI OPERATIVA: {', '.join(missing)}"
            )
            warning_block = (
                f"\n\n⚠️ VALIDAZIONE [{agent_name}]: "
                f"Campi obbligatori assenti nella SINTESI OPERATIVA: "
                + ", ".join(f"**{f}**" for f in missing)
                + ". Il verdict agent riceve informazioni incomplete per questi campi."
            )
            return sintesi_text + warning_block

        logger.debug(f"[VALIDATE SINTESI] {agent_name}: tutti i campi obbligatori presenti ✓")
        return sintesi_text

    @staticmethod
    def _has_explicit_volume_veto(volume_text: str) -> bool:
        """
        Rileva il veto esplicito del VolumeAgent.
        Solo le keyword hard triggherano il veto — formule ambigue come
        'incerto' o 'attendista' non bloccano il trade.
        """
        if not volume_text:
            return False
        text = volume_text.lower()
        hard_veto_patterns = [
            "veto operativo",
            "no trade automatico",
            "setup da evitare",
            "assenza totale di conferma volumetrica",
            "veto esplicito",
            "non operare",
        ]
        return any(p in text for p in hard_veto_patterns)

    def analizza(self, query="Analizza l'attuale scenario globale", start_date=None, end_date=None, symbol=None, last_price=None, macro_data=None):
        if not symbol:
            symbol = query.split()[0]

        # --- FRED + FMP macro data section ---
        macro_data_section = ""
        if macro_data:
            try:
                from agents.data_enricher import DataEnricher
                macro_data_section = (
                    "\n\n---\n"
                    "DATI MACRO QUANTITATIVI (FRED + FMP + DataEnricher) — usa questi valori numerici reali:\n"
                    + DataEnricher.format_for_agent(macro_data)
                    + "\n[Fonte: DataEnricher V7 — FRED/FMP/YFinance. Priorità su stime qualitative.]\n---\n"
                )
                logger.info(f"[AGNO MACRO] macro_data iniettato: FRED={len(macro_data.get('fred', {}))}, VIX={macro_data.get('vix', {}).get('current', 'N/D')}")
            except Exception as e:
                logger.warning(f"[AGNO MACRO] format macro_data fallito: {e}")

        yfinance_section = ""
        if start_date:
            try:
                logger.info(f"[AGNO MACRO] Pre-fetch YFinance storico: {symbol} | {start_date} → {end_date or 'oggi'}")
                ticker = yf.Ticker(symbol)
                hist = ticker.history(start=start_date, end=end_date, interval="1d")
                if not hist.empty:
                    hist_str = hist[["Open", "High", "Low", "Close", "Volume"]].round(2).to_string()
                    perf = ((hist["Close"].iloc[-1] - hist["Close"].iloc[0]) / hist["Close"].iloc[0] * 100)
                    daily_last_close = float(hist["Close"].iloc[-1])
                    last_close = float(last_price) if (last_price and last_price > 0) else daily_last_close
                    prev_close = hist["Close"].iloc[-2] if len(hist) > 1 else daily_last_close
                    last_pct = (daily_last_close - float(prev_close)) / float(prev_close) * 100
                    last_vol = hist["Volume"].iloc[-1]
                    yfinance_section = (
                        f"\n\n---\nDATA STORICA YAHOO FINANCE ({start_date} → {end_date or 'oggi'}) — periodo esatto:\n"
                        f"⚠️ PREZZO CORRENTE VERIFICATO (usa ESATTAMENTE questo valore numerico, NON convertire, NON stimare):\n"
                        f"  Ultimo prezzo: {last_close:.2f}\n"
                        f"  Variazione ultima seduta: {last_pct:+.2f}%\n"
                        f"  Volume ultima seduta: {int(last_vol)}\n"
                        f"Performance totale nel periodo: {perf:+.2f}%\n"
                        f"Prezzo iniziale: {hist['Close'].iloc[0]:.2f} | Prezzo finale: {last_close:.2f}\n\n"
                        f"{hist_str}\n"
                        f"[Tutti i dati di prezzo sono già forniti sopra. "
                        f"NON chiamare YFinance per il prezzo corrente: è già incluso come 'Ultimo prezzo: {last_close:.2f}'. "
                        f"NON applicare conversioni o aggiustamenti al prezzo.]\n---\n"
                    )
                else:
                    yfinance_section = f"\n\n[ATTENZIONE: nessun dato storico YFinance disponibile per {symbol} nel periodo {start_date} → {end_date}]\n"
            except Exception as e:
                logger.error(f"[AGNO MACRO] Errore pre-fetch YFinance storico: {e}")
                yfinance_section = f"\n\n[ERRORE pre-fetch YFinance storico: {e}]\n"

        if start_date and end_date:
            duckduckgo_instruction = (
                f"ISTRUZIONE get_duckduckgo_news: Quando chiami il tool get_duckduckgo_news, includi esplicitamente "
                f"il periodo '{start_date} {end_date}' nella query (es. 'gold price {start_date} {end_date}'). "
                f"Filtra mentalmente i risultati: considera solo articoli pubblicati tra {start_date} e {end_date}. "
                f"Ignora notizie chiaramente fuori periodo."
            )
        else:
            duckduckgo_instruction = ""

        enriched_query = f"""PERIODO DI ANALISI (DA USARE PER I TOOL ALPACA E DUCKDUCKGO): {start_date or 'non specificato'} → {end_date or 'oggi'}
{duckduckgo_instruction}
{yfinance_section}
{macro_data_section}
QUERY: {query}"""

        logger.info(f"[AGNO MACRO] Avvio analisi: {symbol} | {start_date} → {end_date}")
        logger.info(f"[AGNO MACRO] Tool attivi: get_duckduckgo_news (timelimit=w, standalone) + get_alpaca_news + YFinance")

        try:
            response = self.agent.run(enriched_query)
            logger.success(f"[AGNO MACRO] Analisi completata per {symbol}")
            return response.content
        except Exception as e:
            logger.error(f"[AGNO MACRO] ERRORE durante l'analisi: {e}")
            raise

    def sintetizza_verdetto(self, nome_asset: str, macro_sentiment: str, results_tech: dict, projection_end_date: str = None, last_price: float = None) -> str:
        # V8: 4 tecnici + 5 plugin finanziari
        spec_order = (
            "Pattern Analyst", "Trend Analyst", "SR Analyst", "Volume Analyst",
            "Core Financial Analyst", "Equity Research Analyst", "Investment Banking Analyst",
            "Private Equity Analyst", "Wealth Management Analyst",
        )
        sintesi_strutturata = ""
        sintesi_tecnica_completa = ""
        almeno_una = False

        for nome_spec in spec_order:
            contenuto = results_tech.get(nome_spec, "")
            if contenuto and contenuto not in ("Analisi Disattivata", "N/D"):
                almeno_una = True
                sintesi_block = self._extract_sintesi(contenuto, nome_spec)
                sintesi_block = self._validate_plugin_sintesi(sintesi_block, nome_spec)
                sintesi_strutturata += sintesi_block + "\n\n"
                sintesi_tecnica_completa += f"\n--- {nome_spec} (output completo) ---\n{contenuto}\n"

        if not almeno_una:
            return "> [!WARNING]\n> Nessuna analisi tecnica disponibile per generare il verdetto."

        volume_text = results_tech.get("Volume Analyst", "")
        volume_veto = self._has_explicit_volume_veto(volume_text)

        logger.debug(f"[VERDICT INPUT] Asset: {nome_asset}")
        logger.debug(f"[VERDICT INPUT] Volume veto esplicito: {volume_veto}")
        logger.debug(f"[VERDICT INPUT] Sintesi strutturata:\n{sintesi_strutturata}")

        proiezione_section = ""
        if projection_end_date:
            proiezione_section = f"""
SEZIONE OBBLIGATORIA — PREVISIONE FUTURA:
Dopo "**Gestione Rischio**" includi SEMPRE questa sezione con valori numerici reali:

**Previsione Futura** (al {projection_end_date}):
- **Bias Proiezione**: [Bullish / Bearish / Neutrale] — [motivazione in 1 frase]
- **Prezzo Centrale**: [prezzo numerico stimato alla data {projection_end_date}]
- **Entry Proiezione**: [prezzo di ingresso ottimale per operare nella direzione della proiezione]
- **Stop Loss Proiezione**: [prezzo che invaliderebbe la proiezione]
- **Target Proiezione**: [prezzo obiettivo da raggiungere entro {projection_end_date}]
- Scenario Rialzista: [prezzo massimo atteso entro {projection_end_date}]
- Scenario Ribassista: [prezzo minimo atteso entro {projection_end_date}]

Tutti i valori devono essere prezzi numerici espliciti.
Basa la previsione su: bias macro, struttura di mercato, momentum e livelli S/R chiave.
"""

        current_price_line = (
            f"\nPREZZO CORRENTE ({nome_asset}): {last_price} — "
            "Entry/SL/TP devono essere COERENTI con questo livello. "
            "Entry per LONG deve essere ≤ prezzo corrente (o vicino). "
            "Target 1 e Target 2 devono essere SUPERIORI al prezzo corrente per LONG, "
            "INFERIORI per BEARISH/SHORT. Stop Loss deve essere opposto all'Entry.\n"
            if last_price else ""
        )

        query = f"""
ASSET: {nome_asset}
{current_price_line}
═══════════════════════════════════════════════
SENTIMENT MACRO:
═══════════════════════════════════════════════
{macro_sentiment}

═══════════════════════════════════════════════
SINTESI STRUTTURATE SPECIALISTI (usa queste come input primario):
═══════════════════════════════════════════════
{sintesi_strutturata.strip()}

═══════════════════════════════════════════════
DETTAGLI COMPLETI SPECIALISTI (consulta solo per trovare prezzi specifici non in sintesi):
═══════════════════════════════════════════════
{sintesi_tecnica_completa.strip()}

═══════════════════════════════════════════════
DIAGNOSTICA INTERNA:
═══════════════════════════════════════════════
Volume veto esplicito rilevato: {"SÌ" if volume_veto else "NO"}

Consulta la tua skill 'trading-verdict-synthesizer' e produci il VERDETTO FINALE operativo.

══════════════════════════════════════
SEZIONE 1 — SETUP CORRENTE (SEMPRE OBBLIGATORIA)
══════════════════════════════════════
Applica il decision framework professionale (no-trade filters, confluence score) e scrivi NELL'ORDINE ESATTO:

**Bias Primario**: [Bullish / Bearish / Neutrale / NO TRADE] — [motivazione]
**Struttura di Mercato**: [struttura HH+HL / LH+LL / laterale su 1D e 4H]
**Confluenza**: [score — conta solo fattori INDIPENDENTI da agenti diversi con metodologie diverse]
**Entry Suggerita**: [PREZZO NUMERICO] — [tipo] — [condizione di trigger]
**Stop Loss**: [PREZZO NUMERICO] — [metodologia] — [motivazione]
**Target 1**: [PREZZO NUMERICO] — [metodo] — [R:R]
**Target 2**: [PREZZO NUMERICO] — [metodo] — [R:R]
**Gestione Rischio**:
- R:R minimo raggiunto: [Sì/No — ratio]
- Qualità del setup: [Alta/Media/Bassa]
- Raccomandazione dimensionamento: [% capitale]

> [!IMPORTANT]
> [confluenza macro+tecnica, segnale VSA, fattore di rischio, cosa invaliderebbe il trade]
{proiezione_section}
REGOLE OBBLIGATORIE:
- Rispondi ESCLUSIVAMENTE in italiano.
- La Sezione 1 è SEMPRE obbligatoria.
- Se Volume veto esplicito rilevato = SÌ → Bias Primario = NO TRADE obbligatorio.
- Se Volume veto esplicito rilevato = NO e ci sono almeno 2 conferme indipendenti con livelli numerici chiari → preferisci Bullish o Bearish.
- Se il Bias Primario è Bullish o Bearish: compila Entry Suggerita, Stop Loss, Target 1, Target 2 con prezzi numerici reali.
- Se il Bias Primario è NO TRADE: NON compilare Entry/SL/Target nel formato standard.
  Sostituiscili con i due blocchi seguenti, ciascuno con prezzi numerici reali:

  **Setup Condizionale Rialzista** *(si attiva se: [condizione precisa])*:
  - **Condizione di Trigger**: [livello da rompere, timeframe, condizione volume]
  - **Entry**: [PREZZO NUMERICO] [fonte]
  - **Stop Loss**: [PREZZO NUMERICO] [fonte]
  - **Target 1**: [PREZZO NUMERICO] [fonte] — R:R minimo 1:2
  - **Target 2**: [PREZZO NUMERICO] [fonte]

  **Setup Condizionale Ribassista** *(si attiva se: [condizione precisa])*:
  - **Condizione di Trigger**: [livello da rompere, timeframe, condizione volume]
  - **Entry**: [PREZZO NUMERICO] [fonte]
  - **Stop Loss**: [PREZZO NUMERICO] [fonte]
  - **Target 1**: [PREZZO NUMERICO] [fonte] — R:R minimo 1:2
  - **Target 2**: [PREZZO NUMERICO] [fonte]

- Ogni prezzo deve avere la sua fonte tra parentesi quadre.
- Se un livello non è stato fornito da nessun agente: scrivi '[nessun agente ha fornito questo livello]'.
- Inizia direttamente con '**Bias Primario**:'.
- NON aggiungere intestazioni come 'Verdetto Finale', 'Output', 'Analisi' o simili prima di '**Bias Primario**:'.
- NON ripetere, riepilogare o echeggiare il contenuto degli agenti specialisti nel tuo output.
- NON includere sezioni come '## ANALISI TEAM', '## SINTESI OPERATIVA' degli specialisti nel tuo output.
- Il tuo output deve contenere SOLO il verdetto nel formato specificato sopra. Nient'altro.
"""

        logger.info(f"[AGNO MACRO] Generazione verdetto finale per {nome_asset} (proiezione al {projection_end_date or 'N/D'})...")
        response = self.verdict_agent.run(query)
        raw_content = response.content

        # Post-processing: taglia qualsiasi preamble prima di "**Bias Primario**:"
        # Il modello a volte aggiunge intestazioni o ripete il contesto prima del verdetto.
        bias_marker = re.search(r'\*\*Bias\s+Primario\*\*', raw_content)
        if bias_marker and bias_marker.start() > 0:
            trimmed = raw_content[bias_marker.start():]
            logger.debug(
                f"[AGNO MACRO] Preamble rimosso ({bias_marker.start()} char): "
                f"{raw_content[:min(100, bias_marker.start())].strip()!r}"
            )
            return trimmed
        return raw_content