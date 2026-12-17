import { STAT, STAT_SHORT, WEATHER, score, best, scoreQ1, streakGrade, parlay, fair, implied, fmtOdds, pct, sgn } from './model.js';

const $ = (s, el = document) => el.querySelector(s);
const app = $('#app');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const cache = {};
async function get(path) {
  if (!cache[path]) cache[path] = fetch(`data/${path}`, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); });
  return cache[path];
}

// ---------- local storage (your own lines, odds and adjustments; stays on this device) ----------
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem(k, JSON.stringify(v)); },
};
const ovKey = (gid, key) => `ov:${gid}:${key}`;
const getOv = (gid, key) => store.get(ovKey(gid, key), {});
const setOv = (gid, key, patch) => { const o = { ...getOv(gid, key), ...patch }; for (const k in o) if (o[k] === '' || o[k] === null) delete o[k]; store.set(ovKey(gid, key), o); };
const weatherOf = g => store.get(`wx:${g.game_id}`, null) || g.weather || (g.roof === 'dome' || g.roof === 'closed' ? 'dome' : 'clear');
const legs = () => store.get('parlay', []);
const setLegs = l => { store.set('parlay', l); updateParlayCount(); };

// ---------- helpers ----------
function kickoff(k) {
  // nflverse kickoff is US Eastern; show it in the viewer's own time zone
  const [d, t] = k.split(' ');
  const [, mo, da] = d.split('-').map(Number);
  const dst = (mo >= 3 && mo <= 10) || (mo === 11 && da < 8);
  const guess = new Date(`${d}T${t}:00${dst ? '-04:00' : '-05:00'}`);
  return guess.toLocaleString([], { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}
const ago = iso => {
  if (!iso) return 'never';
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return `${m} min ago`;
  if (m < 48 * 60) return `${Math.round(m / 60)} h ago`;
  return new Date(iso).toLocaleDateString();
};
const badge = (v, assumed) => `<span class="badge ${v.v.toLowerCase()}" title="${assumed ? 'No book price yet: edge measured against -110' : ''}">${v.v}${assumed && v.v !== 'PASS' ? '*' : ''}</span>`;
let DATES = {};
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const shortDate = d => { const [, m, dd] = d.split('-').map(Number); return `${MON[m - 1]} ${dd}`; };
// Each past game of the player's team as a small box: date on top, result in the middle, opponent below.
function gameBoxes(team, weeks, valueOf, isHit) {
  const td = DATES[team] || {};
  return `<div class="chips">${weeks.filter(w => td[w]).map(w => {
    const [d, opp, home] = td[w];
    const v = valueOf(w);
    const where = `${home ? 'vs' : '@'} ${opp}`;
    if (v === undefined) return `<span class="chip none" title="${shortDate(d)} ${where}: did not play">${shortDate(d)}<b>DNP</b><i>${where}</i></span>`;
    return `<span class="chip ${isHit(v) ? 'hit' : 'miss'}" title="${shortDate(d)} ${where}">${shortDate(d)}<b>${v}</b><i>${where}</i></span>`;
  }).join('')}</div>`;
}
function chips(m, line, side, weeks) {
  const by = Object.fromEntries(m.wk.map((w, i) => [w, m.s26[i]]));
  return gameBoxes(m.team, weeks, w => by[w], v => side === 'Over' ? v > line : v < line);
}
const flagText = { role_grew: 'Role grew', teammate_out: 'Teammate out', backup_qb: 'Backup QB' };
const relevant = (role, st) => role.startsWith('QB') ? ['passing_yards', 'rushing_yards'].includes(st) : role.startsWith('RB') ? st !== 'passing_yards' : ['receiving_yards', 'receptions'].includes(st);
const weeksUpTo = n => Array.from({ length: n }, (_, i) => i + 1);

// ---------- router ----------
const routes = [
  [/^#?\/?$/, home],
  [/^#\/game\/([^/]+)(?:\/([^/]+))?$/, gamePage],
  [/^#\/player\/([^/]+)\/([^/]+)$/, playerPage],
  [/^#\/defense(?:\/([^/]+))?$/, defensePage],
  [/^#\/parlay$/, parlayPage],
  [/^#\/players$/, playersPage],
  [/^#\/help$/, helpPage],
];
async function route() {
  const h = location.hash || '#/';
  for (const [re, fn] of routes) {
    const m = h.match(re);
    if (m) {
      app.innerHTML = '<p class="muted pad">Loading…</p>';
      try { await fn(...m.slice(1).map(x => x === undefined ? undefined : decodeURIComponent(x))); } catch (e) { app.innerHTML = `<p class="pad err">Could not load: ${esc(e.message)}</p>`; console.error(e); }
      window.scrollTo(0, 0);
      return;
    }
  }
  app.innerHTML = '<p class="pad">Not found.</p>';
}
window.addEventListener('hashchange', route);

function updateParlayCount() {
  const n = legs().length;
  const el = $('#parlay-count');
  if (el) { el.textContent = n; el.hidden = n === 0; }
}

// ---------- home: game picker ----------
async function home() {
  const [meta, games] = await Promise.all([get('meta.json'), get('games.json')]);
  const fd = meta.odds_enabled ? `FanDuel lines updated ${ago(meta.odds_updated)}${meta.odds_remaining != null ? ` (${meta.odds_remaining} credits left)` : ''}` : 'FanDuel feed not connected yet: lines are estimates until you type in the real ones';
  app.innerHTML = `
    <section class="pad">
      <h1>Week ${meta.week ?? '-'} <span class="muted">· ${meta.season}</span></h1>
      <p class="muted small">Stats through Week ${meta.data_through_week}. Data refreshed ${ago(meta.generated)}. ${esc(fd)}.</p>
    </section>
    <section class="games">
      ${games.map(g => `
        <a class="card game" href="#/game/${g.game_id}">
          <div class="teams"><span>${g.away}</span><span class="at">@</span><span>${g.home}</span></div>
          <div class="muted small">${kickoff(g.kickoff)}</div>
          <div class="small">${g.spread != null ? `${g.home} ${g.spread > 0 ? '-' : '+'}${Math.abs(g.spread)}` : ''} ${g.total ? `· O/U ${g.total}` : ''}</div>
          <div class="small muted">${g.implied ? `${g.away} ${g.implied[g.away] ?? '-'} · ${g.home} ${g.implied[g.home] ?? '-'}` : ''}</div>
          <div class="small">${g.n_props} props · ${g.n_streaks} streaks ${g.odds_fetched ? '· <span class="fd">FanDuel</span>' : ''}</div>
        </a>`).join('') || '<p class="pad">No upcoming games found.</p>'}
    </section>`;
}

// ---------- game page ----------
const TABS = [
  ['top', 'Top 15'], ['passing_yards', 'Pass'], ['rushing_yards', 'Rush'], ['receiving_yards', 'Rec Yds'], ['receptions', 'Catches'],
  ['td', 'TD'], ['streaks', 'Streaks'], ['q1', '1st Qtr'], ['matchup', 'Matchup'], ['info', 'Injuries & Weather'],
];
async function gamePage(gid, tab = 'top') {
  const [g, meta] = await Promise.all([get(`game/${gid}.json`), get('meta.json')]);
  const wx = weatherOf(g);
  const weeks = weeksUpTo(meta.data_through_week);
  DATES = (meta.dates || {})[meta.season] || {};
  const opts = key => ({ weather: wx, ov: getOv(gid, key) });
  app.innerHTML = `
    <section class="pad gamehead">
      <a href="#/" class="back">‹ Games</a>
      <h1>${g.away} @ ${g.home}</h1>
      <p class="muted small">${kickoff(g.kickoff)} · ${g.home} ${g.spread > 0 ? '-' : '+'}${Math.abs(g.spread ?? 0)} · O/U ${g.total ?? '-'} · implied ${g.away} ${g.implied[g.away] ?? '-'}, ${g.home} ${g.implied[g.home] ?? '-'}
      · weather: <b>${esc(WEATHER[wx]?.label || wx)}</b>${g.odds_fetched ? ` · FanDuel lines ${ago(g.odds_fetched)}` : ' · lines are estimates (tap a line to change it)'}</p>
      ${g.note ? `<p class="note">${esc(g.note)}</p>` : ''}
    </section>
    <nav class="tabs">${TABS.map(([k, l]) => `<a href="#/game/${gid}/${k}" class="${k === tab ? 'on' : ''}">${l}</a>`).join('')}</nav>
    <section id="tab"></section>`;
  const el = $('#tab');
  const draw = () => {
    if (tab === 'top') return topTab(el, g, opts, weeks);
    if (STAT[tab]) return propTab(el, g, tab, opts, weeks);
    if (tab === 'td') return tdTab(el, g, weeks);
    if (tab === 'streaks') return streakTab(el, g, opts, weeks);
    if (tab === 'q1') return q1Tab(el, g, weeks);
    if (tab === 'matchup') return matchupTab(el, g);
    if (tab === 'info') return infoTab(el, g, () => gamePage(gid, tab));
  };
  draw();
  el.addEventListener('change', e => {
    const t = e.target;
    if (!t.dataset.k) return;
    setOv(gid, t.dataset.k, { [t.dataset.f]: t.value === '' ? '' : (t.dataset.f === 'side' ? t.value : Number(t.value)) });
    setTimeout(draw);
  });
  el.addEventListener('click', e => {
    const b = e.target.closest('[data-add]');
    if (b) { addLeg(JSON.parse(b.dataset.add)); b.textContent = '✓ Added'; b.disabled = true; }
    const x = e.target.closest('[data-toggle]');
    if (x) x.closest('.prop').classList.toggle('open');
  });
}

function legFor(g, m, s) {
  return { gid: g.game_id, game: `${g.away} @ ${g.home}`, pid: m.pid, player: m.player, team: m.team, role: m.role, stat: m.stat, side: s.side, line: s.line, p: +s.final.toFixed(4), label: `${m.player} ${s.side} ${s.line} ${STAT_SHORT[m.stat]}` };
}

function propCard(g, m, s, weeks, rank) {
  const ov = getOv(g.game_id, m.key);
  const line = s.line;
  const reasons = [...(m.adj_notes || [])];
  if (s.wx) reasons.push(`Weather ${sgn(s.wx)}`);
  if (s.user) reasons.push(`Your adjustment ${sgn(s.user)}`);
  return `
  <article class="prop ${s.verdict.v.toLowerCase()}">
    <div class="row1">
      ${rank ? `<span class="rank">${rank}</span>` : ''}
      <div class="who"><a href="#/player/${m.team}/${m.pid}"><b>${esc(m.player)}</b></a> <span class="muted small">${m.team} ${m.role || m.pos} vs ${m.opp}</span>
        ${m.status ? `<span class="tag inj">${esc(m.status)}</span>` : ''}${(m.flags || []).map(f => `<span class="tag">${flagText[f] || f}</span>`).join('')}</div>
      ${badge(s.verdict, s.assumed)}
    </div>
    <div class="row2">
      <span class="stat">${STAT_SHORT[m.stat]}</span>
      <select data-k="${m.key}" data-f="side" aria-label="Side"><option value="">Best side (${s.side})</option><option ${ov.side === 'Over' ? 'selected' : ''}>Over</option><option ${ov.side === 'Under' ? 'selected' : ''}>Under</option></select>
      <label>Line <input type="number" step="0.5" inputmode="decimal" data-k="${m.key}" data-f="line" value="${ov.line ?? ''}" placeholder="${m.line}"></label>
      <span class="src ${m.src === 'FanDuel' && ov.line === undefined ? 'fd' : 'muted'}">${ov.line !== undefined ? 'yours' : m.src === 'FanDuel' ? 'FanDuel' : 'est.'}</span>
    </div>
    <div class="nums">
      <div><small>Final</small><b>${pct(s.final, 1)}</b></div>
      <div><small>Fair</small><b>${fmtOdds(fair(s.final))}</b></div>
      <div><small>Book</small><input type="number" inputmode="numeric" data-k="${m.key}" data-f="${s.side === 'Over' ? 'over' : 'under'}" value="${ov[s.side === 'Over' ? 'over' : 'under'] ?? ''}" placeholder="${fmtOdds(s.side === 'Over' ? m.over : m.under) || '-110'}"></div>
      <div><small>Edge${s.assumed ? ' (vs -110)' : ''}</small><b class="${s.edge >= 0 ? 'pos' : 'neg'}">${sgn(s.edge * 100, 1)}%</b></div>
      <div><small>Hit 2026</small><b>${s.h26}/${s.n26}</b></div>
      <div><small>Last 10</small><b>${s.hl}/${s.nl}</b></div>
    </div>
    ${chips(m, line, s.side, weeks)}
    <div class="why small">${esc(s.verdict.why)}${s.assumed ? ' (vs -110: no price yet)' : ''}${reasons.length ? ' · ' + esc(reasons.join(' · ')) : ''}${(m.notes || []).length ? ' · ' + esc(m.notes.join(' · ')) : ''}</div>
    <div class="actions"><button class="link" data-toggle>Details</button><button class="link" data-add='${esc(JSON.stringify(legFor(g, m, s)))}'>+ Parlay</button></div>
    <div class="details small">
      <table>
        <tr><td>Dashboard model</td><td>${pct(s.dash, 1)}</td><td class="muted">proj ${m.dash[2]}, mean ${m.dash[0].toFixed(1)}, SD ${m.dash[1].toFixed(1)}</td></tr>
        <tr><td>SOS model</td><td>${pct(s.sos, 1)}</td><td class="muted">${m.sos ? `proj ${m.sos[2]}` : 'no 2026 sample'}</td></tr>
        <tr><td>Season hit</td><td>${pct(s.h26 / s.n26)}</td><td class="muted">avg ${m.avg}, median ${m.med}</td></tr>
        <tr><td>Last-10 hit</td><td>${pct(s.hl / s.nl)}</td><td class="muted">${m.l10.join(', ')}</td></tr>
        <tr><td>Model Score</td><td>${pct(s.model, 1)}</td><td class="muted">0.35 / 0.25 / 0.20 / 0.20</td></tr>
        <tr><td>Matchup + weather + yours</td><td>${sgn(s.auto + s.wx + s.user)}</td><td class="muted">${m.rm ? `${m.opp} vs ${m.role}: allows ${m.rm.allowed}/g, offenses it faced avg ${m.rm.faced}, league ${m.rm.league} (rank ${m.rm.rank}, 1 = toughest)` : ''}</td></tr>
        ${s.roleEst !== null ? `<tr><td>Role Estimate</td><td>${pct(s.roleEst, 1)}</td><td class="muted">${s.flipWarn ? 'Warning: flips against both models' : 'replaces the model'}</td></tr>` : ''}
      </table>
      <div class="edits">
        <label>Adjust Over by <input type="number" step="0.005" data-k="${m.key}" data-f="adj" value="${ov.adj ?? ''}" placeholder="0.000"></label>
        <label>Role Estimate % (Over) <input type="number" step="1" data-k="${m.key}" data-f="est" value="${ov.est ?? ''}" placeholder="none"></label>
      </div>
    </div>
  </article>`;
}

function topTab(el, g, opts, weeks) {
  const all = g.props.map(k => g.models[k]).map(m => ({ m, s: best(m, opts(m.key)) }));
  all.sort((a, b) => b.s.final - a.s.final);
  const top = all.filter(x => !x.s.guard).slice(0, 15);
  el.innerHTML = `<p class="pad small muted">Best leg from every prop, ranked by Final chance. Edges use FanDuel prices when loaded, otherwise -110. Your edits are saved on this device.</p>
    <div class="list">${top.map((x, i) => propCard(g, x.m, x.s, weeks, i + 1)).join('')}</div>`;
}

function propTab(el, g, stat, opts, weeks) {
  const all = g.props.map(k => g.models[k]).filter(m => m.stat === stat).map(m => ({ m, s: best(m, opts(m.key)) }));
  all.sort((a, b) => b.s.final - a.s.final);
  const play = all.filter(x => x.s.verdict.v !== 'PASS').slice(0, 7);
  const rest = all.filter(x => !play.includes(x));
  el.innerHTML = `<div class="list">${play.map((x, i) => propCard(g, x.m, x.s, weeks, i + 1)).join('') || '<p class="pad muted">No BET or LEAN plays at current lines and prices.</p>'}</div>
    <h3 class="pad">Checked, not played (${rest.length})</h3>
    <div class="list">${rest.map(x => propCard(g, x.m, x.s, weeks)).join('')}</div>`;
}

function tdTab(el, g, weeks) {
  const ov = k => getOv(g.game_id, `td:${k}`);
  const rows = g.td.map(t => {
    const o = ov(t.pid);
    const any = o.any ?? t.any_odds, first = o.first ?? t.first_odds;
    const ea = implied(any) !== null ? t.p_any - implied(any) : null, ef = implied(first) !== null ? t.p_first - implied(first) : null;
    const by = Object.fromEntries(t.wk.map((w, i) => [w, t.tdw[i]]));
    return `<tr>
      <td><a href="#/player/${t.team}/${t.pid}">${esc(t.player)}</a><div class="muted small">${t.team} ${t.pos} · ${t.tds} TD in ${t.g} · i10 ${t.i10c}c/${t.i10t}t</div></td>
      <td><b>${pct(t.p_any, 1)}</b><div class="muted small">fair ${fmtOdds(fair(t.p_any))}</div></td>
      <td><input type="number" data-k="td:${t.pid}" data-f="any" value="${o.any ?? ''}" placeholder="${fmtOdds(t.any_odds) || 'odds'}"></td>
      <td class="${ea == null ? '' : ea >= 0 ? 'pos' : 'neg'}">${ea == null ? '' : sgn(ea * 100, 1) + '%'}</td>
      <td><b>${pct(t.p_first, 1)}</b><div class="muted small">fair ${fmtOdds(fair(t.p_first))}</div></td>
      <td><input type="number" data-k="td:${t.pid}" data-f="first" value="${o.first ?? ''}" placeholder="${fmtOdds(t.first_odds) || 'odds'}"></td>
      <td class="${ef == null ? '' : ef >= 0 ? 'pos' : 'neg'}">${ef == null ? '' : sgn(ef * 100, 1) + '%'}</td>
      <td>${gameBoxes(t.team, weeks, w => by[w], v => v > 0)}</td>
      <td><button class="link" data-add='${esc(JSON.stringify({ gid: g.game_id, game: `${g.away} @ ${g.home}`, pid: t.pid, player: t.player, team: t.team, stat: 'anytime_td', side: 'Yes', p: t.p_any, label: `${t.player} anytime TD` }))}'>+ Parlay</button></td>
    </tr>`;
  }).join('');
  el.innerHTML = `<p class="pad small muted">λ = half shrunk recent TD rate, half inside-10 usage (0.30 per carry, 0.361 per target), scaled by game script and the defense's TD factor, then calibrated so each team's total matches implied points × 0.105. P(anytime) = 1 − e^−λ.</p>
    <div class="scroll"><table class="grid"><thead><tr><th>Player</th><th>Anytime</th><th>Book</th><th>Edge</th><th>First TD</th><th>Book</th><th>Edge</th><th>TDs by week</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function streakTab(el, g, opts, weeks) {
  const rows = g.streaks.map(st => {
    const m = g.models[st.key];
    const s = score(m, 'Over', st.line, opts(st.key));
    return { st, m, s };
  }).sort((a, b) => b.s.final - a.s.final).slice(0, 15);
  el.innerHTML = `<p class="pad small muted">Players who hit a line in 3+ straight games. The alt line sits on the streak floor (rounded to a standard alt step), graded by the model at that line: Strong 80%+, Good 70-79%, Fair 60-69%, Fade risk below 60%.</p>
  <div class="list">${rows.map(({ st, m, s }) => `
    <article class="prop">
      <div class="row1"><div class="who"><a href="#/player/${m.team}/${m.pid}"><b>${esc(m.player)}</b></a> <span class="muted small">${m.team} ${m.role || m.pos} vs ${m.opp}</span></div>
        <span class="badge grade-${streakGrade(s.final).split(' ')[0].toLowerCase()}">${streakGrade(s.final)}</span></div>
      <div class="row2"><span class="stat">${st.alt}+ ${STAT_SHORT[m.stat]}</span><span>${st.streak} straight: ${st.vals.join(', ')}</span></div>
      <div class="nums"><div><small>Model</small><b>${pct(s.final, 1)}</b></div><div><small>Fair</small><b>${fmtOdds(fair(s.final))}</b></div>
        <div><small>Floor</small><b>${st.floor}</b></div><div><small>Streak avg</small><b>${st.avg}</b></div><div><small>Season</small><b>${s.h26}/${s.n26}</b></div><div><small>Last 10</small><b>${s.hl}/${s.nl}</b></div></div>
      ${chips(m, st.line, 'Over', weeks)}
      <div class="actions"><button class="link" data-add='${esc(JSON.stringify(legFor(g, m, s)))}'>+ Parlay</button></div>
    </article>`).join('') || '<p class="pad muted">No active 3+ game streaks.</p>'}</div>`;
}

function q1Tab(el, g, weeks) {
  const rows = g.q1.rows.map(r => {
    const ov = getOv(g.game_id, `q1:${r.key}`);
    const line = ov.line !== undefined ? Number(ov.line) : r.line;
    const allowed = g.q1.allowed[`${r.opp}|${r.pos}|${r.stat}`];
    const o = scoreQ1(r, 'Over', line, allowed, ov), u = scoreQ1(r, 'Under', line, allowed, ov);
    const s = ov.side === 'Over' ? o : ov.side === 'Under' ? u : (o.final >= u.final ? o : u);
    return { r, s, ov, allowed, line };
  }).sort((a, b) => b.s.final - a.s.final);
  el.innerHTML = `<p class="pad small muted">1st-quarter splits from play-by-play. Base = average of shrunk hit rates (hits+2)/(n+4) for 2026 and the last 10 games, plus a matchup nudge from what the opponent allows in Q1 vs league (capped at ±3%). Lines are typical estimates: type the real ones.</p>
  <div class="list">${rows.map(({ r, s, ov, allowed, line }) => `
    <article class="prop ${s.verdict.v.toLowerCase()}">
      <div class="row1"><div class="who"><a href="#/player/${r.team}/${r.pid}"><b>${esc(r.player)}</b></a> <span class="muted small">${r.team} ${r.pos} vs ${r.opp}</span></div>${badge(s.verdict)}</div>
      <div class="row2"><span class="stat">1Q ${STAT_SHORT[r.stat]}</span>
        <select data-k="q1:${r.key}" data-f="side"><option value="">Best side (${s.side})</option><option ${ov.side === 'Over' ? 'selected' : ''}>Over</option><option ${ov.side === 'Under' ? 'selected' : ''}>Under</option></select>
        <label>Line <input type="number" step="0.5" data-k="q1:${r.key}" data-f="line" value="${ov.line ?? ''}" placeholder="${r.line}"></label></div>
      <div class="nums"><div><small>Final</small><b>${pct(s.final, 1)}</b></div><div><small>Fair</small><b>${fmtOdds(fair(s.final))}</b></div>
        <div><small>Book</small><input type="number" data-k="q1:${r.key}" data-f="${s.side === 'Over' ? 'over' : 'under'}" value="${ov[s.side === 'Over' ? 'over' : 'under'] ?? ''}" placeholder="-110"></div>
        <div><small>Edge${s.assumed ? ' (vs -110)' : ''}</small><b class="${s.edge >= 0 ? 'pos' : 'neg'}">${sgn(s.edge * 100, 1)}%</b></div>
        <div><small>Base</small><b>${pct(s.base, 1)}</b></div><div><small>Opp Q1 allowed / league</small><b>${allowed?.[0] ?? '-'} / ${allowed?.[1] ?? '-'}</b></div></div>
      ${chips({ team: r.team, wk: r.wk, s26: r.s26 }, line, s.side, weeks)}
      <div class="actions"><button class="link" data-add='${esc(JSON.stringify({ gid: g.game_id, game: `${g.away} @ ${g.home}`, pid: r.pid, player: r.player, team: r.team, stat: '1q_' + r.stat, side: s.side, line, p: +s.final.toFixed(4), label: `${r.player} 1Q ${s.side} ${line} ${STAT_SHORT[r.stat]}` }))}'>+ Parlay</button></div>
    </article>`).join('')}</div>`;
}

async function matchupTab(el, g) {
  const D = await get('defense.json');
  const block = (off, def) => {
    const d = D[def];
    const roles = ['QB1', 'RB1', 'RB2', 'WR1', 'WR2', 'WR3', 'TE1'];
    const stats = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions'];
    const rows = [];
    for (const role of roles) for (const st of stats) {
      const x = d?.roles?.[role]?.[st];
      if (!x || !relevant(role, st)) continue;
      const vsF = x.faced ? x.allowed / x.faced - 1 : null, vsL = x.allowed / x.league - 1;
      rows.push(`<tr><td>${role}</td><td>${STAT_SHORT[st]}</td><td>${x.allowed}</td><td>${x.faced ?? ''}</td><td>${x.league}</td>
        <td class="${vsF > 0 ? 'pos' : 'neg'}">${vsF == null ? '' : sgn(vsF * 100, 0) + '%'}</td><td class="${vsL > 0 ? 'pos' : 'neg'}">${sgn(vsL * 100, 0)}%</td><td><b>${x.rank}</b></td><td class="muted">${x.n}</td></tr>`);
    }
    return `<h3 class="pad">${off} offense vs <a href="#/defense/${def}">${def} defense</a></h3>
      <div class="scroll"><table class="grid"><thead><tr><th>Role</th><th>Stat</th><th>Allowed/g</th><th>Faced avg</th><th>League</th><th>vs Faced</th><th>vs League</th><th>Rank</th><th>G</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
  };
  el.innerHTML = `<p class="pad small muted">What each defense allows to each depth role, compared with what the offenses it faced normally produce and with the league. Rank 1 = toughest of 32. Green = good for the Over.</p>${block(g.away, g.home)}${block(g.home, g.away)}`;
}

function infoTab(el, g, redraw) {
  const wx = weatherOf(g);
  el.innerHTML = `
    <section class="pad">
      <h3>Weather</h3>
      <p class="small muted">${esc(g.stadium || '')} ${g.roof ? `(${esc(g.roof)})` : ''}. Check the kickoff forecast on <a href="https://www.mysportsweather.com/nfl" target="_blank" rel="noopener">MySportsWeather</a>, then pick the condition. It applies the standard haircuts to every prop in this game.</p>
      <select id="wx">${Object.entries(WEATHER).map(([k, v]) => `<option value="${k}" ${k === wx ? 'selected' : ''}>${v.label}</option>`).join('')}</select>
      <h3>QB situation</h3>
      <p class="small">${Object.entries(g.backup_qb).map(([t, b]) => `${t}: ${b ? '<b>backup QB likely</b> (−0.03 on receiving Overs)' : 'usual starter'}`).join(' · ')}</p>
      <h3>Injury report</h3>
      <div class="scroll"><table class="grid"><thead><tr><th>Team</th><th>Player</th><th>Pos</th><th>Injury</th><th>Practice</th><th>Game status</th></tr></thead><tbody>
      ${g.injuries.map(i => `<tr><td>${i.team}</td><td>${esc(i.player)}</td><td>${esc(i.pos)}</td><td>${esc(i.injury)}</td><td class="small">${esc(i.practice.replace(' Participation in Practice', '').replace('Did Not Participate In Practice', 'DNP'))}</td><td><b>${esc(i.status)}</b></td></tr>`).join('') || '<tr><td colspan="6" class="muted">No report yet this week.</td></tr>'}
      </tbody></table></div>
      <p class="small muted">From the official reports via nflverse, refreshed several times a day. Final statuses and inactives come about 90 minutes before kickoff.</p>
    </section>`;
  $('#wx', el).addEventListener('change', e => { store.set(`wx:${g.game_id}`, e.target.value); setTimeout(redraw); });
}

// ---------- player page ----------
async function playerPage(team, pid) {
  const [players, meta] = await Promise.all([get(`team/${team}.json`), get('meta.json')]);
  const p = players.find(x => x.pid === pid);
  if (!p) throw new Error('player not found');
  const gameDate = x => { const d = meta.dates?.[x.s]?.[x.t]?.[x.w]; return d ? shortDate(d[0]) + (x.s !== meta.season ? ` '${String(x.s).slice(2)}` : '') : `Wk ${x.w}`; };
  const cur = p.games.filter(x => x.s === meta.season);
  const prev = p.games.filter(x => x.s !== meta.season);
  const isQB = p.pos === 'QB', isRB = p.pos === 'RB';
  const cols = isQB ? [['py', 'Pass'], ['att', 'Att'], ['ptd', 'PTD'], ['ry', 'Rush'], ['car', 'Car'], ['td', 'Rush TD']]
    : isRB ? [['ry', 'Rush'], ['car', 'Car'], ['rey', 'Rec Yds'], ['rec', 'Rec'], ['tgt', 'Tgt'], ['td', 'TD']]
      : [['rey', 'Rec Yds'], ['rec', 'Rec'], ['tgt', 'Tgt'], ['ry', 'Rush'], ['td', 'TD']];
  const avg = (arr, k) => arr.length ? (arr.reduce((a, x) => a + (x[k] || 0), 0) / arr.length).toFixed(1) : '-';
  const qkeys = isQB ? [['pass_yds', 'Pass yds'], ['rush_yds', 'Rush yds']] : isRB ? [['rush_yds', 'Rush yds'], ['rec_yds', 'Rec yds'], ['rec', 'Rec']] : [['rec_yds', 'Rec yds'], ['rec', 'Rec']];
  const qavg = (k, i) => { const g = cur.filter(x => x.q); return g.length ? (g.reduce((a, x) => a + x.q[k][i], 0) / g.length).toFixed(1) : '-'; };
  const log = arr => `<div class="scroll"><table class="grid"><thead><tr><th>Date</th><th>Opp</th><th>Role</th><th>Snap</th>${cols.map(c => `<th>${c[1]}</th>`).join('')}<th>Q1-Q4 (${qkeys[0][1]})</th></tr></thead><tbody>
    ${arr.slice().reverse().map(x => `<tr><td>${gameDate(x)}</td><td><a href="#/defense/${x.o}">${x.o}</a></td><td>${x.role || ''}</td><td>${x.snap != null ? pct(x.snap) : ''}</td>${cols.map(c => `<td>${x[c[0]]}</td>`).join('')}<td class="muted">${x.q ? x.q[qkeys[0][0]].join(' / ') : ''}</td></tr>`).join('')}</tbody></table></div>`;
  // current streaks at standard lines
  const ladders = isQB ? [['py', [150, 175, 200, 225, 250, 275, 300]]] : isRB ? [['ry', [20, 30, 40, 50, 60, 70, 80, 100]], ['rec', [2, 3, 4]]] : [['rey', [20, 30, 40, 50, 60, 70, 80, 100]], ['rec', [2, 3, 4, 5, 6, 7]]];
  const streaks = [];
  for (const [k, lad] of ladders) for (const X of lad) {
    let n = 0; for (const x of cur.slice().reverse()) { if (x[k] >= X) n++; else break; }
    if (n >= 3) streaks.push(`${X}+ ${cols.find(c => c[0] === k)?.[1] || k}: ${n} straight`);
  }
  app.innerHTML = `
    <section class="pad">
      <a href="javascript:history.back()" class="back">‹ Back</a>
      <div class="phead">${p.headshot ? `<img src="${esc(p.headshot)}" alt="" loading="lazy">` : ''}<div><h1>${esc(p.player)}</h1><p class="muted">${team} · ${p.pos} · current role ${p.role || '-'}</p></div></div>
      <div class="nums wide">${cols.map(c => `<div><small>${c[1]} avg</small><b>${avg(cur, c[0])}</b></div>`).join('')}<div><small>Games</small><b>${cur.length}</b></div></div>
      <h3>Quarter splits (${meta.season} average)</h3>
      <div class="scroll"><table class="grid"><thead><tr><th></th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th></tr></thead><tbody>
        ${qkeys.map(([k, l]) => `<tr><td>${l}</td>${[0, 1, 2, 3].map(i => `<td>${qavg(k, i)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <h3>Active streaks</h3><p>${streaks.length ? streaks.map(esc).join(' · ') : '<span class="muted">None at 3+ games</span>'}</p>
      <h3>${meta.season} game log</h3>${log(cur)}
      ${prev.length ? `<h3>${meta.season - 1} game log</h3>${log(prev)}` : ''}
    </section>`;
}

async function playersPage() {
  const list = await get('players.json');
  app.innerHTML = `<section class="pad"><h1>Players</h1><input id="q" type="search" placeholder="Search a player or team" autofocus><div id="res" class="plist"></div></section>`;
  const draw = q => {
    q = q.toLowerCase();
    const r = list.filter(p => !q || p.player.toLowerCase().includes(q) || p.team.toLowerCase() === q).slice(0, 80);
    $('#res').innerHTML = r.map(p => `<a href="#/player/${p.team}/${p.pid}">${esc(p.player)} <span class="muted small">${p.team} ${p.pos} ${p.role || ''}</span></a>`).join('');
  };
  $('#q').addEventListener('input', e => draw(e.target.value));
  draw('');
}

// ---------- defense page ----------
async function defensePage(team) {
  const D = await get('defense.json');
  const teams = Object.keys(D).sort();
  team = team || teams[0];
  const d = D[team];
  const stats = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds'];
  const label = s => STAT_SHORT[s] || 'TDs';
  const rel = { QB: ['passing_yards', 'rushing_yards', 'rush_rec_tds'], RB: ['rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds'], WR: ['receiving_yards', 'receptions', 'rush_rec_tds'], TE: ['receiving_yards', 'receptions', 'rush_rec_tds'] };
  const posT = ['QB', 'RB', 'WR', 'TE'].map(pos => `<tr><td>${pos}</td>${stats.map(s => { const x = d.pos?.[pos]?.[s]; return x && rel[pos].includes(s) ? `<td>${x.allowed} <span class="muted small">#${x.rank}</span></td>` : '<td class="muted">·</td>'; }).join('')}</tr>`).join('');
  const roleRows = [];
  for (const role of ['QB1', 'RB1', 'RB2', 'WR1', 'WR2', 'WR3', 'TE1']) for (const s of ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']) {
    const x = d.roles?.[role]?.[s];
    if (!x || !relevant(role, s)) continue;
    roleRows.push(`<tr><td>${role}</td><td>${STAT_SHORT[s]}</td><td>${x.allowed}</td><td>${x.faced ?? ''}</td><td>${x.league}</td><td><b>${x.rank}</b></td></tr>`);
  }
  const qRows = [];
  for (const pos of ['QB', 'RB', 'WR', 'TE']) for (const s of ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']) {
    const x = d.quarters?.[pos]?.[s];
    if (!x || (x.league[0] || 0) < 0.5) continue;
    qRows.push(`<tr><td>${pos}</td><td>${STAT_SHORT[s]}</td>${x.allowed.map((a, i) => `<td class="${a > x.league[i] ? 'pos' : 'neg'}">${a} <span class="muted small">/ ${x.league[i]}</span></td>`).join('')}</tr>`);
  }
  const tm = d.team;
  app.innerHTML = `<section class="pad">
    <h1>Defense: <select id="team">${teams.map(t => `<option ${t === team ? 'selected' : ''}>${t}</option>`).join('')}</select></h1>
    ${tm ? `<div class="nums wide"><div><small>Sacks/g</small><b>${tm.sacks.pg} <span class="muted small">#${tm.sacks.rank}</span></b></div><div><small>INT/g</small><b>${tm.ints.pg} <span class="muted small">#${tm.ints.rank}</span></b></div><div><small>Takeaways/g</small><b>${tm.takeaways.pg} <span class="muted small">#${tm.takeaways.rank}</span></b></div><div><small>D/ST TD/g</small><b>${tm.def_td.pg}</b></div></div>` : ''}
    <h3>Allowed per game by position (rank: 1 = toughest)</h3>
    <div class="scroll"><table class="grid"><thead><tr><th>Pos</th>${stats.map(s => `<th>${label(s)}</th>`).join('')}</tr></thead><tbody>${posT}</tbody></table></div>
    <h3>Allowed to each depth role vs offenses faced vs league</h3>
    <div class="scroll"><table class="grid"><thead><tr><th>Role</th><th>Stat</th><th>Allowed/g</th><th>Faced avg</th><th>League</th><th>Rank</th></tr></thead><tbody>${roleRows.join('')}</tbody></table></div>
    <h3>By quarter (allowed / league)</h3>
    <div class="scroll"><table class="grid"><thead><tr><th>Pos</th><th>Stat</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th></tr></thead><tbody>${qRows.join('')}</tbody></table></div>
  </section>`;
  $('#team').addEventListener('change', e => { location.hash = `#/defense/${e.target.value}`; });
}

// ---------- parlay builder ----------
function addLeg(l) {
  const cur = legs().filter(x => !(x.gid === l.gid && x.label === l.label));
  cur.push(l);
  setLegs(cur);
}
function parlayPage() {
  const L = legs();
  const odds = store.get('parlay_odds', '');
  const r = L.length ? parlay(L) : null;
  const imp = implied(odds);
  app.innerHTML = `<section class="pad">
    <h1>Parlay builder</h1>
    <p class="small muted">Add legs with "+ Parlay" on any prop. Legs multiply as independent; known pairs (both lead backs, both WR1s in one game) get the measured adjustment.</p>
    <div class="list">${L.map((l, i) => `<div class="leg"><div><b>${esc(l.label)}</b><div class="muted small">${esc(l.game)}</div></div>
      <label>Chance <input type="number" step="0.1" data-i="${i}" value="${(l.p * 100).toFixed(1)}">%</label><button class="link" data-del="${i}">Remove</button></div>`).join('') || '<p class="muted">No legs yet.</p>'}</div>
    ${r ? `<div class="nums wide">
      <div><small>Independent</small><b>${pct(r.indep, 1)}</b></div>
      <div><small>Adjusted</small><b>${pct(r.adj, 1)}</b></div>
      <div><small>Fair odds</small><b>${fmtOdds(fair(r.adj))}</b></div>
      <div><small>Book odds</small><input id="podds" type="number" value="${odds}" placeholder="+250"></div>
      <div><small>Edge</small><b class="${imp !== null && r.adj - imp >= 0 ? 'pos' : 'neg'}">${imp !== null ? sgn((r.adj - imp) * 100, 1) + '%' : ''}</b></div></div>
      ${r.notes.length ? `<ul class="small">${[...new Set(r.notes)].map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      <button id="clear" class="link">Clear all legs</button>` : ''}
  </section>`;
  app.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', () => { const x = legs(); x.splice(+b.dataset.del, 1); setLegs(x); setTimeout(parlayPage); }));
  app.querySelectorAll('[data-i]').forEach(b => b.addEventListener('change', () => { const x = legs(); x[+b.dataset.i].p = Math.max(0.01, Math.min(0.99, b.value / 100)); setLegs(x); setTimeout(parlayPage); }));
  $('#podds')?.addEventListener('change', e => { store.set('parlay_odds', e.target.value); setTimeout(parlayPage); });
  $('#clear')?.addEventListener('click', () => { setLegs([]); setTimeout(parlayPage); });
}

function helpPage() {
  app.innerHTML = `<section class="pad prose">
    <h1>How it works</h1>
    <p><b>Final</b> = Model Score + matchup + weather + your adjustment. Model Score = 0.35 Dashboard model + 0.25 SOS model + 0.20 season hit rate + 0.20 last-10 hit rate.</p>
    <p><b>Matchup</b>: depth-role rank of the defense (1 = toughest): ranks 1-5 / 28-32 move the Over by ∓/±0.03, ranks 6-10 / 23-27 by ∓/±0.015. A likely backup QB takes 0.03 off receiving Overs.</p>
    <p><b>Verdict</b>: BET when the edge over the book's implied chance is 5%+, LEAN at 2-5%, otherwise PASS. Without a book price the edge is measured against -110.</p>
    <p><b>Guardrails</b>: no Unders when a player's role just grew (usage jump or a teammate at his position is out). A Role Estimate that flips against both models is flagged.</p>
    <p><b>Lines</b>: FanDuel when the odds feed is on; otherwise an estimate from the player's last-10 median. Type the real line and price in any card; it's saved on this device only.</p>
    <p><b>Data</b>: nflverse stats, snaps, play-by-play and injury reports, refreshed automatically several times a day.</p>
    <p><b>Add to your phone</b>: in Safari tap Share → Add to Home Screen; in Chrome tap ⋮ → Add to Home screen.</p>
  </section>`;
}

updateParlayCount();
route();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
