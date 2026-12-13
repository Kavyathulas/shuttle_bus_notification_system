'use strict';
// All record text is added with textContent, never as HTML.

const $ = (id) => document.getElementById(id);
const state = { meta: null, size: null, login: null, stops: [], index: 4, comparing: false, request: 0 };

async function get(path, params, options) {
  const response = await fetch(path + '?' + new URLSearchParams(params), options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

function make(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// "08:52" -> "8:52 am"
function friendly(hhmm) {
  const [hour, minute] = hhmm.split(':').map(Number);
  return `${hour % 12 || 12}:${String(minute).padStart(2, '0')} ${hour < 12 ? 'am' : 'pm'}`;
}

// Chief's answer as a boarding ticket: status, one sentence, gate, route and departure. No record IDs.
function answerCard(card, changed) {
  const ticket = make('div', undefined, `ticket ${card.state}`);
  const mark = (key) => (changed.has(key) ? 'changed' : '');
  const main = make('div', undefined, 'ticket-main');
  main.append(make('span', 'Chief says', 'who'), make('div', card.headline, `status ${mark('headline')}`));
  ticket.append(main);
  if (card.state === 'nomatch') return ticket;
  main.append(make('p', card.reason, `reason ${mark('reason')}`));
  const stub = make('div', undefined, 'stub');
  const gate = make('div', undefined, `gate ${mark('headline')}`);
  gate.append(make('span', 'Gate'), make('b', card.gate ?? '?'));
  const trip = make('div', undefined, 'trip');
  for (const [key, label] of [['route', 'Route'], ['departure', 'Departs']]) {
    const box = make('div', undefined, mark(key));
    box.append(make('span', label), make('b', card[key] || '\u2013'));
    trip.append(box);
  }
  stub.append(gate, trip);
  ticket.append(stub);
  return ticket;
}

function showProof(stop) {
  const changed = new Set(stop.changed.keys);
  const news = $('news');
  news.hidden = !stop.changed.words.length;
  if (!news.hidden) {
    const list = make('ul');
    list.append(...stop.changed.words.map((words) => make('li', words)));
    news.replaceChildren(make('strong', 'Changed since the earlier stop'), list);
  }
  $('groups').replaceChildren(...stop.proof.map((group) => {
    const box = make('article', undefined, 'check-step');
    box.append(make('h3', group.group));
    for (const line of group.lines) {
      const row = make('div', undefined, changed.has(line.key) ? 'fact changed' : 'fact');
      row.append(make('div', line.text), ...line.ids.map((id) => make('code', id)));
      box.append(row);
    }
    return box;
  }));
  const items = stop.rejected.map((item) => {
    const entry = make('li');
    entry.append(make('span', item.what + ' '), make('code', item.id), make('span', item.why, 'why'));
    return entry;
  });
  $('rejected').replaceChildren(...(items.length ? items : [make('li', 'Nothing to reject at this time.')]));
}

function clearExtras() {
  $('replay-result').hidden = true;
  $('ai-note').hidden = true;
  $('ai-facts').hidden = true;
}

function show(index) {
  state.index = index;
  state.request += 1;
  $('time').value = index;
  [...$('ticks').children].forEach((tick, i) => tick.classList.toggle('on', i === index));
  if (state.comparing) return loadCompare().catch(fail);
  const stop = state.stops[index];
  if (!stop) return;
  clearExtras();
  const matched = stop.card.state !== 'nomatch';
  // An unmatched login shows that one sentence and nothing else.
  for (const id of ['asked', 'proof', 'tools']) $(id).hidden = !matched;
  $('answer').replaceChildren(answerCard(stop.card, new Set(stop.changed.keys)));
  if (!matched) return;
  $('who').textContent = `${stop.rider} · ${stop.time}`;
  $('question-text').textContent = stop.question;
  showProof(stop);
  if ($('ai-toggle').checked) scheduleAi();
}

function fail(error) {
  for (const id of ['asked', 'proof', 'tools']) $(id).hidden = true;
  $('answer').replaceChildren(make('p', `Something went wrong: ${error.message}`, 'ticket nomatch'));
}

async function loadWalk() {
  const request = ++state.request;
  const data = await get('/api/walk', { size: state.size, login: state.login });
  if (request !== state.request) return;
  state.stops = data.stops;
  show(state.index);
}

async function loadCompare() {
  const request = state.request;
  const at = state.meta.stops[state.index];
  const size = state.meta.compare_size;
  const riders = [state.meta.mira, state.meta.robin].filter(Boolean);
  const answers = await Promise.all(riders.map((login) => get('/api/answer', { size, login, at })));
  if (request !== state.request || !state.comparing) return;
  const label = state.meta.datasets.find((d) => d.key === size).label;
  $('compare').replaceChildren(make('p', `Both riders are asked in the ${label} company.`, 'compare-note'), ...answers.map((stop) => {
    const column = make('div');
    if (stop.card.state !== 'nomatch') {
      const asked = make('div', undefined, 'asked');
      asked.append(make('span', `${stop.rider} · ${stop.time}`, 'who'), make('p', stop.question));
      column.append(asked);
    }
    column.append(answerCard(stop.card, new Set()));
    return column;
  }));
}

let aiTimer;
function scheduleAi() {
  // Wait for the slider to settle, so dragging does not call for every stop passed.
  clearTimeout(aiTimer);
  aiTimer = setTimeout(askAi, 350);
}

async function askAi() {
  const request = state.request;
  const at = state.meta.stops[state.index];
  let data;
  try {
    data = await get('/api/wording', { size: state.size, login: state.login, at }, { method: 'POST' });
  } catch (error) {
    return; // the standard answer stays
  }
  if (request !== state.request || !$('ai-toggle').checked) return;
  $('ai-note').textContent = data.note;
  $('ai-note').hidden = false;
  if (data.sent) {
    $('ai-facts').textContent = `Sent to the AI:\n${JSON.stringify(data.facts, null, 2)}`;
    $('ai-facts').hidden = false;
  }
  if (data.text) {
    const reason = $('answer').querySelector('.reason');
    reason.textContent = data.text;
    reason.prepend(make('span', 'AI-worded', 'ai-tag'), ' ');
  }
}

$('replay').addEventListener('click', async () => {
  const request = state.request;
  const box = $('replay-result');
  try {
    const data = await get('/api/replay',
      { size: state.size, login: state.login, at: state.meta.stops[state.index] }, { method: 'POST' });
    if (request !== state.request) return;
    const list = make('ol');
    list.append(...(data.steps || []).map((step) => {
      const added = step.changed_store === null ? '' : step.changed_store ? ' (stored)' : ' (ignored: already stored)';
      return make('li', `${step.label}${added}: ${step.headline}`);
    }));
    const event = data.event ? [make('code', data.event.id)] : [];
    box.replaceChildren(make('p', data.message), list, ...event);
  } catch (error) {
    box.replaceChildren(make('p', error.message));
  }
  box.hidden = false;
});

$('ai-toggle').addEventListener('change', () => show(state.index));
$('time').addEventListener('input', () => show(Number($('time').value)));

$('compare-button').addEventListener('click', () => {
  state.comparing = !state.comparing;
  $('compare-button').setAttribute('aria-pressed', String(state.comparing));
  $('single').hidden = state.comparing;
  $('compare').hidden = !state.comparing;
  $('compare').replaceChildren();
  show(state.index);
});

function ask(login) {
  state.login = login;
  $('login').value = login;
  closeRiders();
  if (state.comparing) $('compare-button').click();
  loadWalk().catch(fail);
}

// The searchable rider list. Rows are added in batches as you scroll, so every
// rider of a 10,000 person company can be reached without typing anything.
const BATCH = 100;
const picker = { all: [], matches: [], shown: 0, active: -1 };

async function loadRiders() {
  const size = state.size;
  picker.all = [];
  const data = await get('/api/riders', { size });
  if (size !== state.size) return;
  picker.all = data.riders;
  if (!$('drop').hidden) filterRiders('');
}

function filterRiders(text) {
  const wanted = text.trim().toLowerCase();
  picker.matches = picker.all.filter((r) => !wanted || r.login.toLowerCase().includes(wanted)
    || (r.name || '').toLowerCase().includes(wanted));
  picker.shown = 0;
  picker.active = -1;
  $('login').removeAttribute('aria-activedescendant');
  $('riders').replaceChildren();
  $('riders').scrollTop = 0;
  moreRiders();
  const count = picker.matches.length;
  $('riders-count').textContent = count
    ? `${count.toLocaleString()} rider${count === 1 ? '' : 's'}`
    : 'No rider matches. Press Ask to try this login anyway.';
}

function moreRiders() {
  const next = picker.matches.slice(picker.shown, picker.shown + BATCH);
  $('riders').append(...next.map((rider, i) => {
    const row = make('li', undefined, rider.name ? '' : 'unmatched');
    row.id = `rider-${picker.shown + i}`;
    row.setAttribute('role', 'option');
    row.append(make('b', rider.name || 'No single staff match'), make('span', rider.login));
    row.addEventListener('click', () => ask(rider.login));
    return row;
  }));
  picker.shown += next.length;
}

function openRiders(text) {
  $('drop').hidden = false;
  $('login').setAttribute('aria-expanded', 'true');
  filterRiders(text);
}

function closeRiders() {
  $('drop').hidden = true;
  $('login').setAttribute('aria-expanded', 'false');
  $('login').removeAttribute('aria-activedescendant');
}

function highlight(index) {
  if (!picker.matches.length) return;
  picker.active = Math.max(0, Math.min(index, picker.matches.length - 1));
  while (picker.active >= picker.shown) moreRiders();
  for (const row of $('riders').children) row.removeAttribute('aria-selected');
  const row = $('riders').children[picker.active];
  row.setAttribute('aria-selected', 'true');
  row.scrollIntoView({ block: 'nearest' });
  $('login').setAttribute('aria-activedescendant', row.id);
}

$('riders').addEventListener('scroll', () => {
  const list = $('riders');
  if (list.scrollTop + list.clientHeight > list.scrollHeight - 200) moreRiders();
});
// Opening shows everyone, whatever is in the box; typing narrows the list.
$('login').addEventListener('click', () => { $('login').select(); openRiders(''); });
$('login').addEventListener('input', () => openRiders($('login').value));
$('riders-open').addEventListener('click', () => {
  if (!$('drop').hidden) return closeRiders();
  $('login').focus();
  openRiders('');
});
$('login').addEventListener('keydown', (event) => {
  if (event.key === 'Escape' || event.key === 'Tab') return closeRiders();
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    if ($('drop').hidden) openRiders('');
    highlight(picker.active + (event.key === 'ArrowDown' ? 1 : -1));
  } else if (event.key === 'Enter' && !$('drop').hidden && picker.active >= 0) {
    event.preventDefault();
    ask(picker.matches[picker.active].login);
  }
});
document.addEventListener('click', (event) => {
  if (!$('combo').contains(event.target)) closeRiders();
});

$('unknown').addEventListener('click', () => {
  ask(state.meta.datasets.find((d) => d.key === state.size).unknown);
});

// Enter or Ask sends exactly what is in the box; matching ignores case.
$('who-form').addEventListener('submit', (event) => {
  event.preventDefault();
  ask($('login').value.trim());
});

$('size').addEventListener('change', () => {
  state.size = $('size').value;
  closeRiders();
  loadRiders().catch(fail);
  loadWalk().catch(fail);
});

(async () => {
  // Optional deep link: ?size=1000&login=...&at=08:52&compare=1
  const link = new URLSearchParams(location.search);
  state.meta = await get('/api/meta', {});
  const sizes = state.meta.datasets;
  $('size').replaceChildren(...sizes.map((d) => {
    const option = make('option', d.label);
    option.value = d.key;
    return option;
  }));
  $('size-label').hidden = sizes.length < 2;
  state.size = sizes.some((d) => d.key === link.get('size')) ? link.get('size') : sizes[0].key;
  $('size').value = state.size;
  state.login = link.get('login') || state.meta.mira;
  $('login').value = state.login;
  const wanted = state.meta.stops.indexOf(link.get('at'));
  if (wanted >= 0) state.index = wanted;
  $('time').max = state.meta.stops.length - 1;
  $('ticks').replaceChildren(...state.meta.stops.map((hhmm, i) => {
    const tick = make('button', friendly(hhmm));
    tick.type = 'button';
    tick.addEventListener('click', () => show(i));
    return tick;
  }));
  if (link.get('proof')) $('proof').open = true;
  await Promise.all([loadRiders(), loadWalk()]);
  if (link.get('compare')) $('compare-button').click();
})().catch(fail);
