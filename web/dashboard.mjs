import { selectMatches, summarize, appearances, hostComparisons, linearTrend, csv } from './model.mjs';

const $ = id => document.getElementById(id);
const escape = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const number = value => value.toLocaleString('en-US');
const BLUE = '#2456a6', TEAL = '#087f8c', GOLD = '#bc7b12', MUTED = '#52647b';
const views = {
  scoring: ['Scoring trends', 'How have average goals per match changed over time?'],
  home: ['Home advantage', 'Do hosts have better match outcomes than non-hosts?'],
  balance: ['Competitive balance', 'How has average absolute goal difference changed over time?'],
};
let data, selected = [], busy = false, pending = false;

function layout(title, height = 340) {
  return { height, margin: { l: 48, r: 24, t: 28, b: 48 }, autosize: true,
    font: { family: 'Trebuchet MS, Segoe UI, sans-serif', size: 13, color: MUTED },
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    hoverlabel: { bgcolor: '#172b46', font: { color: 'white', size: 13 } },
    legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 12 } }, dragmode: false,
    xaxis: { showgrid: false, zeroline: false, automargin: true },
    yaxis: { gridcolor: '#e9eef5', zeroline: false, automargin: true, title: { text: title } } };
}

function ticks(years) {
  return { tickmode: 'array', tickvals: years.length > 10 ? [...new Set([...years.filter((_, i) => i % 3 === 0), years.at(-1)])] : years, tickangle: -45 };
}

function trendFigure(matches, metric, color) {
  const summary = summarize(matches), years = summary.map(y => y.world_cup_year);
  const label = metric === 'average_goals' ? 'Goals per match' : 'Absolute goal difference';
  const traces = [], trend = linearTrend(summary, metric);
  if (trend) traces.push({ x: years, y: trend, type: 'scatter', mode: 'lines', name: 'Linear trend in selection',
    line: { color: MUTED, width: 1.5, dash: 'dot' }, hoverinfo: 'skip' });
  traces.push({ x: years, y: summary.map(y => y[metric]), type: 'scatter', mode: 'lines+markers', name: label,
    line: { color, width: 2.5 }, marker: { color: 'white', line: { color, width: 2.5 }, size: 8 },
    customdata: summary.map(y => [y.matches, y.total_goals]),
    hovertemplate: `<b>%{x} World Cup</b><br>${label}: %{y:.2f}<br>%{customdata[0]} matches<extra></extra>` });
  const settings = layout(label);
  Object.assign(settings.xaxis, ticks(years));
  settings.yaxis.rangemode = 'tozero';
  return [traces, settings];
}

function distribution(matches) {
  const counts = new Map();
  for (const m of matches) counts.set(m.total_goals, (counts.get(m.total_goals) || 0) + 1);
  const goals = [...counts.keys()].sort((a, b) => a - b), settings = layout('Matches', 280);
  Object.assign(settings.xaxis, { title: { text: 'Goals in a match' }, dtick: 1 });
  return [[{ type: 'bar', x: goals, y: goals.map(g => counts.get(g)), marker: { color: BLUE, cornerradius: 3 },
    hovertemplate: '%{x} goals<br>%{y} matches<extra></extra>' }], settings];
}

function hostOutcomes(matches) {
  const people = appearances(matches), groups = [false, true], sizes = groups.map(h => people.filter(p => p.is_host === h).length);
  const traces = [['Win', TEAL], ['Draw', '#a8b8cb'], ['Loss', '#d69c51']].map(([outcome, color]) => {
    const counts = groups.map(h => people.filter(p => p.is_host === h && p.result === outcome).length);
    const values = counts.map((c, i) => sizes[i] ? c / sizes[i] * 100 : null);
    return { type: 'bar', orientation: 'h', y: ['Non-host teams', 'Host teams'], x: values, name: outcome,
      marker: { color }, customdata: counts, text: values.map(v => v !== null && v >= 7 ? `${v.toFixed(1)}%` : ''),
      textposition: 'inside', insidetextfont: { color: outcome === 'Win' ? 'white' : '#172b46', size: 14 },
      hovertemplate: `${outcome}: %{x:.1f}%<br>%{customdata} team appearances<extra></extra>` };
  });
  const settings = layout(undefined, 300);
  Object.assign(settings, { barmode: 'stack', bargap: 0.48, margin: { l: 110, r: 24, t: 40, b: 50 } });
  Object.assign(settings.xaxis, { range: [0, 100], ticksuffix: '%', title: { text: 'Share of team appearances' }, showgrid: true, gridcolor: '#e9eef5' });
  settings.yaxis.showgrid = false;
  return [traces, settings];
}

function hostYears(matches) {
  const comparison = hostComparisons(matches), years = comparison.map(y => y.world_cup_year);
  const traces = [['non_host', 'Non-host teams', '#8498b3'], ['host', 'Host teams', TEAL]].map(([key, name, color]) => ({
    type: 'scatter', x: years, y: comparison.map(y => y[key] === null ? null : y[key] * 100),
    mode: 'lines+markers', name, connectgaps: false, line: { color, width: 2 }, marker: { size: 7 },
    hovertemplate: `%{x}<br>Outcome score: %{y:.1f}%<extra>${name}</extra>`,
  }));
  const settings = layout('Outcome score (%)', 320);
  settings.yaxis.range = [0, 105]; Object.assign(settings.xaxis, ticks(years));
  return [traces, settings];
}

function margins(matches) {
  const summary = summarize(matches), years = summary.map(y => y.world_cup_year);
  const traces = [['Draw', '#a8b8cb'], ['One-goal margin', GOLD], ['Two or more goals', '#e5d5b6']].map(([name, color], band) => ({
    type: 'bar', x: years, name, marker: { color },
    y: summary.map(y => matches.filter(m => m.world_cup_year === y.world_cup_year
      && (band === 2 ? m.absolute_goal_difference >= 2 : m.absolute_goal_difference === band)).length / y.matches * 100),
    hovertemplate: `%{x}<br>${name}: %{y:.1f}%<extra></extra>`,
  }));
  const settings = layout('Share of matches (%)', 300);
  Object.assign(settings, { barmode: 'stack', bargap: 0.25 });
  settings.yaxis.range = [0, 100]; Object.assign(settings.xaxis, ticks(years), { type: 'category' });
  return [traces, settings];
}

function chart(title, subtitle, id) {
  return `<section class="chart-panel"><div class="chart-heading"><h2>${escape(title)}</h2><p>${escape(subtitle)}</p></div><div class="plot" id="${id}" role="img" aria-label="${escape(title)}"></div></section>`;
}

function tablePreview(matches) {
  return `<details class="match-preview"><summary>Selected matches</summary><p>Showing ${Math.min(10, matches.length)} of ${number(matches.length)}. Download CSV for all matches.</p>
    <div class="data-table" role="region" aria-label="Selected matches table" tabindex="0"><table><thead><tr>${['Year', 'Team', 'Score', 'Opponent', 'Stage'].map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${matches.slice(0, 10).map(m => `<tr>${[m.world_cup_year, m.team1, `${m.goals_team1} – ${m.goals_team2}`, m.team2, m.stage].map(v => `<td>${escape(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
}

function purgePlots() {
  document.querySelectorAll('.plot').forEach(plot => Plotly.purge(plot));
}

async function draw() {
  const section = document.querySelector('#section input:checked').value;
  $('filters-panel').hidden = section === 'methods';
  purgePlots();
  if (section === 'methods') {
    $('study-panel').innerHTML = data.methods;
    $('charts-panel').replaceChildren();
    document.querySelectorAll('.data-table').forEach(t => { t.tabIndex = 0; t.setAttribute('role', 'region'); t.setAttribute('aria-label', 'Definitions'); });
    return;
  }
  const [title, prompt] = views[section];
  $('study-panel').innerHTML = `<div class="page-intro"><div><h1>${title}</h1><p class="research-question">${prompt}</p></div></div>`;
  selected = selectMatches(data.matches, [data.years[+$('year-min').value], data.years[+$('year-max').value]], $('team-filter').value, $('stage-filter').value);
  const summary = summarize(selected), count = summary.length;
  $('scope-label').textContent = `${number(selected.length)} ${selected.length === 1 ? 'match' : 'matches'} across ${count} ${count === 1 ? 'tournament' : 'tournaments'}`;
  $('download-button').disabled = !selected.length;
  if (!selected.length) {
    $('charts-panel').innerHTML = '<div class="empty-state" role="status"><div class="empty-title">No matches found</div><p>Change filters or select Reset filters.</p></div>';
    return;
  }
  let markup, main, secondary;
  if (section === 'scoring') {
    const high = summary.reduce((a, b) => b.average_goals > a.average_goals ? b : a);
    const low = summary.reduce((a, b) => b.average_goals < a.average_goals ? b : a);
    const average = selected.reduce((a, m) => a + m.total_goals, 0) / selected.length;
    markup = chart('Goals per match', 'Tournament averages.', 'main-chart') + '<div class="chart-split">'
      + chart('Goal distribution', 'Matches by total goals.', 'secondary-chart')
      + `<section class="selection-notes"><h2>Selection summary</h2><div class="metric"><div class="metric-value">${average.toFixed(2)}</div><div class="metric-label">Average goals per match</div></div><div class="selection-extremes">`
      + [[high, 'Highest average'], [low, 'Lowest average']].map(([y, label]) => `<div><span>${label}</span><strong>${y.world_cup_year}</strong><p>${y.average_goals.toFixed(2)} goals per match (${y.matches} matches)</p></div>`).join('') + '</div></section></div>';
    main = trendFigure(selected, 'average_goals', BLUE); secondary = distribution(selected);
  } else if (section === 'home') {
    const people = appearances(selected), host = people.filter(p => p.is_host).length, other = people.length - host;
    markup = (!host || !other ? '<div class="selection-warning" role="status">Choose matches with host and non-host teams.</div>' : '')
      + chart('Host vs non-host outcomes', `${number(host)} host and ${number(other)} non-host team appearances.`, 'main-chart')
      + chart('Host outcomes by tournament', 'Outcome score: win = 1, draw = ½, loss = 0. Shootouts count as draws.', 'secondary-chart')
      + '<p class="chart-note">Team filters keep both sides of each match.</p>';
    main = hostOutcomes(selected); secondary = hostYears(selected);
  } else {
    const close = selected.filter(m => m.absolute_goal_difference <= 1).length / selected.length * 100;
    markup = chart('Average absolute goal difference', 'Lower values mean closer scorelines.', 'main-chart')
      + chart('Match margins', `${close.toFixed(1)}% were draws or one-goal wins.`, 'secondary-chart')
      + '<p class="chart-note">Score margins do not measure overall team strength.</p>';
    main = trendFigure(selected, 'average_absolute_goal_difference', GOLD); secondary = margins(selected);
  }
  $('charts-panel').innerHTML = markup + tablePreview(selected);
  const config = { displayModeBar: false, responsive: true, scrollZoom: false };
  await Promise.all([['main-chart', main], ['secondary-chart', secondary]].map(([id, figure]) => {
    $(id).style.height = `${figure[1].height}px`;
    return Plotly.newPlot($(id), figure[0], figure[1], config);
  }));
}

async function render() {
  pending = true;
  if (busy) return;
  busy = true; $('charts-panel').setAttribute('aria-busy', 'true');
  try { while (pending) { pending = false; await draw(); } }
  catch (error) {
    console.error(error);
    $('charts-panel').textContent = 'Could not load the charts. Please reload the page.';
  } finally { busy = false; $('charts-panel').setAttribute('aria-busy', 'false'); }
}

function yearLabels() {
  const low = +$('year-min').value, high = +$('year-max').value;
  $('year-label').textContent = `${data.years[low]}–${data.years[high]}`;
  $('year-min').setAttribute('aria-valuetext', String(data.years[low]));
  $('year-max').setAttribute('aria-valuetext', String(data.years[high]));
}

document.querySelectorAll('#section input').forEach(input => { input.disabled = true; });
try {
  const response = await fetch('data.json');
  if (!response.ok) throw new Error(`Data request failed (${response.status})`);
  data = await response.json();
  for (const [id, values] of [['team-filter', ['All teams', ...data.teams]], ['stage-filter', ['All stages', ...data.stages]]]) {
    $(id).replaceChildren(...values.map(value => new Option(value, value)));
    $(id).addEventListener('change', render);
  }
  for (const id of ['year-min', 'year-max']) {
    $(id).max = String(data.years.length - 1);
    $(id).addEventListener('input', () => {
      if (+$('year-min').value > +$('year-max').value) $(id === 'year-min' ? 'year-max' : 'year-min').value = $(id).value;
      yearLabels(); render();
    });
  }
  $('year-max').value = String(data.years.length - 1);
  $('reset-filters').addEventListener('click', () => {
    $('year-min').value = '0'; $('year-max').value = String(data.years.length - 1);
    $('team-filter').value = 'All teams'; $('stage-filter').value = 'All stages'; yearLabels(); render();
  });
  $('download-button').addEventListener('click', () => {
    if (!selected.length) return;
    const url = URL.createObjectURL(new Blob([csv(selected, data.columns)], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a'); a.href = url; a.download = 'world_cup_selected_matches.csv';
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  document.querySelectorAll('#section input').forEach(input => {
    input.disabled = false;
    input.addEventListener('change', () => { window.scrollTo(0, 0); render(); });
  });
  yearLabels(); await render();
} catch (error) {
  console.error(error);
  $('charts-panel').setAttribute('aria-busy', 'false');
  $('charts-panel').textContent = 'Could not load the data. Please reload the page.';
}
