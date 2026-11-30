// Shared, pure browser calculations. Scores already exclude shootout kicks.
export function selectMatches(matches, years, team, stage) {
  return matches.filter(m => m.world_cup_year >= years[0] && m.world_cup_year <= years[1]
    && (team === 'All teams' || m.team1 === team || m.team2 === team)
    && (stage === 'All stages' || m.stage === stage));
}

export function summarize(matches) {
  const years = new Map();
  for (const m of matches) {
    const year = years.get(m.world_cup_year) || { world_cup_year: m.world_cup_year, matches: 0, total_goals: 0, margin: 0 };
    year.matches++;
    year.total_goals += m.total_goals;
    year.margin += m.absolute_goal_difference;
    years.set(m.world_cup_year, year);
  }
  return [...years.values()].sort((a, b) => a.world_cup_year - b.world_cup_year).map(y => ({
    ...y, average_goals: y.total_goals / y.matches, average_absolute_goal_difference: y.margin / y.matches,
  }));
}

export function appearances(matches) {
  return matches.flatMap(m => [1, 2].map(side => {
    const difference = m[`goals_team${side}`] - m[`goals_team${3 - side}`];
    return { world_cup_year: m.world_cup_year, is_host: m[`host_is_team${side}`],
      result: difference > 0 ? 'Win' : difference < 0 ? 'Loss' : 'Draw',
      outcome_score: difference > 0 ? 1 : difference < 0 ? 0 : 0.5 };
  }));
}

export function hostComparisons(matches) {
  const groups = new Map(summarize(matches).map(y => [y.world_cup_year, { host: [], non_host: [] }]));
  for (const p of appearances(matches)) groups.get(p.world_cup_year)[p.is_host ? 'host' : 'non_host'].push(p.outcome_score);
  return [...groups].map(([world_cup_year, g]) => ({ world_cup_year,
    host: g.host.length ? g.host.reduce((a, b) => a + b, 0) / g.host.length : null,
    non_host: g.non_host.length ? g.non_host.reduce((a, b) => a + b, 0) / g.non_host.length : null,
  }));
}

export function linearTrend(summary, metric) {
  if (summary.length < 3) return null;
  const meanX = summary.reduce((a, y) => a + y.world_cup_year, 0) / summary.length;
  const meanY = summary.reduce((a, y) => a + y[metric], 0) / summary.length;
  const slope = summary.reduce((a, y) => a + (y.world_cup_year - meanX) * (y[metric] - meanY), 0)
    / summary.reduce((a, y) => a + (y.world_cup_year - meanX) ** 2, 0);
  return summary.map(y => meanY + slope * (y.world_cup_year - meanX));
}

export function csv(matches, columns) {
  const quote = value => {
    let s = typeof value === 'boolean' ? (value ? 'True' : 'False') : String(value);
    if (typeof value === 'string' && /^[=+@\-\t\r]/.test(s)) s = "'" + s;
    return /[",\n\r]/.test(s) ? '"' + s.replaceAll('"', '""') + '"' : s;
  };
  return [columns.join(','), ...matches.map(m => columns.map(c => quote(m[c])).join(','))].join('\n') + '\n';
}
