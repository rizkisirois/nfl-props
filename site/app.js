import { STAT, STAT_SHORT, WEATHER, score, best, parlay, fair, implied, fmtOdds, pct, sgn } from './model.js';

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
// Weather: your own pick on this device wins, then the hand setting in config/overrides.json, then the kickoff forecast.
const weatherOf = g => store.get(`wx2:${g.game_id}`, null) || g.weather || (g.roof === 'dome' || g.roof === 'closed' ? 'dome' : 'clear');
function forecastText(f) {
  if (!f) return '';
  if (f.temp == null) return '';
  const bits = [`${f.temp}°F`];
  if (f.feels != null && Math.abs(f.feels - f.temp) >= 5) bits.push(`feels like ${f.feels}°F`);
  if (f.wind != null) bits.push(`wind ${f.wind} mph${f.gust != null && f.gust - f.wind >= 5 ? ` (gusts ${f.gust})` : ''}`);
  if (f.snow >= 0.1) bits.push(`${f.snow} in of snow`);
  else if (f.precip >= 0.01) bits.push(`${f.precip} in of rain`);
  else if (f.chance != null) bits.push(`${f.chance}% chance of rain`);
  return bits.join(', ');
}
const wxLabel = g => WEATHER[weatherOf(g)]?.label || '';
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
  [/^#\/teams$/, teamsPage],
  [/^#\/help$/, helpPage],
  [/^#\/lookback(?:\/([a-z]+))?(?:\/(\d+))?$/, lookbackPage],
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
          <div class="small">${g.spread != null ? `${g.spread > 0 ? g.home : g.away} favoured by ${Math.abs(g.spread)}` : ''} ${g.total ? `· total ${g.total}` : ''}</div>
          <div class="small muted">${g.implied ? `Expected points: ${g.away} ${g.implied[g.away] ?? '-'}, ${g.home} ${g.implied[g.home] ?? '-'}` : ''}</div>
          <div class="small muted">${g.roof === 'dome' || g.roof === 'closed' ? 'Indoors' : g.forecast ? `${esc(WEATHER[g.weather]?.label || '')}${forecastText(g.forecast) ? ': ' + esc(forecastText(g.forecast)) : ''}` : 'Forecast comes a week out'}</div>
          <div class="small">${g.n_props} props · ${g.n_streaks} streaks ${g.odds_fetched ? '· <span class="fd">FanDuel</span>' : ''}</div>
        </a>`).join('') || '<p class="pad">No upcoming games found.</p>'}
    </section>`;
}

// ---------- game page: Top 20 Props · Streaks · Anytime & First TD · Team View ----------
const TABS = [['props', 'Top 20 Props'], ['streaks', 'Streaks'], ['td', 'Anytime & First TD'], ['team', 'Team View'], ['info', 'Injuries & Weather']];
const PROP_FILTERS = [['all', 'All props'], ['passing_yards', 'Pass Yds'], ['rushing_yards', 'Rush Yds'], ['receiving_yards', 'Rec Yds'], ['receptions', 'Receptions']];
const tier = p => p >= 0.7 ? 'High' : p >= 0.6 ? 'Medium' : 'Low';
const tierBadge = p => `<span class="badge tier-${tier(p).toLowerCase()}">${pct(p)} ${tier(p)}</span>`;

async function gamePage(gid, tab = 'props') {
  if (tab === 'top') tab = 'props';
  const [g, meta] = await Promise.all([get(`game/${gid}.json`), get('meta.json')]);
  const wx = weatherOf(g);
  const weeks = weeksUpTo(meta.data_through_week);
  DATES = (meta.dates || {})[meta.season] || {};
  const opts = key => ({ weather: wx, ov: getOv(gid, key), learn: store.get('useLearn', true) });
  const fav = g.spread > 0 ? g.home : g.away;
  app.innerHTML = `
    <section class="pad gamehead">
      <a href="#/" class="back">‹ This week's games</a>
      <h1>${g.away} @ ${g.home}</h1>
      <p class="muted small">${kickoff(g.kickoff)} · ${fav} by ${Math.abs(g.spread ?? 0)} · total ${g.total ?? '-'} · expected points ${g.away} ${g.implied[g.away] ?? '-'}, ${g.home} ${g.implied[g.home] ?? '-'}
      · ${g.odds_fetched ? `<span class="fd">FanDuel lines</span> ${ago(g.odds_fetched)}` : 'lines are estimates until FanDuel posts'}</p>
      <p class="small">Weather: <a href="#/game/${gid}/info"><b>${esc(wxLabel(g))}</b></a>${g.forecast && forecastText(g.forecast) ? ` <span class="muted">· ${esc(forecastText(g.forecast))}</span>` : ''}</p>
      ${g.note ? `<p class="note">${esc(g.note)}</p>` : ''}
    </section>
    <nav class="tabs">${TABS.map(([k, l]) => `<a href="#/game/${gid}/${k}" class="${k === tab ? 'on' : ''}">${l}</a>`).join('')}</nav>
    <section id="tab"></section>`;
  const el = $('#tab');
  const draw = () => {
    if (tab === 'props') return propsTab(el, g, opts, weeks);
    if (tab === 'streaks') return streakTab(el, g, opts, weeks);
    if (tab === 'td') return tdTab(el, g, weeks);
    if (tab === 'team') return teamView(el, [g.away, g.home], meta);
    if (tab === 'info') return infoTab(el, g, () => gamePage(gid, tab));
  };
  await draw();
  el.addEventListener('change', e => {
    const t = e.target;
    if (!t.dataset.k) return;
    setOv(gid, t.dataset.k, { [t.dataset.f]: t.value === '' ? '' : (t.dataset.f === 'side' ? t.value : Number(t.value)) });
    const open = t.closest('.row')?.dataset.id;
    setTimeout(() => { draw(); if (open) el.querySelector(`.row[data-id="${open}"]`)?.classList.add('open'); });
  });
  el.addEventListener('click', e => {
    const f = e.target.closest('[data-filter]');
    if (f) { store.set('propFilter', f.dataset.filter); draw(); return; }
    const b = e.target.closest('[data-add]');
    if (b) { addLeg(JSON.parse(b.dataset.add)); b.textContent = '✓ Added to parlay'; b.disabled = true; return; }
    if (e.target.closest('a, input, select, button, .details')) return;
    const r = e.target.closest('.row');
    if (r) r.classList.toggle('open');
  });
}

function propFilterBar() {
  const cur = store.get('propFilter', 'all');
  return `<div class="filters">${PROP_FILTERS.map(([k, l]) => `<button data-filter="${k}" class="${k === cur ? 'on' : ''}">${l}</button>`).join('')}</div>`;
}
const passFilter = stat => { const f = store.get('propFilter', 'all'); return f === 'all' || f === stat; };
const twoTeams = (g, fn) => `<div class="split">${[g.away, g.home].map(t => `<div><h2 class="teamh">${t}${t === g.home ? ' <span class="muted small">home</span>' : ''}</h2>${fn(t)}</div>`).join('')}</div>`;

function legFor(g, m, s) {
  return { gid: g.game_id, game: `${g.away} @ ${g.home}`, pid: m.pid, player: m.player, team: m.team, role: m.role, stat: m.stat, side: s.side, line: s.line, p: +s.final.toFixed(4), label: `${m.player} ${s.side} ${s.line} ${STAT_SHORT[m.stat]}` };
}

// One prop as a simple row; tap it for the details and to type your own line / odds.
// Current run of hits (latest games first; games he missed don't break it) and the longest run this season.
function streakOf(vals, hit) {
  let cur = 0, run = 0, best = 0;
  for (let i = vals.length - 1; i >= 0 && hit(vals[i]); i--) cur++;
  for (const v of vals) { run = hit(v) ? run + 1 : 0; best = Math.max(best, run); }
  return { cur, best };
}
function streakRow(vals, hit) {
  if (!vals.length) return '';
  const { cur, best } = streakOf(vals, hit);
  const now = cur ? `<b class="pos">Hit ${cur} straight game${cur === 1 ? '' : 's'}</b>` : '<b class="neg">Missed his last game</b>';
  return `<tr><td>Streak</td><td colspan="2">${now} <span class="muted">· longest this season ${best}</span></td></tr>`;
}
// Week-by-week results, both models' projections and how the final chance is built (game page and Parlay Builder).
function propDetails(m, s, weeks) {
  return `
      ${chips(m, s.line, s.side, weeks)}
      <table class="kv">
        ${streakRow(m.s26, v => s.side === 'Over' ? v > s.line : v < s.line)}
        <tr><td>Dashboard model</td><td>${pct(s.dash)}</td><td class="muted">projects ${m.dash[2]}</td></tr>
        <tr><td>SOS model</td><td>${pct(s.sos)}</td><td class="muted">${m.sos ? `projects ${m.sos[2]}` : ''}</td></tr>
        <tr><td>Model Score</td><td>${pct(s.model)}</td><td class="muted">both models + hit rates</td></tr>
        <tr><td>Matchup / weather / yours</td><td>${sgn((s.auto + s.wx + s.user) * 100, 1)}%</td><td class="muted">${esc((m.adj_notes || []).join(' · '))}</td></tr>
        ${m.learn ? `<tr><td>Look-back learning</td><td>${s.lb ? sgn(s.lb * 100, 1) + '%' : 'off'}</td><td class="muted"><a href="#/lookback/learned">what past weeks taught it</a></td></tr>` : ''}
        <tr><td><b>Final</b></td><td><b>${pct(s.final, 1)}</b></td><td class="muted">fair odds ${fmtOdds(fair(s.final))}</td></tr>
      </table>
      ${(m.notes || []).length ? `<p class="muted">${esc(m.notes.join(' · '))}</p>` : ''}`;
}
const lineSource = (g, m) => getOv(g.game_id, m.key).line !== undefined ? 'your line' : m.src === 'FanDuel' ? 'FanDuel' : 'estimated line';
const propSummary = (m, s) => `2026 avg ${m.avg} · hit ${s.h26} of ${s.n26} this season · ${s.hl} of ${s.nl} last 10${s.imp !== null ? ` · <span class="${s.edge >= 0 ? 'pos' : 'neg'}">edge ${sgn(s.edge * 100, 1)}%</span>` : ''}`;

function propRow(g, m, s, weeks, rank) {
  const ov = getOv(g.game_id, m.key);
  const oddsKey = s.side === 'Over' ? 'over' : 'under';
  const book = ov[oddsKey] ?? (s.side === 'Over' ? m.over : m.under);
  const lineSrc = lineSource(g, m);
  const warn = [...(m.flags || []).map(f => flagText[f] || f), m.status].filter(Boolean);
  return `
  <article class="row" data-id="${esc(m.key)}">
    <div class="r1">
      <span class="rank">${rank}</span>
      <div class="who"><b>${esc(m.player)}</b> <span class="muted small">${m.role || m.pos}</span>${warn.map(w => `<span class="tag">${esc(w)}</span>`).join('')}</div>
      ${tierBadge(s.final)}
    </div>
    <div class="r2"><b>${STAT[m.stat]} ${s.side.toUpperCase()} ${s.line}</b> <span class="muted small">${lineSrc}${book != null && book !== '' ? ` · ${fmtOdds(book)}` : ''}</span></div>
    <div class="r3 muted small">${propSummary(m, s)}</div>
    <div class="details small">
      ${propDetails(m, s, weeks)}
      <div class="edits">
        <label>Side <select data-k="${m.key}" data-f="side"><option value="">Best (${s.side})</option><option ${ov.side === 'Over' ? 'selected' : ''}>Over</option><option ${ov.side === 'Under' ? 'selected' : ''}>Under</option></select></label>
        <label>Line <input type="number" step="0.5" inputmode="decimal" data-k="${m.key}" data-f="line" value="${ov.line ?? ''}" placeholder="${m.line}"></label>
        <label>Odds <input type="number" inputmode="numeric" data-k="${m.key}" data-f="${oddsKey}" value="${ov[oddsKey] ?? ''}" placeholder="${fmtOdds(s.side === 'Over' ? m.over : m.under) || '-110'}"></label>
        <label>Role estimate % <input type="number" data-k="${m.key}" data-f="est" value="${ov.est ?? ''}" placeholder="none"></label>
      </div>
      <p><a href="#/player/${m.team}/${m.pid}">Player page</a> · <button class="link" data-add='${esc(JSON.stringify(legFor(g, m, s)))}'>+ Add to parlay</button></p>
    </div>
  </article>`;
}

function propsTab(el, g, opts, weeks) {
  const all = g.props.map(k => g.models[k]).filter(m => passFilter(m.stat)).map(m => ({ m, s: best(m, opts(m.key)) }))
    .filter(x => !x.s.guard).sort((a, b) => b.s.final - a.s.final);
  const per = store.get('propFilter', 'all') === 'all' ? 10 : 99;
  el.innerHTML = `${propFilterBar()}
    <p class="pad small muted hint">Best side of each prop, ranked by the model's chance it hits. Tap a row for details or to enter your own line and odds.</p>
    ${twoTeams(g, t => {
      const rows = all.filter(x => x.m.team === t).slice(0, per);
      return rows.map((x, i) => propRow(g, x.m, x.s, weeks, i + 1)).join('') || '<p class="muted pad">No props for this filter.</p>';
    })}`;
}

const LADDER = { y: [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, 100, 125, 150, 175, 200, 225, 250, 275, 300], r: [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] };
const ladderFloor = (stat, x) => { const l = LADDER[stat === 'receptions' ? 'r' : 'y']; let out = l[0]; for (const v of l) if (v <= x) out = v; return out; };

function streakTab(el, g, opts, weeks) {
  const rows = g.streaks.filter(st => passFilter(g.models[st.key].stat)).map(st => {
    const m = g.models[st.key];
    const s = score(m, 'Over', st.line, opts(st.key));
    const avgLine = ladderFloor(m.stat, st.avg);
    return { st, m, s, avgLine, hitAvg: m.s26.filter(v => v >= avgLine).length, hitAlt: m.s26.filter(v => v >= st.alt).length };
  }).sort((a, b) => b.s.final - a.s.final);
  el.innerHTML = `${propFilterBar()}
    <p class="pad small muted hint">Players who hit a prop in 3+ straight games. The alt line sits on the streak's lowest game. Tap a row for every game this season.</p>
    ${twoTeams(g, t => rows.filter(x => x.m.team === t).map(({ st, m, s, avgLine, hitAvg, hitAlt }, i) => `
      <article class="row" data-id="st-${esc(st.key)}">
        <div class="r1"><span class="rank">${i + 1}</span><div class="who"><b>${esc(m.player)}</b> <span class="muted small">${m.role || m.pos}</span></div>${tierBadge(s.final)}</div>
        <div class="r2"><b>${st.alt}+ ${STAT[m.stat]}</b> <span class="muted small">· ${st.streak} straight games</span></div>
        <div class="r3 small">Streak: ${st.vals.join(', ')} <span class="muted">(lowest ${st.floor}, avg ${st.avg})</span></div>
        <div class="r3 muted small">${hitAlt} of ${m.s26.length} this season at ${st.alt}+ · ${avgLine}+ (avg-based) hit ${hitAvg} of ${m.s26.length} · last 10: ${s.hl} of ${s.nl}</div>
        <div class="details small">
          ${chips(m, st.line, 'Over', weeks)}
          <p class="muted">Season avg ${m.avg}, median ${m.med} · Dashboard model ${pct(s.dash)} · SOS model ${pct(s.sos)}</p>
          <p><a href="#/player/${m.team}/${m.pid}">Player page</a> · <button class="link" data-add='${esc(JSON.stringify(legFor(g, m, s)))}'>+ Add to parlay</button></p>
        </div>
      </article>`).join('') || '<p class="muted pad">No active streaks for this filter.</p>')}`;
}

const tdBoxes = (t, weeks) => { const by = Object.fromEntries(t.wk.map((w, j) => [w, t.tdw[j]])); return gameBoxes(t.team, weeks, w => by[w], v => v > 0); };
function tdSummary(t) {
  const ea = implied(t.any_odds) !== null ? t.p_any - implied(t.any_odds) : null;
  return `${t.tds} TDs in ${t.g} games (scored in ${t.tdw.filter(x => x > 0).length}) · inside-10: ${t.i10c} carries, ${t.i10t} targets${t.any_odds ? ` · FanDuel ${fmtOdds(t.any_odds)} <span class="${ea >= 0 ? 'pos' : 'neg'}">edge ${sgn(ea * 100, 1)}%</span>` : ''}`;
}
function tdTab(el, g, weeks) {
  el.innerHTML = `<p class="pad small muted hint">Chance each player scores, from recent touchdowns and red-zone (inside the 10) usage, matched to each team's expected points.</p>
    <div class="list1">${g.td.map((t, i) => {
      return `<article class="row" data-id="td-${t.pid}">
        <div class="r1"><span class="rank">${i + 1}</span><div class="who"><b>${esc(t.player)}</b> <span class="muted small">${t.team} ${t.pos}</span></div>
          <div class="tdp"><span><small>Anytime</small><b>${pct(t.p_any)}</b></span><span><small>First TD</small><b>${pct(t.p_first)}</b></span></div></div>
        <div class="r3 muted small">${tdSummary(t)}</div>
        <div class="details small">${tdBoxes(t, weeks)}<table class="kv">${streakRow(t.tdw, v => v > 0)}</table>
          <p><a href="#/player/${t.team}/${t.pid}">Player page</a> · <button class="link" data-add='${esc(JSON.stringify({ gid: g.game_id, game: `${g.away} @ ${g.home}`, pid: t.pid, player: t.player, team: t.team, stat: 'anytime_td', side: 'Yes', p: t.p_any, label: `${t.player} anytime TD` }))}'>+ Add to parlay</button></p></div>
      </article>`;
    }).join('')}</div>`;
}

// ---------- Team View: per-player averages and recent games, two teams side by side ----------
const TV_STATS = [['rec', 'Receptions'], ['rey', 'Receiving yards'], ['ry', 'Rushing yards'], ['py', 'Passing yards'], ['rr', 'Rush + rec yards'], ['td', 'Rush + rec TDs']];
async function teamView(el, teams, meta) {
  const f = store.get('teamView', { pos: 'All', seasons: 'cur', stat: 'rec', n: 5 });
  const allTeams = Object.keys(meta.dates?.[meta.season] || {}).sort();
  teams = store.get('teamViewTeams', null) && location.hash.startsWith('#/teams') ? store.get('teamViewTeams') : teams;
  const data = await Promise.all(teams.map(t => get(`team/${t}.json`).catch(() => [])));
  const sel = (id, opts, cur) => `<select data-tv="${id}">${opts.map(([v, l]) => `<option value="${v}" ${String(v) === String(cur) ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  const section = (team, players) => {
    const rows = players.filter(p => f.pos === 'All' || p.pos === f.pos).map(p => {
      let gs = p.games.filter(x => f.seasons === 'all' || x.s === meta.season);
      gs = gs.map(x => ({ ...x, rr: x.ry + x.rey }));
      if (!gs.length) return null;
      const n = gs.length, av = k => gs.reduce((a, x) => a + (x[k] || 0), 0) / n;
      const vals = gs.map(x => x[f.stat]);
      const sorted = [...vals].sort((a, b) => a - b);
      const med = n % 2 ? sorted[(n - 1) / 2] : (sorted[n / 2 - 1] + sorted[n / 2]) / 2;
      const last = gs.slice(-f.n).reverse();
      const snaps = gs.slice(-3).map(x => x.snap).filter(x => x != null);
      return { p, n, avg: av(f.stat), l5: vals.slice(-5).reduce((a, b) => a + b, 0) / Math.min(5, n), med, last,
        lastGame: gs[n - 1], snap: snaps.length ? snaps.reduce((a, b) => a + b) / snaps.length : null,
        py: av('py'), car: av('car'), ry: av('ry'), tgt: av('tgt'), rec: av('rec'), rey: av('rey'), rr: av('rr'),
        tds: gs.reduce((a, x) => a + x.td, 0), tdg: gs.filter(x => x.td > 0).length / n };
    }).filter(Boolean).sort((a, b) => b.avg - a.avg);
    const statName = TV_STATS.find(s => s[0] === f.stat)[1];
    const d = x => { const z = meta.dates?.[x.s]?.[x.t]?.[x.w]; return z ? shortDate(z[0]) : `Wk ${x.w}`; };
    return `<h2 class="teamh">${team}</h2><div class="scroll"><table class="grid tv"><thead><tr>
      <th class="stick">Player</th><th>${statName} avg</th><th>Last 5 avg</th><th>Median</th>${Array.from({ length: f.n }, (_, i) => `<th>${i === 0 ? 'Last game' : `${i + 1} games ago`}</th>`).join('')}
      <th>Snap % (last 3)</th><th>Pass yds/g</th><th>Rush att/g</th><th>Rush yds/g</th><th>Targets/g</th><th>Rec/g</th><th>Rec yds/g</th><th>Rush+rec yds/g</th><th>Rush+rec TDs</th><th>Games with a TD</th><th>Last game</th></tr></thead><tbody>
      ${rows.map(r => `<tr><td class="stick"><a href="#/player/${team}/${r.p.pid}">${esc(r.p.player)}</a> <span class="muted small">${r.p.pos}</span></td>
        <td><b>${r.avg.toFixed(1)}</b></td><td>${r.l5.toFixed(1)}</td><td>${r.med}</td>
        ${Array.from({ length: f.n }, (_, i) => r.last[i] ? `<td title="${d(r.last[i])} vs ${r.last[i].o}">${r.last[i][f.stat]}<div class="muted tiny">${d(r.last[i])}</div></td>` : '<td></td>').join('')}
        <td>${r.snap != null ? pct(r.snap) : ''}</td><td>${r.py.toFixed(0)}</td><td>${r.car.toFixed(1)}</td><td>${r.ry.toFixed(1)}</td><td>${r.tgt.toFixed(1)}</td><td>${r.rec.toFixed(1)}</td><td>${r.rey.toFixed(1)}</td><td>${r.rr.toFixed(1)}</td><td>${r.tds}</td><td>${pct(r.tdg)}</td><td>${d(r.lastGame)}</td></tr>`).join('') || '<tr><td class="muted">No players</td></tr>'}
      </tbody></table></div>`;
  };
  el.innerHTML = `<div class="filters tvf">
      ${location.hash.startsWith('#/teams') ? `<label>Team ${sel('t0', allTeams.map(t => [t, t]), teams[0])}</label><label>and ${sel('t1', allTeams.map(t => [t, t]), teams[1])}</label>` : ''}
      <label>Prop ${sel('stat', TV_STATS, f.stat)}</label>
      <label>Position ${sel('pos', ['All', 'QB', 'RB', 'WR', 'TE'].map(x => [x, x]), f.pos)}</label>
      <label>Seasons ${sel('seasons', [['cur', String(meta.season)], ['all', `${meta.season - 1} + ${meta.season}`]], f.seasons)}</label>
      <label>Recent games ${sel('n', [[3, 3], [5, 5], [8, 8]], f.n)}</label>
    </div>
    <div class="stack">${teams.map((t, i) => `<div>${section(t, data[i])}</div>`).join('')}</div>`;
  el.querySelectorAll('[data-tv]').forEach(s => s.addEventListener('change', () => {
    const k = s.dataset.tv;
    if (k === 't0' || k === 't1') { const tt = [...teams]; tt[k === 't0' ? 0 : 1] = s.value; store.set('teamViewTeams', tt); }
    else store.set('teamView', { ...f, [k]: k === 'n' ? Number(s.value) : s.value });
    setTimeout(() => teamView(el, teams, meta));
  }));
}

async function teamsPage() {
  const meta = await get('meta.json');
  app.innerHTML = `<section class="pad"><h1>Team View</h1><p class="small muted">Pick two teams to compare.</p></section><section id="tab"></section>`;
  const saved = store.get('teamViewTeams', null);
  await teamView($('#tab'), saved || ['BUF', 'KC'], meta);
}

function infoTab(el, g, redraw) {
  const wx = weatherOf(g);
  const mine = store.get(`wx2:${g.game_id}`, null);
  el.innerHTML = `
    <section class="pad">
      <h3>Weather</h3>
      <p class="small">${esc(g.stadium || '')}${g.roof ? ` (${esc(g.roof)})` : ''}.
      ${g.forecast && forecastText(g.forecast) ? `Kickoff forecast: <b>${esc(forecastText(g.forecast))}</b>.` : g.roof === 'dome' || g.roof === 'closed' ? 'Played indoors.' : 'The forecast shows up here once the game is within a week.'}</p>
      <p class="small muted">${mine ? 'You picked this setting yourself on this device.' : g.wx_source === 'hand' ? 'Set by hand for everyone.' : g.wx_source === 'forecast' ? `Set automatically from the forecast (Open-Meteo), checked ${ago(g.forecast.fetched)}. It refreshes with every update, about every 3 hours.` : ''}
      Heavy rain = 0.15 in or more over the game (or snow), strong wind = 15 mph or gusts of 30, very cold = 25°F or below. The setting applies the standard haircuts to every prop in this game. You can still change it for yourself:</p>
      <select id="wx"><option value="">Automatic (${esc(WEATHER[g.weather || (g.roof === 'dome' || g.roof === 'closed' ? 'dome' : 'clear')]?.label || '')})</option>${Object.entries(WEATHER).map(([k, v]) => `<option value="${k}" ${mine && k === wx ? 'selected' : ''}>${v.label}</option>`).join('')}</select>
      <h3>QB situation</h3>
      <p class="small">${Object.entries(g.backup_qb).map(([t, b]) => `${t}: ${b ? '<b>backup QB likely</b> (−0.03 on receiving Overs)' : 'usual starter'}`).join(' · ')}</p>
      <h3>Injury report</h3>
      <div class="scroll"><table class="grid"><thead><tr><th>Team</th><th>Player</th><th>Pos</th><th>Injury</th><th>Practice</th><th>Game status</th></tr></thead><tbody>
      ${g.injuries.map(i => `<tr><td>${i.team}</td><td>${esc(i.player)}</td><td>${esc(i.pos)}</td><td>${esc(i.injury)}</td><td class="small">${esc(i.practice.replace(' Participation in Practice', '').replace('Did Not Participate In Practice', 'DNP'))}</td><td><b>${esc(i.status)}</b></td></tr>`).join('') || '<tr><td colspan="6" class="muted">No report yet this week.</td></tr>'}
      </tbody></table></div>
      <p class="small muted">From the official reports via nflverse, refreshed several times a day. Final statuses and inactives come about 90 minutes before kickoff.</p>
    </section>`;
  $('#wx', el).addEventListener('change', e => { if (e.target.value) store.set(`wx2:${g.game_id}`, e.target.value); else localStorage.removeItem(`wx2:${g.game_id}`); setTimeout(redraw); });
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
// The Parlay Builder lists every prop this week the model gives MIN_PARLAY or better, across all games,
// filtered by team and prop type; tap + Add to put a leg in your parlay below.
const MIN_PARLAY = 0.65;
const pbOpen = new Set();
const PB_PROPS = [['passing_yards', 'Pass Yds'], ['rushing_yards', 'Rush Yds'], ['receiving_yards', 'Rec Yds'], ['receptions', 'Receptions'], ['anytime_td', 'Anytime TD']];
async function parlayPage() {
  const [meta, games] = await Promise.all([get('meta.json'), get('games.json')]);
  const full = await Promise.all(games.map(x => get(`game/${x.game_id}.json`).catch(() => null)));
  const learn = store.get('useLearn', true);
  const cands = [];
  for (const g of full.filter(Boolean)) {
    const game = `${g.away} @ ${g.home}`, wx = weatherOf(g);
    for (const k of g.props) {
      const m = g.models[k];
      const s = best(m, { weather: wx, ov: getOv(g.game_id, k), learn });
      if (s.guard) continue;
      cands.push({ g, m, s, game, team: m.team, stat: m.stat, p: s.final, who: m.role || m.pos, status: m.status, what: `${STAT[m.stat]} ${s.side.toUpperCase()} ${s.line}`, leg: legFor(g, m, s) });
    }
    for (const t of g.td || []) {
      cands.push({ g, t, game, team: t.team, stat: 'anytime_td', p: t.p_any, who: t.pos, what: 'Anytime TD',
        leg: { gid: g.game_id, game, pid: t.pid, player: t.player, team: t.team, stat: 'anytime_td', side: 'Yes', p: t.p_any, label: `${t.player} anytime TD` } });
    }
  }
  cands.sort((a, b) => b.p - a.p);
  const allProps = PB_PROPS.map(x => x[0]);
  let picked = store.get('pbProps', allProps).filter(k => allProps.includes(k));
  if (!picked.length) picked = allProps;
  const teams = [...new Set(full.filter(Boolean).flatMap(g => [g.away, g.home]))];
  // Teams you've tapped (any number, from any games); none tapped = all teams.
  const myTeams = store.get('pbTeams', []).filter(t => teams.includes(t));
  const teamOk = c => !myTeams.length || myTeams.includes(c.team);
  const pool = cands.filter(c => picked.includes(c.stat) && teamOk(c));
  const shown = pool.filter(c => c.p >= MIN_PARLAY);
  // A prop type with nothing at 65%+ (often Anytime TD) shows its three closest picks instead, marked as under 65%.
  const near = picked.filter(k => !shown.some(c => c.stat === k)).flatMap(k => pool.filter(c => c.stat === k).slice(0, 3)).sort((a, b) => b.p - a.p);
  DATES = (meta.dates || {})[meta.season] || {};
  const weeks = weeksUpTo(meta.data_through_week);
  const idOf = c => `${c.leg.gid}|${c.leg.label}`;
  const listed = [...shown, ...near];
  const allOn = picked.length === allProps.length;
  const L = legs();
  const inParlay = c => L.some(l => l.gid === c.leg.gid && l.label === c.leg.label);
  const odds = store.get('parlay_odds', '');
  const r = L.length ? parlay(L) : null;
  const imp = implied(odds);
  const notIn = shown.filter(c => !inParlay(c));
  const card = (c, i) => `<article class="row pb ${pbOpen.has(idOf(c)) ? 'open' : ''}" data-pbid="${esc(idOf(c))}">
      <div class="r1"><span class="rank">${i + 1}</span>
        <div class="who"><b>${esc(c.leg.player)}</b> <span class="muted small">${c.team} ${c.who || ''}</span>${c.status ? `<span class="tag">${esc(c.status)}</span>` : ''}</div>
        ${tierBadge(c.p)}</div>
      <div class="r2"><b>${esc(c.what)}</b> <span class="muted small">· ${esc(c.game)} · ${kickoff(c.g.kickoff)}${c.m ? ` · ${lineSource(c.g, c.m)}${c.s.bookOdds != null && c.s.bookOdds !== '' ? ` ${fmtOdds(c.s.bookOdds)}` : ''}` : ''}</span></div>
      <div class="r3 muted small">${c.m ? propSummary(c.m, c.s) : tdSummary(c.t)}</div>
      <div class="details small">${c.m ? propDetails(c.m, c.s, weeks) : `${tdBoxes(c.t, weeks)}<table class="kv">${streakRow(c.t.tdw, v => v > 0)}<tr><td>Anytime TD</td><td><b>${pct(c.t.p_any, 1)}</b></td><td class="muted">fair odds ${fmtOdds(fair(c.t.p_any))}</td></tr></table>`}
        <p><a href="#/player/${c.team}/${c.leg.pid}">Player page</a></p></div>
      <div class="r3">${inParlay(c) ? '<span class="muted small">✓ In your parlay</span>' : `<button class="link" data-pbadd="${i}">+ Add to parlay</button>`} · <a class="small" href="#/game/${c.g.game_id}/${c.stat === 'anytime_td' ? 'td' : 'props'}">Game page</a></div>
    </article>`;
  app.innerHTML = `<section class="pad">
    <h1>Parlay Builder</h1>
    <p class="small muted">Every player prop this week with a ${pct(MIN_PARLAY)} or better chance to hit, best side of each line. Tap the teams and prop types you want, then tap + Add.</p>
    ${L.length ? `<p class="small"><a href="#" id="tolegs">Your parlay: ${L.length} leg${L.length === 1 ? '' : 's'}, ${pct(r.adj, 1)} chance ↓</a></p>` : ''}
  </section>
  <div class="filters pbteams"><span class="flabel">Teams</span><button data-pbt="all" class="${myTeams.length ? '' : 'on'}">All teams</button>
    ${full.filter(Boolean).map(g => `<span class="pbgame">${[g.away, g.home].map(t => `<button data-pbt="${t}" class="${myTeams.includes(t) ? 'on' : ''}">${t}</button>`).join('<i>@</i>')}</span>`).join('')}
  </div>
  <div class="filters"><span class="flabel">Props</span><button data-pb="all" class="${allOn ? 'on' : ''}">All props</button>${PB_PROPS.map(([k, l]) => `<button data-pb="${k}" class="${!allOn && picked.includes(k) ? 'on' : ''}">${l}</button>`).join('')}</div>
  <div class="list1">
    <p class="small muted">${shown.length} prop${shown.length === 1 ? '' : 's'} at ${pct(MIN_PARLAY)}+${notIn.length > 1 ? ` · <button class="link" id="addall">+ Add all ${notIn.length}</button>` : ''}</p>
    ${shown.map(card).join('') || `<p class="muted">Nothing at ${pct(MIN_PARLAY)} or better for these teams and prop types.</p>`}
    ${near.length ? `<h3>Closest picks under ${pct(MIN_PARLAY)}</h3><p class="small muted">No ${[...new Set(near.map(c => c.stat))].map(k => PB_PROPS.find(x => x[0] === k)[1]).join(' or ')} prop reaches ${pct(MIN_PARLAY)} for this filter, so here are the nearest ones.</p>${near.map((c, i) => card(c, shown.length + i)).join('')}` : ''}
  </div>
  <section class="pad">
    <h2 id="legs">Your parlay${L.length ? ` <span class="muted small">${L.length} leg${L.length === 1 ? '' : 's'}</span>` : ''}</h2>
    <p class="small muted">Legs multiply as independent; known pairs (both lead backs, both WR1s in one game) get the measured adjustment.</p>
    <div class="list">${L.map((l, i) => `<div class="leg"><div><b>${esc(l.label)}</b><div class="muted small">${esc(l.game)}</div></div>
      <label>Chance <input type="number" step="0.1" data-i="${i}" value="${(l.p * 100).toFixed(1)}">%</label><button class="link" data-del="${i}">Remove</button></div>`).join('') || '<p class="muted">No legs yet. Tap + Add on a prop above.</p>'}</div>
    ${r ? `<div class="nums wide">
      <div><small>Independent</small><b>${pct(r.indep, 1)}</b></div>
      <div><small>Adjusted</small><b>${pct(r.adj, 1)}</b></div>
      <div><small>Fair odds</small><b>${fmtOdds(fair(r.adj))}</b></div>
      <div><small>Book odds</small><input id="podds" type="number" value="${odds}" placeholder="+250"></div>
      <div><small>Edge</small><b class="${imp !== null && r.adj - imp >= 0 ? 'pos' : 'neg'}">${imp !== null ? sgn((r.adj - imp) * 100, 1) + '%' : ''}</b></div></div>
      ${r.notes.length ? `<ul class="small">${[...new Set(r.notes)].map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      <button id="clear" class="link">Clear all legs</button>` : ''}
  </section>`;
  const redraw = () => { const y = window.scrollY; parlayPage().then(() => window.scrollTo(0, y)); };
  $('#tolegs')?.addEventListener('click', e => { e.preventDefault(); $('#legs').scrollIntoView({ behavior: 'smooth' }); });
  app.querySelectorAll('[data-pbt]').forEach(b => b.addEventListener('click', () => {
    const t = b.dataset.pbt;
    store.set('pbTeams', t === 'all' ? [] : myTeams.includes(t) ? myTeams.filter(x => x !== t) : [...myTeams, t]); redraw();
  }));
  app.querySelectorAll('[data-pb]').forEach(b => b.addEventListener('click', () => {
    const k = b.dataset.pb;
    // "All props" turns every type on; with all on, tapping one type shows just that type; otherwise each tap toggles.
    let next = k === 'all' ? allProps : allOn ? [k] : picked.includes(k) ? picked.filter(x => x !== k) : [...picked, k];
    if (!next.length) next = allProps;
    store.set('pbProps', next); redraw();
  }));
  // Tap a prop to open its week-by-week results and projections; it stays open while you change filters or add legs.
  app.querySelectorAll('[data-pbid]').forEach(row => row.addEventListener('click', e => {
    if (e.target.closest('a, button, input, select, .details')) return;
    const id = row.dataset.pbid;
    pbOpen.has(id) ? pbOpen.delete(id) : pbOpen.add(id);
    row.classList.toggle('open');
  }));
  app.querySelectorAll('[data-pbadd]').forEach(b => b.addEventListener('click', () => { addLeg(listed[+b.dataset.pbadd].leg); redraw(); }));
  $('#addall')?.addEventListener('click', () => { notIn.forEach(c => addLeg(c.leg)); redraw(); });
  app.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', () => { const x = legs(); x.splice(+b.dataset.del, 1); setLegs(x); redraw(); }));
  app.querySelectorAll('[data-i]').forEach(b => b.addEventListener('change', () => { const x = legs(); x[+b.dataset.i].p = Math.max(0.01, Math.min(0.99, b.value / 100)); setLegs(x); redraw(); }));
  $('#podds')?.addEventListener('change', e => { store.set('parlay_odds', e.target.value); redraw(); });
  $('#clear')?.addEventListener('click', () => { setLegs([]); redraw(); });
}

function helpPage() {
  app.innerHTML = `<section class="pad prose">
    <h1>How it works</h1>
    <p><b>Final</b> = Model Score + matchup + weather + your adjustment. Model Score = 0.35 Dashboard model + 0.25 SOS model + 0.20 season hit rate + 0.20 last-10 hit rate.</p>
    <p><b>Matchup</b>: depth-role rank of the defense (1 = toughest): ranks 1-5 / 28-32 move the Over by ∓/±0.03, ranks 6-10 / 23-27 by ∓/±0.015. A likely backup QB takes 0.03 off receiving Overs.</p>
    <p><b>Tier</b>: High = 70%+ chance, Medium = 60-69%, Low = under 60%. When a FanDuel price is loaded (or you type one), the row also shows the edge: the model's chance minus the chance the price implies.</p>
    <p><b>Guardrails</b>: no Unders when a player's role just grew (usage jump or a teammate at his position is out). A Role Estimate that flips against both models is flagged.</p>
    <p><b>Lines</b>: real FanDuel lines, checked every 3 hours from 4 days before kickoff, so they appear within a few hours of FanDuel posting them. They are refreshed about once a day while free credits allow, and once more in the last few hours before kickoff. Until FanDuel posts a player's line, the app shows an estimate from the player's last-10 median, marked "estimated line". Type the real line and price in any card; it's saved on this device only.</p>
    <p><b>Look-back</b>: every finished game is replayed with only the games before its week, and is added the morning after it's played (once nflverse posts the box scores); and the app's picks are checked against what happened, with the likely reason each one hit or missed. A small learned correction (at most 6 points) is added to Final only while it proves more accurate than the plain model on weeks it had not seen.</p>
    <p><b>Data</b>: nflverse stats, snaps, play-by-play and injury reports, refreshed automatically several times a day.</p>
    <p><b>Add to your phone</b>: in Safari tap Share → Add to Home Screen; in Chrome tap ⋮ → Add to Home screen.</p>
  </section>`;
}

// ---------- look-back: how past picks did, why, and what the app learned ----------
const LB_TABS = [['summary', 'How it did'], ['weeks', 'Week by week'], ['learned', 'What it learned'], ['cards', 'Your game cards']];
const REASON_SHORT = { dnp: 'Did not play', snaps: 'Limited snaps', near: 'Close call', volume: 'Usage changed', efficiency: 'Efficiency changed', script: 'Blowout', variance: 'Normal swing' };
const rateCell = r => r && r.n ? `<b>${pct(r.rate)}</b> <span class="muted small">${r.hits} of ${r.n}</span>` : '<span class="muted">-</span>';
const saidCell = r => r && r.n && r.exp != null ? pct(r.exp) : '';
const diffCell = r => r && r.n && r.exp != null ? `<span class="${r.rate >= r.exp ? 'pos' : 'neg'}">${sgn((r.rate - r.exp) * 100, 1)}</span>` : '';
// Bar of the actual hit rate with a tick where the app's promised chance sits (values are also written out).
const meter = (rate, exp) => `<span class="meter" title="hit ${pct(rate)}${exp != null ? `, app said ${pct(exp)}` : ''}"><span style="width:${(100 * rate).toFixed(1)}%"></span>${exp != null ? `<i style="left:${(100 * exp).toFixed(1)}%"></i>` : ''}</span>`;
function weekLabel(meta, w) {
  const ds = Object.values((meta.dates || {})[meta.season] || {}).map(t => t[w]?.[0]).filter(Boolean).sort();
  return ds.length ? `${shortDate(ds[0])}${ds.at(-1) !== ds[0] ? ` - ${shortDate(ds.at(-1))}` : ''}` : `Week ${w}`;
}

// "1 of 16 games so far" while a week is still being played (games are graded the morning after they finish)
function soFar(S, w) {
  const g = (S.week_games || {})[w];
  return g && g[0] < g[1] ? `${g[0]} of ${g[1]} games so far` : '';
}

async function lookbackPage(tab = 'summary', week) {
  const [S, meta] = await Promise.all([get('lookback/summary.json'), get('meta.json')]);
  DATES = (meta.dates || {})[meta.season] || {};
  const R = S.replay;
  const first = S.weeks[0], last = S.weeks.at(-1);
  app.innerHTML = `
    <section class="pad">
      <h1>Look-back</h1>
      <p class="muted small">Every finished game (added the morning after it's played) from ${weekLabel(meta, first).split(' - ')[0]} to ${weekLabel(meta, last).split(' - ').at(-1)} was replayed with only the games before it, so the app never saw the result. Its picks were then checked against the box score. Lines for those games are the app's own estimates (the player's recent median), because real FanDuel lines are only saved from ${S.saved_weeks.length ? weekLabel(meta, S.saved_weeks[0]) : 'this week'} on. Updated ${ago(S.generated)}.</p>
    </section>
    <nav class="tabs">${LB_TABS.map(([k, l]) => `<a href="#/lookback/${k}" class="${k === tab ? 'on' : ''}">${l}</a>`).join('')}</nav>
    <section id="tab" class="pad"></section>`;
  const el = $('#tab');
  if (tab === 'weeks') return lbWeeks(el, S, meta, Number(week) || last);
  if (tab === 'learned') return lbLearned(el, S);
  if (tab === 'cards') return lbCards(el, S, meta);
  lbSummary(el, S, meta);
}

function lbSummary(el, S, meta) {
  const R = S.replay;
  const tile = (label, r, sub) => `<div><small>${label}</small><b>${r && r.n ? pct(r.rate) : '-'}</b><small>${r && r.n ? `${r.hits} of ${r.n}${r.exp != null ? ` · app said ${pct(r.exp)}` : ''}` : ''}${sub ? ` · ${sub}` : ''}</small></div>`;
  const statRows = Object.entries(R.by_stat).map(([k, v]) => `<tr><td>${STAT[k]}</td><td>${rateCell(v.top)}</td><td>${rateCell(v.Over)} <span class="muted small">said ${saidCell(v.Over)}</span></td><td>${rateCell(v.Under)} <span class="muted small">said ${saidCell(v.Under)}</span></td></tr>`).join('');
  const calRow = c => `<tr><td>${pct(c.lo)}-${pct(c.hi)}</td><td>${c.n}</td><td>${pct(c.exp)}</td><td><b>${pct(c.rate)}</b></td><td class="wbar">${meter(c.rate, c.exp)}</td></tr>`;
  const why = list => list.map(x => `<tr><td>${esc(x.label)}</td><td>${x.n}</td><td><b>${pct(x.share)}</b></td><td class="wbar">${meter(x.share)}</td></tr>`).join('');
  const T = S.td, ST = S.streaks;
  const lw = S.learning;
  el.innerHTML = `
    ${S.saved ? `<h3>Saved picks with real FanDuel lines</h3><div class="nums wide lbt">${tile('Top 20 picks', S.saved.top)}${tile('All picks', S.saved.all)}</div>` : ''}
    <h3>Replayed picks (Top 20 tab of each game)</h3>
    <div class="nums wide lbt">
      ${tile('Top 20 picks', R.top)}
      ${tile('Best 5 per team', R.top5)}
      ${tile('High tier (70%+)', R.by_tier_top.High)}
      ${tile('Medium tier (60-69%)', R.by_tier_top.Medium)}
      ${tile('Every prop, best side', R.all)}
      ${tile('Anytime TD, top 3 per game', T.top3)}
    </div>
    <p class="small muted">Break-even at the usual -110 price is 52.4%. Picks where the player did not play are left out (books void them): ${R.top.void} of the Top 20 picks.</p>

    <h3>Did the chances hold up?</h3>
    <p class="small muted">Each band groups picks by the chance the app gave them. The bar is how often they actually hit; the white tick is what the app said. Bar short of the tick = the app was too confident there.</p>
    <div class="scroll"><table class="grid lb"><thead><tr><th>App's chance</th><th>Picks</th><th>App said</th><th>Hit</th><th></th></tr></thead><tbody>${R.calib.map(calRow).join('')}</tbody></table></div>

    <h3>By prop type</h3>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Prop</th><th>Top 20 picks</th><th>Overs (all)</th><th>Unders (all)</th></tr></thead><tbody>${statRows}</tbody></table></div>

    <h3>Week by week (Top 20 picks)</h3>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Games</th><th>Top 20 picks</th><th>App said</th><th>High tier</th><th>Every prop</th></tr></thead><tbody>
      ${R.by_week.map(w => `<tr><td><a href="#/lookback/weeks/${w.w}">${weekLabel(meta, w.w)}</a>${soFar(S, w.w) ? `<br><span class="muted small">${soFar(S, w.w)}</span>` : ''}</td><td>${rateCell(w.top)}</td><td>${saidCell(w.top)}</td><td>${rateCell(w.high)}</td><td>${rateCell(w.all)}</td></tr>`).join('')}</tbody></table></div>

    <h3>Why picks missed</h3>
    <p class="small muted">The main reason for each miss, from the box score compared with the player's usual game. "Usage changed" = fewer targets, carries or attempts than normal (or more, on an Under).</p>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Reason</th><th>Misses</th><th>Share</th><th></th></tr></thead><tbody>${why(R.reasons.miss)}</tbody></table></div>
    <h3>Why picks hit</h3>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Reason</th><th>Hits</th><th>Share</th><th></th></tr></thead><tbody>${why(R.reasons.hit)}</tbody></table></div>

    <h3>Anytime TD: chance vs reality</h3>
    <div class="scroll"><table class="grid lb"><thead><tr><th>App's chance</th><th>Players</th><th>App said</th><th>Scored</th><th></th></tr></thead><tbody>${T.calib.map(calRow).join('')}</tbody></table></div>

    <h3>Streaks: did they keep going?</h3>
    <p class="small muted">How often a 3+ game streak cleared its alt line (the streak's lowest game) again the next week.</p>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Streak</th><th>Next game hit</th><th>App said</th></tr></thead><tbody>
      ${[...ST.by_len, ...ST.by_grade].map(x => `<tr><td>${x.label}</td><td>${rateCell(x)}</td><td>${saidCell(x)}</td></tr>`).join('')}</tbody></table></div>
    <p class="small"><a href="#/lookback/learned">What the app learned from this ›</a> ${lw.active ? '<span class="muted">(learning is on)</span>' : ''}</p>`;
}

async function lbWeeks(el, S, meta, w) {
  const W = await get(`lookback/week_${w}.json`);
  const f = store.get('lbFilter', { set: 'top', stat: 'all', res: 'all' });
  const sel = (id, opts, cur) => `<select data-lb="${id}">${opts.map(([v, l]) => `<option value="${v}" ${String(v) === String(cur) ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  let rows = (W.saved && W.saved.length && f.set !== 'all' ? W.saved : W.props);
  const savedMode = rows === W.saved;
  if (f.set === 'top') rows = rows.filter(x => x.top);
  if (f.stat !== 'all') rows = rows.filter(x => x.stat === f.stat);
  if (f.res !== 'all') rows = rows.filter(x => x.res === f.res);
  const games = [...new Set(rows.map(x => x.gid))];
  const graded = rows.filter(x => x.res === 'hit' || x.res === 'miss');
  const hits = graded.filter(x => x.res === 'hit').length;
  const resBadge = x => x.res === 'hit' ? '<span class="badge res-hit">HIT</span>' : x.res === 'miss' ? '<span class="badge res-miss">MISS</span>' : x.res === 'push' ? '<span class="badge">PUSH</span>' : '<span class="badge">DNP</span>';
  el.innerHTML = `
    <div class="filters tvf">
      <label>Games ${sel('w', S.week_files.map(x => [x, weekLabel(meta, x) + (soFar(S, x) ? ` (${soFar(S, x)})` : '')]), w)}</label>
      <label>Picks ${sel('set', [['top', 'Top 20 per game'], ['all', 'Every prop']], f.set)}</label>
      <label>Prop ${sel('stat', [['all', 'All'], ...Object.entries(STAT)], f.stat)}</label>
      <label>Result ${sel('res', [['all', 'All'], ['hit', 'Hits'], ['miss', 'Misses'], ['void', 'Did not play']], f.res)}</label>
    </div>
    ${soFar(S, w) ? `<p class="small muted">${soFar(S, w)}: each game is added the morning after it's played, once the box scores are out.</p>` : ''}
    <p class="small"><b>${graded.length ? pct(hits / graded.length) : '-'}</b> hit (${hits} of ${graded.length})${savedMode ? ' · <span class="fd">saved before kickoff with FanDuel lines</span>' : ' · lines are the app\'s estimates'}</p>
    ${games.map(gid => {
      const g = rows.filter(x => x.gid === gid).sort((a, b) => b.p - a.p);
      const [, , a, h] = gid.split('_');
      return `<h3>${a} @ ${h}</h3><div class="lbrows">${g.map(x => `
        <div class="lbrow ${x.res}">
          <div class="r1"><div class="who"><b>${esc(x.player)}</b> <span class="muted small">${x.team} ${x.role || x.pos}</span></div>${resBadge(x)}</div>
          <div class="small">${STAT[x.stat]} <b>${x.side} ${x.line}</b> · app ${pct(x.p)} ${tier(x.p)} · actual <b>${x.actual ?? '-'}</b></div>
          ${(x.notes || []).length ? `<div class="small muted">${x.notes.map(esc).join(' · ')}</div>` : ''}
        </div>`).join('')}</div>`;
    }).join('') || '<p class="muted">Nothing for this filter.</p>'}`;
  el.querySelectorAll('[data-lb]').forEach(s => s.addEventListener('change', () => {
    if (s.dataset.lb === 'w') { location.hash = `#/lookback/weeks/${s.value}`; return; }
    store.set('lbFilter', { ...f, [s.dataset.lb]: s.value });
    setTimeout(() => lbWeeks(el, S, meta, w));
  }));
}

function lbLearned(el, S) {
  const L = S.learning;
  const on = store.get('useLearn', true);
  const shrink = Math.round(-L.slope * 100);
  const eff = L.effects.filter(e => Math.abs(e.over_pts) >= 0.01).sort((a, b) => Math.abs(b.over_pts) - Math.abs(a.over_pts));
  el.innerHTML = `
    <h3>Learning is ${L.active ? (on ? '<span class="pos">on</span>' : 'available but switched off on this device') : '<span class="neg">not used yet</span>'}</h3>
    <p class="small">${L.active
      ? `It was tested the fair way: for each week from ${L.weeks_tested[0]} on, it learned only from the weeks before and then predicted that week. With the correction the chances were more accurate (accuracy score ${L.brier_learned} vs ${L.brier_raw}, lower is better) and the side it favoured hit ${pct(L.pick_learned, 1)} of the time vs ${pct(L.pick_raw, 1)} without it.`
      : `In the week-by-week test the correction did not beat the plain model${L.brier_raw ? ` (accuracy score ${L.brier_learned} vs ${L.brier_raw}, lower is better)` : ''}, so game pages use the plain model. It re-checks after every week.`}
      Each prop's correction is capped at ${Math.round(L.cap * 100)} points and shows as "Look-back learning" in the prop's details.</p>
    ${L.active ? `<label class="small"><input type="checkbox" id="useLearn" ${on ? 'checked' : ''}> Use look-back learning on game pages (this device)</label>` : ''}

    <h3>What it changed</h3>
    <ul class="small">
      ${shrink > 0 ? `<li><b>The app was a little too sure of itself.</b> Its chances now get pulled about ${shrink}% of the way back toward 50/50 before the corrections below.</li>` : shrink < 0 ? `<li><b>The app was too cautious.</b> Its chances now get pushed about ${-shrink}% further from 50/50.</li>` : ''}
      ${eff.map(e => `<li>${esc(e.label)}: <b>${e.over_pts > 0 ? 'Overs' : 'Unders'} +${(Math.abs(e.over_pts) * 100).toFixed(1)} pts</b>, ${e.over_pts > 0 ? 'Unders' : 'Overs'} -${(Math.abs(e.over_pts) * 100).toFixed(1)} pts</li>`).join('')}
    </ul>
    <p class="small muted">Learned from ${L.n_train} graded props. Small effects (under 1 point) are left out of this list.</p>

    <h3>Lessons from the results</h3>
    ${S.lessons.length ? `<ul class="small">${S.lessons.map(l => `<li class="${l.diff > 0 ? 'pos' : 'neg'}"><span style="color:var(--text)">${esc(l.text)}</span></li>`).join('')}</ul>` : '<p class="small muted">No situation stands out clearly from the normal ups and downs yet.</p>'}
    <p class="small muted">Only situations with 40+ picks and a gap too big to be luck (about 2 standard errors) are listed.</p>

    <h3>Every situation</h3>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Situation</th><th>Picks</th><th>App said</th><th>Hit</th><th>Gap (pts)</th></tr></thead><tbody>
      ${S.segments.map(t => `<tr><td>${esc(t.name)}</td><td>${t.n}</td><td>${pct(t.exp)}</td><td><b>${pct(t.rate)}</b></td><td>${diffCell(t)}</td></tr>`).join('')}</tbody></table></div>`;
  $('#useLearn', el)?.addEventListener('change', e => store.set('useLearn', e.target.checked));
}

async function lbCards(el, S, meta) {
  if (!S.cards) { el.innerHTML = '<p class="muted">No game cards loaded yet.</p>'; return; }
  const C = S.cards;
  const weeks = [...new Set(S.week_files)];
  const all = (await Promise.all(weeks.map(w => get(`lookback/week_${w}.json`)))).flatMap(W => W.cards || []);
  const bySrc = {};
  all.forEach(x => (bySrc[x.source] ||= []).push(x));
  el.innerHTML = `
    <p class="small">Your hand-built game cards, graded against the box score: <b>${pct(C.all.rate)}</b> hit (${C.all.hits} of ${C.all.n})${C.all.exp != null ? `, the cards said ${pct(C.all.exp)} on average` : ''}.</p>
    <div class="scroll"><table class="grid lb"><thead><tr><th>Prop</th><th>Hit</th><th>Card said</th></tr></thead><tbody>
      ${Object.entries(C.by_stat).filter(([, v]) => v.n).map(([k, v]) => `<tr><td>${STAT[k]}</td><td>${rateCell(v)}</td><td>${saidCell(v)}</td></tr>`).join('')}</tbody></table></div>
    ${Object.entries(bySrc).map(([src, rs]) => {
      const h = rs.filter(x => x.res === 'hit').length, n = rs.filter(x => x.res === 'hit' || x.res === 'miss').length;
      return `<h3>${esc(src.replaceAll('_', ' '))} <span class="muted small">${h} of ${n}</span></h3><div class="lbrows">${rs.map(x => `
        <div class="lbrow ${x.res}"><div class="r1"><div class="who"><b>${esc(x.player)}</b> <span class="muted small">${x.team}</span></div><span class="badge res-${x.res}">${x.res.toUpperCase()}</span></div>
        <div class="small">${STAT[x.stat]} <b>${x.side} ${x.line}</b>${x.p != null ? ` · card ${pct(x.p)}` : ''}${x.odds ? ` · ${fmtOdds(x.odds)}` : ''} · actual <b>${x.actual ?? '-'}</b></div>
        ${(x.notes || []).length ? `<div class="small muted">${x.notes.map(esc).join(' · ')}</div>` : ''}</div>`).join('')}</div>`;
    }).join('')}`;
}

updateParlayCount();
route();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
