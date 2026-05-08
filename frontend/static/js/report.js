/**
 * report.js — Rendering del Report AI in HTML
 */

// -------------------------------------------------------
// RENDER MARKDOWN → HTML (semplificato, senza librerie)
// -------------------------------------------------------
function renderMarkdown(mdText) {
  if (!mdText) return '';

  let html = mdText;

  // H1
  html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
  // H2
  html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  // H3
  html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');

  // Bold + Italic
  html = html.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>');
  // Bold
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  // Italic
  html = html.replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>');

  // Code inline
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

  // Blockquote (>[!NOTE], >[!IMPORTANT], >[!WARNING])
  html = html.replace(/^> \[!NOTE\]\s*\n((?:> .+\n?)+)/gm, (m, content) => {
    const text = content.replace(/^> ?/gm, '').trim();
    return `<blockquote class="alert-note">ℹ️ ${text}</blockquote>`;
  });
  html = html.replace(/^> \[!IMPORTANT\]\s*\n((?:> .+\n?)+)/gm, (m, content) => {
    const text = content.replace(/^> ?/gm, '').trim();
    return `<blockquote class="alert-important">⚠️ ${text}</blockquote>`;
  });
  html = html.replace(/^> \[!WARNING\]\s*\n((?:> .+\n?)+)/gm, (m, content) => {
    const text = content.replace(/^> ?/gm, '').trim();
    return `<blockquote class="alert-warning">🚨 ${text}</blockquote>`;
  });
  // Blockquote normale
  html = html.replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>');

  // Liste non ordinate
  html = html.replace(/^\- (.+)$/gm, '<li>$1</li>');
  html = html.replace(/(<li>.*<\/li>\n?)+/g, m => `<ul>${m}</ul>`);

  // Liste ordinate
  html = html.replace(/^\d+\. (.+)$/gm, '<li>$1</li>');

  // Link Markdown
  html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" style="color:#3f8ef5">$1</a>');

  // HR
  html = html.replace(/^---$/gm, '<hr>');

  // Paragrafi (righe non vuote non già in tag)
  html = html.replace(/^([^<\n].+)$/gm, (m) => {
    if (m.trim().startsWith('<')) return m;
    return `<p>${m}</p>`;
  });

  // Puliamo doppie new-line eccessive
  html = html.replace(/\n{3,}/g, '\n\n');

  return html;
}

// -------------------------------------------------------
// ESTRAZIONE SINTESI OPERATIVA PER TABELLA AGENTI
// -------------------------------------------------------
function extractAgentSummaries(mdText) {
  const summaries = [];
  // Split su ### headings
  const parts = mdText.split(/^### /m);

  for (let i = 1; i < parts.length; i++) {
    const firstNewline = parts[i].indexOf('\n');
    const agentName = firstNewline >= 0
      ? parts[i].slice(0, firstNewline).trim()
      : parts[i].trim();
    const content = firstNewline >= 0 ? parts[i].slice(firstNewline + 1) : '';

    // Solo agenti specialisti hanno ## SINTESI OPERATIVA
    if (!content.includes('SINTESI OPERATIVA')) continue;

    // Raccogliamo tutti i campi **Key**: Value (prima occorrenza vince = SINTESI OPERATIVA)
    const fields = {};
    const fieldRe = /\*\*([^*\n]+)\*\*\s*:\s*([^\n]+)/g;
    let m;
    while ((m = fieldRe.exec(content)) !== null) {
      // Normalizza chiave: lowercase, rimuovi accenti comuni
      const rawKey = m[1].trim();
      const normKey = rawKey.toLowerCase()
        .replace(/à/g, 'a').replace(/è/g, 'e').replace(/é/g, 'e')
        .replace(/ì/g, 'i').replace(/ò/g, 'o').replace(/ù/g, 'u');
      if (!fields[normKey]) {
        fields[normKey] = m[2].trim().replace(/\*\*/g, '').replace(/^\[|\]$/g, '');
      }
    }

    summaries.push({
      agent:      agentName,
      bias:       fields['bias']              || '—',
      struttura:  fields['struttura']         || '—',
      qualita:    fields['qualita segnale']   || '—',
      segnale:    fields['segnale chiave']    || fields['segnale vsa dominante'] || '—',
      rischio:    fields['livello di rischio']|| '—',
    });
  }

  return summaries;
}

// -------------------------------------------------------
// COSTRUZIONE TABELLA RIASSUNTIVA AGENTI
// -------------------------------------------------------
function buildSummaryTableEl(summaries) {
  if (!summaries.length) return null;

  function biasColor(v) {
    const l = v.toLowerCase();
    if (l.includes('bullish'))  return '#00d4aa';
    if (l.includes('bearish'))  return '#ff4757';
    if (l.includes('neutrale')) return '#9ca3af';
    return '#9ca3af';
  }

  function qualitaBadge(v) {
    const l = v.toLowerCase();
    if (l.includes('alta'))  return { bg: 'rgba(0,212,170,0.15)', color: '#00d4aa' };
    if (l.includes('media')) return { bg: 'rgba(255,165,2,0.15)',  color: '#ffa502' };
    if (l.includes('bassa')) return { bg: 'rgba(255,71,87,0.15)', color: '#ff4757' };
    return { bg: 'rgba(75,85,99,0.2)', color: '#9ca3af' };
  }

  function rischioBadge(v) {
    const l = v.toLowerCase();
    if (l.includes('elevato')) return { bg: 'rgba(255,71,87,0.15)',  color: '#ff4757' };
    if (l.includes('incerto')) return { bg: 'rgba(255,165,2,0.15)',  color: '#ffa502' };
    if (l.includes('normale')) return { bg: 'rgba(0,212,170,0.15)', color: '#00d4aa' };
    return { bg: 'rgba(75,85,99,0.2)', color: '#9ca3af' };
  }

  const wrapper = document.createElement('div');
  wrapper.className = 'agent-summary-section';

  const title = document.createElement('div');
  title.className = 'agent-summary-title';
  title.textContent = '📋 Sintesi Team Agenti';
  wrapper.appendChild(title);

  const table = document.createElement('table');
  table.className = 'agent-summary-table';

  // Header
  const thead = document.createElement('thead');
  thead.innerHTML = `
    <tr>
      <th>Agente</th>
      <th>Bias</th>
      <th>Struttura</th>
      <th>Qualità</th>
      <th>Segnale Chiave</th>
      <th>Rischio</th>
    </tr>
  `;
  table.appendChild(thead);

  // Rows
  const tbody = document.createElement('tbody');
  summaries.forEach(s => {
    const q = qualitaBadge(s.qualita);
    const r = rischioBadge(s.rischio);
    const bc = biasColor(s.bias);

    // Tronca segnale se troppo lungo
    const segnaleTrunc = s.segnale.length > 55
      ? s.segnale.slice(0, 52) + '…'
      : s.segnale;

    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td class="ast-agent-name">${s.agent}</td>
      <td style="color:${bc};font-weight:700">${s.bias}</td>
      <td class="ast-muted">${s.struttura}</td>
      <td>
        <span class="ast-badge" style="background:${q.bg};color:${q.color}">${s.qualita}</span>
      </td>
      <td class="ast-muted ast-segnale" title="${s.segnale}">${segnaleTrunc}</td>
      <td>
        ${s.rischio !== '—'
          ? `<span class="ast-badge" style="background:${r.bg};color:${r.color}">${s.rischio}</span>`
          : '<span class="ast-muted">—</span>'}
      </td>
    `;
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  wrapper.appendChild(table);

  return wrapper;
}

// -------------------------------------------------------
// HELPER: crea elemento <details> collassabile
// -------------------------------------------------------
function _makeCollapsible(title, body, extraClass) {
  const details = document.createElement('details');
  details.className = ('agent-collapsible ' + (extraClass || '')).trim();

  const summary = document.createElement('summary');
  summary.className = 'agent-collapsible-header';
  summary.innerHTML = renderMarkdown(title).replace(/<\/?[ph][0-9]?>/g, '');
  details.appendChild(summary);

  const bodyEl = document.createElement('div');
  bodyEl.className = 'agent-collapsible-body';
  bodyEl.innerHTML = renderMarkdown(body);
  details.appendChild(bodyEl);

  return details;
}

// -------------------------------------------------------
// RENDER MARKDOWN CON SEZIONI COLLASSABILI (H2-first)
// Struttura attesa:
//   ## ANALISI MACROECONOMICA  → 1 collassabile (macro iniziale)
//   ## ANALISI TEAM TECNICO    → H2 header + 1 collassabile per ### agente
//   ## ANALISI TEAM V8         → H2 header + 1 collassabile per ### agente
//   ## VERDETTO                → 1 collassabile (macro conclusivo)
//   altre ## sezioni           → render piatto
//
// NOTA: dentro ogni agente ci sono ## SINTESI OPERATIVA, ## STRUMENTI, ecc.
// Queste NON sono top-level. Split su keyword per evitare falsi split.
// -------------------------------------------------------
function renderMarkdownWithCollapsible(mdText) {
  const container = document.createElement('div');

  // Keyword che identificano H2 top-level (tutto il resto è nested inside agents)
  const TOP_KEYWORDS = [
    'ANALISI MACROECONOMICA',
    'CONTESTO DALLA LIBRERIA',
    'STRUMENTI SELEZIONATI',
    'ANALISI TEAM',
    'VERDETTO',
  ];

  function isTopLevelH2(line) {
    if (!line.startsWith('## ')) return false;
    const up = line.toUpperCase();
    return TOP_KEYWORDS.some(k => up.includes(k));
  }

  // Agent boundary H3: heading starts with emoji (codePoint > 0x2000)
  function isAgentH3(line) {
    if (!line.startsWith('### ')) return false;
    const title = line.slice(4).trim();
    return title.length > 0 && (title.codePointAt(0) || 0) > 0x2000;
  }

  // --- Pass 1: collect top-level sections ---
  const rawLines = mdText.split('\n');
  const topSections = [];
  let curH2 = null;
  let curLines = [];

  for (const line of rawLines) {
    if (isTopLevelH2(line)) {
      topSections.push({ h2: curH2, content: curLines.join('\n') });
      curH2 = line;
      curLines = [];
    } else {
      curLines.push(line);
    }
  }
  topSections.push({ h2: curH2, content: curLines.join('\n') });

  // --- Pass 2: split agents inside team sections ---
  function splitAgents(body) {
    const bLines = body.split('\n');
    const agents = [];
    let agentName = null;
    let agentLines = [];

    for (const bl of bLines) {
      if (isAgentH3(bl)) {
        agents.push({ name: agentName, content: agentLines.join('\n') });
        agentName = bl.slice(4).trim();
        agentLines = [];
      } else {
        agentLines.push(bl);
      }
    }
    agents.push({ name: agentName, content: agentLines.join('\n') });
    return agents;
  }

  // --- Pass 3: render ---
  topSections.forEach(({ h2, content }) => {
    if (!h2) {
      // Preamble (H1 + intro)
      const div = document.createElement('div');
      div.innerHTML = renderMarkdown(content);
      container.appendChild(div);
      return;
    }

    const h2Title  = h2.slice(3).trim();
    const h2Upper  = h2.toUpperCase();
    const isMacro  = h2Upper.includes('MACRO');
    const isTeam   = h2Upper.includes('ANALISI TEAM');
    const isVerdet = h2Upper.includes('VERDETTO');

    if (isMacro) {
      container.appendChild(_makeCollapsible(h2Title, content, 'macro-section'));

    } else if (isTeam) {
      const hdr = document.createElement('div');
      hdr.innerHTML = renderMarkdown(h2);
      container.appendChild(hdr);

      splitAgents(content).forEach(({ name, content: aBody }) => {
        if (name) {
          container.appendChild(_makeCollapsible(name, aBody, 'agent-section'));
        } else if (aBody.trim()) {
          const div = document.createElement('div');
          div.innerHTML = renderMarkdown(aBody);
          container.appendChild(div);
        }
      });

    } else if (isVerdet) {
      container.appendChild(_makeCollapsible(h2Title, content, 'verdict-section'));

    } else {
      const div = document.createElement('div');
      div.innerHTML = renderMarkdown(h2 + '\n' + content);
      container.appendChild(div);
    }
  });

  return container;
}

// -------------------------------------------------------
// RENDER COMPLETO DEL REPORT
// -------------------------------------------------------
function renderReport(reportMarkdown, tradeSetup, config) {
  const container = document.getElementById('reportContent');
  if (!container) return;

  container.innerHTML = '';
  container.classList.add('fade-in');

  // Box metriche Trade Setup
  if (tradeSetup) {
    container.appendChild(buildTradeSetupBox(tradeSetup));
  }

  // Header del report
  if (config) {
    const headerEl = document.createElement('div');
    headerEl.style.cssText = `
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 0 16px;
      border-bottom: 1px solid rgba(255,255,255,0.07);
      margin-bottom: 16px;
    `;
    headerEl.innerHTML = `
      <div style="background:linear-gradient(135deg,#00d4aa,#3f8ef5);border-radius:8px;padding:8px 12px;font-size:18px;">📊</div>
      <div>
        <div style="font-size:16px;font-weight:800;color:#e8eaed">
          Backtesting: ${config.symbol}
        </div>
        <div style="font-size:12px;color:#6b7280">
          Periodo analisi: ${config.start} → ${config.end} · Generato il ${new Date().toLocaleDateString('it-IT')}
        </div>
      </div>
    `;
    container.appendChild(headerEl);
  }

  // Estrai sommari agenti dal markdown raw
  const summaries = extractAgentSummaries(reportMarkdown);

  // Corpo del report con sezioni collassabili
  const bodyEl = renderMarkdownWithCollapsible(reportMarkdown);
  container.appendChild(bodyEl);

  // Inserisci tabella riassuntiva prima del verdetto collassabile
  if (summaries.length) {
    const tableEl = buildSummaryTableEl(summaries);
    if (tableEl) {
      const verdetto = bodyEl.querySelector('details.verdict-section');
      if (verdetto) {
        verdetto.parentNode.insertBefore(tableEl, verdetto);
      } else {
        bodyEl.appendChild(tableEl);
      }
    }
  }
}

// -------------------------------------------------------
// BOX TRADE SETUP (Entry, SL, TP, Direzione)
// -------------------------------------------------------
function buildTradeSetupBox(setup) {
  const { entry, stop_loss, take_profit_1, take_profit_2, direction, last_price } = setup;
  const isLong    = direction === 'bullish';
  const isBearish = direction === 'bearish';
  const isNeutral = !isLong && !isBearish;

  const isPending = entry && last_price && (
    (isBearish && entry < last_price) ||
    (isLong    && entry > last_price)
  );

  let dirHTML, dirClass;
  if (isNeutral) {
    dirHTML  = '⏸ NO TRADE';
    dirClass = 'neutral';
  } else if (isPending) {
    const arrow = isLong ? '▲ LONG' : '▼ SHORT';
    dirHTML  = `${arrow}<span style="font-size:10px;color:#f59e0b;display:block;margin-top:3px;letter-spacing:.5px">⏳ TRIGGER PENDENTE</span>`;
    dirClass = isLong ? 'bullish' : 'bearish';
  } else {
    dirHTML  = isLong ? '▲ LONG' : '▼ SHORT';
    dirClass = isLong ? 'bullish' : 'bearish';
  }

  // Setup condizionali per NO TRADE
  const hasCond = isNeutral && (
    setup.conditional_bullish_entry || setup.conditional_bearish_entry
  );
  const fmt = v => v ? v.toLocaleString('it-IT', {minimumFractionDigits:2,maximumFractionDigits:4}) : '—';
  let condHTML = '';
  if (hasCond) {
    const bull = setup.conditional_bullish_entry
      ? `<div style="margin-top:6px;padding:5px 8px;border-left:2px solid #F59E0B;font-size:10px;color:#F59E0B">
           <b>▲ COND. RIALZISTA</b><br>
           Entry ${fmt(setup.conditional_bullish_entry)} · SL ${fmt(setup.conditional_bullish_sl)} · TP ${fmt(setup.conditional_bullish_tp1)}
         </div>` : '';
    const bear = setup.conditional_bearish_entry
      ? `<div style="margin-top:4px;padding:5px 8px;border-left:2px solid #F97316;font-size:10px;color:#F97316">
           <b>▼ COND. RIBASSISTA</b><br>
           Entry ${fmt(setup.conditional_bearish_entry)} · SL ${fmt(setup.conditional_bearish_sl)} · TP ${fmt(setup.conditional_bearish_tp1)}
         </div>` : '';
    condHTML = bull + bear;
  }

  const box = document.createElement('div');
  box.className = 'trade-setup-box';
  box.innerHTML = `
    <div class="setup-metric">
      <div class="setup-metric-label">📍 Direzione</div>
      <div class="setup-metric-value ${dirClass}" style="line-height:1.3">
        ${dirHTML}
        ${condHTML}
      </div>
    </div>
    <div class="setup-metric">
      <div class="setup-metric-label">🎯 Entry</div>
      <div class="setup-metric-value entry">${entry ? entry.toLocaleString('it-IT', {minimumFractionDigits:2,maximumFractionDigits:4}) : '—'}</div>
    </div>
    <div class="setup-metric">
      <div class="setup-metric-label">🛑 Stop Loss</div>
      <div class="setup-metric-value stop">${stop_loss ? stop_loss.toLocaleString('it-IT', {minimumFractionDigits:2,maximumFractionDigits:4}) : '—'}</div>
    </div>
    <div class="setup-metric">
      <div class="setup-metric-label">✅ Take Profit</div>
      <div class="setup-metric-value tp">
        <div>${take_profit_1 ? take_profit_1.toLocaleString('it-IT', {minimumFractionDigits:2,maximumFractionDigits:4}) : '—'}</div>
        ${take_profit_2 ? `<div style="font-size:11px;color:#00a884">${take_profit_2.toLocaleString('it-IT', {minimumFractionDigits:2,maximumFractionDigits:4})}</div>` : ''}
      </div>
    </div>
  `;
  return box;
}

// -------------------------------------------------------
// RENDER PLACEHOLDER (stato iniziale / caricamento)
// -------------------------------------------------------
function renderPlaceholder(message = 'Avvia il backtesting per vedere il report') {
  const container = document.getElementById('reportContent');
  if (!container) return;

  container.innerHTML = `
    <div class="report-placeholder">
      <div class="placeholder-icon">📋</div>
      <div class="placeholder-text">${message}</div>
    </div>
  `;
}

function renderError(message) {
  const container = document.getElementById('reportContent');
  if (!container) return;

  container.innerHTML = `
    <div class="report-placeholder">
      <div class="placeholder-icon">❌</div>
      <div class="placeholder-text" style="color:#ff4757">${message}</div>
    </div>
  `;
}

// -------------------------------------------------------
// EXPORT PER DOWNLOAD
// -------------------------------------------------------
function downloadReport(markdown, symbol) {
  const blob = new Blob([markdown], { type: 'text/markdown' });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href     = url;
  a.download = `BACKTEST_${symbol}_${new Date().toISOString().slice(0,10)}.md`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// Esportiamo globalmente
window.TradingReport = {
  render:      renderReport,
  placeholder: renderPlaceholder,
  error:       renderError,
  download:    downloadReport,
};
