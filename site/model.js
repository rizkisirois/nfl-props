// Prop maths that runs in the browser, so lines and odds can be changed live.
// Mirrors pipeline/engine.py: Model Score = 0.35 Dashboard + 0.25 SOS + 0.20 season hit + 0.20 last-10 hit.

export const W = { dash: 0.35, sos: 0.25, season: 0.2, l10: 0.2 };
export const STAT = {
  passing_yards: 'Passing Yards', rushing_yards: 'Rushing Yards',
  receiving_yards: 'Receiving Yards', receptions: 'Receptions',
};
export const STAT_SHORT = { passing_yards: 'Pass Yds', rushing_yards: 'Rush Yds', receiving_yards: 'Rec Yds', receptions: 'Catches' };

function erf(x) {
  // Abramowitz-Stegun 7.1.26
  const s = Math.sign(x); x = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * x);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return s * y;
}
export const phi = (x, mu, sd) => 0.5 * (1 + erf((x - mu) / (sd * Math.SQRT2)));
const pOver = (p, line) => 1 - phi(line, p[0], p[1]);
const hits = (vals, line, side) => vals.filter(v => side === 'Over' ? v > line : v < line).length;

export function implied(odds) {
  if (odds === null || odds === undefined || odds === '' || isNaN(odds)) return null;
  odds = Number(odds);
  if (odds === 0) return null;
  return odds > 0 ? 100 / (odds + 100) : -odds / (-odds + 100);
}
export function fair(p) {
  if (!(p > 0 && p < 1)) return null;
  return p >= 0.5 ? -100 * p / (1 - p) : 100 * (1 - p) / p;
}
export const fmtOdds = o => (o === null || o === undefined || isNaN(o)) ? '' : (o > 0 ? '+' : '') + Math.round(o);
export const pct = (p, d = 0) => (p === null || p === undefined || isNaN(p)) ? '' : (100 * p).toFixed(d) + '%';
export const sgn = (x, d = 3) => (x > 0 ? '+' : '') + Number(x).toFixed(d);

// Weather conventions (brief section 3). Values are for the Over; the Under gets the opposite.
export const WEATHER = {
  clear: { label: 'Clear / normal', adj: {} },
  dome: { label: 'Dome / roof closed', adj: {} },
  rain: { label: 'Heavy rain', adj: { passing_yards: -0.03, receiving_yards: -0.03, receptions: -0.015, rushing_yards: 0.01 } },
  wind: { label: 'Strong wind', adj: { passing_yards: -0.02, receiving_yards: -0.015, receptions: -0.01 } },
  cold: { label: 'Very cold', adj: { passing_yards: -0.01, receiving_yards: -0.01 } },
};
export function weatherAdj(w, stat, side) {
  const a = (WEATHER[w] && WEATHER[w].adj[stat]) || 0;
  return side === 'Over' ? a : -a;
}

// Score one side of one prop. m = model row from the game JSON; ov = user overrides.
// Look-back learning (pipeline/learn.py): a small correction learned from how past picks actually did, capped at 6 points.
export const LEARN_CAP = 0.06;
export function learnAdj(learn, pOver) {
  if (!learn) return 0;
  const p = Math.min(0.98, Math.max(0.02, pOver));
  const q = 1 / (1 + Math.exp(-((1 + learn.b) * Math.log(p / (1 - p)) + learn.z)));
  return Math.max(-LEARN_CAP, Math.min(LEARN_CAP, q - p));
}

export function score(m, side, line, { weather = 'clear', ov = {}, learn = true } = {}) {
  const d = pOver(m.dash, line);
  const s = m.sos ? pOver(m.sos, line) : d;
  const dp = side === 'Over' ? d : 1 - d;
  const sp = side === 'Over' ? s : 1 - s;
  const h26 = hits(m.s26, line, side), hl = hits(m.l10, line, side);
  const model = W.dash * dp + W.sos * sp + W.season * h26 / m.s26.length + W.l10 * hl / m.l10.length;
  const auto = side === 'Over' ? m.adj : -m.adj;
  const wx = weatherAdj(weather, m.stat, side);
  const user = Number(ov.adj || 0) * (side === 'Over' ? 1 : -1);
  const pre = model + auto + wx + user;
  const la = learn && m.learn ? learnAdj(m.learn, side === 'Over' ? pre : 1 - pre) : 0;
  const lb = side === 'Over' ? la : -la;
  let final = pre + lb;
  let roleEst = null, flipWarn = false;
  if (ov.est !== undefined && ov.est !== null && ov.est !== '') {
    roleEst = Number(ov.est) / 100;
    if (side === 'Under') roleEst = 1 - roleEst;
    flipWarn = (roleEst - 0.5) * (dp - 0.5) < 0 && (roleEst - 0.5) * (sp - 0.5) < 0;
    final = roleEst;
  }
  const bookOdds = side === 'Over' ? (ov.over ?? m.over) : (ov.under ?? m.under);
  const imp = implied(bookOdds);
  const edge = final - (imp ?? implied(-110));
  const guard = side === 'Under' && (m.flags || []).some(f => f === 'role_grew' || f === 'teammate_out');
  return {
    side, line, dash: dp, sos: sp, h26, n26: m.s26.length, hl, nl: m.l10.length, model, auto, wx, user, lb,
    final, roleEst, flipWarn, bookOdds, imp, edge, assumed: imp === null, guard, verdict: verdict(final, edge, guard, flipWarn),
  };
}

export function verdict(final, edge, guard, flipWarn) {
  if (guard) return { v: 'PASS', why: 'Guardrail: role grew, no Unders' };
  if (flipWarn) return { v: 'PASS', why: 'Role Estimate flips against both models' };
  if (final < 0.5) return { v: 'PASS', why: 'Below 50%' };
  if (edge >= 0.05) return { v: 'BET', why: `Edge ${sgn(edge * 100, 1)}%` };
  if (edge >= 0.02) return { v: 'LEAN', why: `Edge ${sgn(edge * 100, 1)}%` };
  return { v: 'PASS', why: edge >= 0 ? 'Edge too thin' : 'Worse than fair odds' };
}

// Pick the better side for a prop (the one with the higher Final, guardrails respected).
export function best(m, opts = {}) {
  const ov = opts.ov || {};
  const line = ov.line !== undefined && ov.line !== '' ? Number(ov.line) : m.line;
  const o = score(m, 'Over', line, opts), u = score(m, 'Under', line, opts);
  if (ov.side === 'Over') return o;
  if (ov.side === 'Under') return u;
  if (u.guard) return o;
  return o.final >= u.final ? o : u;
}

// 1st quarter: base = 50/50 of shrunk season hit rate and last-10 hit rate; matchup from opponent Q1 allowed vs league.
export function scoreQ1(r, side, line, allowed, ov = {}) {
  const h26 = hits(r.s26, line, side), hl = hits(r.l10, line, side);
  const base = 0.5 * (h26 + 2) / (r.s26.length + 4) + 0.5 * (hl + 2) / (r.l10.length + 4);
  let mAdj = 0;
  if (allowed && allowed[0] && allowed[1]) mAdj = Math.max(-0.03, Math.min(0.03, (allowed[0] / allowed[1] - 1) * 0.1));
  if (side === 'Under') mAdj = -mAdj;
  const user = Number(ov.adj || 0) * (side === 'Over' ? 1 : -1);
  const final = base + mAdj + user;
  const bookOdds = side === 'Over' ? ov.over : ov.under;
  const imp = implied(bookOdds);
  const edge = final - (imp ?? implied(-110));
  return { side, line, h26, n26: r.s26.length, hl, nl: r.l10.length, base, mAdj, final, bookOdds, imp, edge, assumed: imp === null, verdict: verdict(final, edge, false, false) };
}

export function streakGrade(p) {
  if (p >= 0.8) return 'Strong';
  if (p >= 0.7) return 'Good';
  if (p >= 0.6) return 'Fair';
  return 'Fade risk';
}

// Parlay: legs multiplied as independent, then pair adjustments where the brief has measured ones.
export function parlay(legs) {
  let indep = legs.reduce((a, l) => a * l.p, 1);
  let adj = indep;
  const notes = [];
  for (let i = 0; i < legs.length; i++) for (let j = i + 1; j < legs.length; j++) {
    const a = legs[i], b = legs[j];
    if (a.pid && a.pid === b.pid) notes.push(`${a.player}: two legs on the same player move together.`);
    if (a.gid !== b.gid) continue;
    const sameTeam = a.team === b.team;
    const both = (s) => a.stat === s && b.stat === s && a.side === 'Over' && b.side === 'Over';
    if (!sameTeam && both('rushing_yards') && a.role === 'RB1' && b.role === 'RB1') {
      adj *= 0.55; notes.push(`Both lead backs Over: they hit together about 0.55x as often as independent (applied).`);
    } else if (!sameTeam && both('receiving_yards') && a.role === 'WR1' && b.role === 'WR1') {
      adj *= 1.5; notes.push(`Both WR1s Over: they hit together about 1.5x as often as independent (applied).`);
    } else if (sameTeam && a.side === b.side && [a.stat, b.stat].includes('passing_yards') && [a.stat, b.stat].some(s => s === 'receiving_yards' || s === 'receptions')) {
      notes.push(`${a.team} QB and receiver on the same side: positively correlated (not modelled).`);
    } else if (sameTeam && [a.stat, b.stat].includes('passing_yards') && [a.stat, b.stat].includes('rushing_yards') && a.side === b.side) {
      notes.push(`${a.team} passing and rushing on the same side: these usually pull against each other.`);
    }
  }
  return { indep, adj: Math.min(adj, Math.min(...legs.map(l => l.p), 1)), notes };
}
