"""What Chief says, and why. Shared by demo.py and app.py so they cannot disagree.

Every decision comes from solver.py. This module only words it, lists the record
IDs behind it and picks out the look-alikes that were turned down. It only reads.
Rules for anything shown here: nothing from the future, from another
organisation, past its access cut-off or forgotten; note text is never shown.
"""
import re
from collections import Counter
from datetime import timedelta

import solver
from solver import IST, PASS_SENDER, Store, lower, when

STOPS = ('08:43', '08:52', '08:53', '08:54', '09:00', '09:03')
NO_LOGIN = 'We couldn’t match your login'
CHECKING = 'We’re still checking your gate. Please ask the transport desk.'
CANCELLED = 'Your bus is cancelled today. Please ask the transport desk.'
HIDDEN = '(text hidden on screen)'

REASONS = {
    'agreed': 'The transport sheet and the boarding staff both show Gate {gate}.',
    'no_confirmation': 'The boarding staff have not confirmed the gate on the transport sheet.',
    'disagreement': 'The transport sheet and the boarding staff show different gates.',
    'sheets_disagree': 'Two current transport sheets show different details.',
    'no_sheet': 'There is no approved transport sheet for your bus yet.',
    'odd_record': 'One of the transport records for your bus cannot be read safely.',
    'no_pass': 'I can’t find one clear boarding pass for you today.',
    'cancelled': 'Your latest boarding pass cancels today’s bus.',
}


def clock(value):
    """"9:10 am" from a time or timestamp."""
    moment = when(value) if isinstance(value, str) else value
    if moment is None:
        return 'unknown time'
    moment = moment.astimezone(IST)
    return '%d:%02d %s' % (moment.hour % 12 or 12, moment.minute, 'am' if moment.hour < 12 else 'pm')


def departure_time(text):
    match = re.fullmatch(r'([01]?[0-9]|2[0-3]):([0-5][0-9])', text or '')
    if not match:
        return None
    hour = int(match[1])
    return '%d:%s %s' % (hour % 12 or 12, match[2], 'am' if hour < 12 else 'pm')


def standing_gate(text):
    """The gate the rider says they are at, if their question says so."""
    match = re.search(r'\bat Gate ([0-9]+)\b', text or '', re.IGNORECASE)
    return int(match[1]) if match else None


class Dataset:
    """One company folder, loaded once."""

    def __init__(self, folder):
        self.folder = folder
        self.store = Store.load(folder)
        self.questions = list(solver.read(folder, 'questions'))
        self.by_login = {}
        for q in self.questions:
            self.by_login.setdefault((q.get('org'), lower(q.get('login'))), []).append(q)
        orgs = Counter(q.get('org') for q in self.questions)
        self.org = orgs.most_common(1)[0][0] if orgs else 'TW'
        days = Counter(when(q.get('at')).astimezone(IST).date().isoformat()
                       for q in self.questions if when(q.get('at')))
        self.day = days.most_common(1)[0][0] if days else '2026-12-14'

    def question(self, login, hhmm, org=None):
        """The rider's question at that time, using their own wording from the folder."""
        org = org or self.org
        asked = self.by_login.get((org, lower(login)), [])
        at = '%sT%s+05:30' % (self.day, hhmm)
        same_time = [q for q in asked if when(q.get('at')) == when(at)]
        if same_time:
            return same_time[0]
        text = next((q['text'] for q in asked if standing_gate(q.get('text'))),
                    asked[0].get('text') if asked else 'Which gate for my shift bus?')
        return {'id': 'preview', 'org': org, 'login': login, 'at': at, 'text': text}


# ---------------------------------------------------------------- the answer

def person_name(store, org, staff):
    names = {r.get('name') for _, r, _ in store.rows('staff', (org, staff))}
    return names.pop() if len(names) == 1 else None


def record_in(store, table, rid):
    versions = store.records[table].get(rid)
    return versions[0] if versions else {}


def evidence_for(store, question, result):
    at, passage = when(question['at']), result['passage']
    if not passage or not passage['trip']:
        return None
    return store.evidence(question['org'], passage['trip'], at.astimezone(IST).date().isoformat(), at)


def card(store, question, result):
    """The rider's answer. No record IDs."""
    if not result['identity']:
        return {'state': 'nomatch', 'headline': NO_LOGIN}
    evidence = evidence_for(store, question, result)
    route = result['decision'] and result['decision']['route']
    gate = result['decision'] and result['decision']['gate']
    departure = departure_time(evidence and evidence['departure'])
    out = {'route': route, 'departure': departure, 'gate': gate}
    if not result['passage']:
        state, headline, why = 'check', CHECKING, 'no_pass'
    elif not result['passage']['trip']:
        state, headline, why = 'check', CANCELLED, 'cancelled'
    elif gate is None:
        state, headline, why = 'check', CHECKING, evidence['why']
    else:
        stay = standing_gate(question.get('text')) == gate
        state = 'stay' if stay else 'go'
        headline = '%s Gate %d' % ('Stay at' if stay else 'Go to', gate)
        why = 'agreed'
    return dict(out, state=state, headline=headline, reason=REASONS[why].format(gate=gate))


def proof(store, question, result):
    """The four groups, each as plain lines with the record IDs behind them."""
    if not result['identity']:
        return []
    org = question['org']
    identity, passage, decision, note = (result[g] for g in solver.GROUPS)

    def line(key, text, *ids):
        return {'key': key, 'text': text, 'ids': [i for i in ids if i]}

    name = person_name(store, org, identity['staff']) or 'one employee'
    groups = [{'group': 'identity', 'lines': [line(
        'identity', 'Your login belongs to one active employee: %s.' % name,
        identity['staff'], identity['alias'])]}]

    if passage:
        mail = record_in(store, 'mail', passage['mail'])
        number = solver.pass_line(mail.get('body'))[0]
        text = 'Boarding pass %d, sent %s to an address that was yours at that moment.' % (
            number, clock(mail.get('sent')))
        if not passage['trip']:
            text += ' It cancels the bus.'
        lines = [line('passage', text, passage['mail'], passage['alias'], passage['trip'])]
    else:
        lines = [line('passage', 'No single valid pass.')]
    groups.append({'group': 'passage', 'lines': lines})

    lines = []
    if decision:
        for key, label in (('sheet', 'Approved sheet'), ('marshal', 'Boarding staff confirmation')):
            rid = decision[key]
            if rid:
                r = record_in(store, 'dispatch', rid)
                lines.append(line(key, '%s: revision %d, posted %s, Gate %d.' % (
                    label, r['revision'], clock(r['at']), r['gate']), rid))
            else:
                lines.append(line(key, '%s: none usable now.' % label))
        lines.append(line('gate', 'Agreed: Gate %d, route %s.' % (decision['gate'], decision['route'])
                          if decision['gate'] is not None else 'No agreed gate. Route %s.' % decision['route']))
    else:
        lines.append(line('gate', 'No decision.'))
    groups.append({'group': 'decision', 'lines': lines})

    groups.append({'group': 'note', 'lines': [
        line('note', 'One personal note applies %s.' % HIDDEN, note['source']) if note
        else line('note', 'No note to show.')]})
    return groups


def safe_result(result):
    """The four groups as data, with any note text masked."""
    if not result['note']:
        return result
    return dict(result, note=dict(result['note'], text=HIDDEN))


# ---------------------------------------------------------------- look-alikes

def same_name(store, org, staff):
    """Another active employee with the rider's full name, and their newest pass mail."""
    name = person_name(store, org, staff)
    others = sorted(key[1] for key, rows in store.index['staff'].items()
                    if key[0] == org and key[1] != staff and rows[0][1].get('name') == name
                    and store.is_active(*key))
    return name, others


def rejected(store, question, result, limit_per_kind=1):
    """Records that look right and are not. Only records readable at question time."""
    if not result['identity']:
        return []
    org, at = question['org'], when(question['at'])
    staff = result['identity']['staff']
    passage = result['passage']
    day = at.astimezone(IST).date()
    found = []

    def add(rank, kind, rid, what, why):
        found.append({'rank': rank, 'kind': kind, 'id': rid, 'what': what, 'why': why})

    mail = []
    for address in store.addresses(org, staff):
        mail.extend((rid, r, f) for rid, r, f in store.rows('mail', (org, address))
                    if not f['odd'] and f['sent'] <= at and f['received'] <= at)
    # Newest first, so one example per kind is the most tempting one.
    for rid, r, f in sorted(mail, key=lambda row: (row[2]['sent'], row[0]), reverse=True):
        body = r.get('body') or ''
        owner = store.resolve(org, r.get('to'), f['sent'])
        mine = bool(owner) and owner[1] == staff
        sender = lower(r.get('sender')) or ''
        sent = clock(f['sent'])
        gate = re.search(r'Gate ([0-9]+)', body)
        if sender != PASS_SENDER:
            if not mine:
                continue
            subject = r.get('subject') or ''
            if subject.startswith('Fwd'):
                add(3, 'forwarded', rid, 'A forwarded email sent %s' % sent,
                    'Forwarded and quoted text proves nothing, and it is not from %s.' % PASS_SENDER)
            elif any(row.startswith('>') for row in body.split('\n')):
                add(2, 'quoted reply', rid, 'A reply sent %s quoting an old gate' % sent,
                    'A quoted line cannot authorise a move.')
            else:
                add(4, 'look-alike sender', rid, 'A pass-like email from %s' % sender,
                    'Only %s issues passes.' % PASS_SENDER)
        elif f['ticket']:
            if not mine:
                now = store.resolve(org, r.get('to'), at)
                held = bool(now) and now[1] == staff
                add(5 if held else 5.5, 'address changed owner', rid,
                    'A real pass sent %s to an address you %s' % (sent, 'hold now' if held else 'used to hold'),
                    'When it was sent, that address was not yours, so it is not your pass.')
            elif f['ticket'][2] != day.isoformat():
                add(8, 'another day', rid, 'A pass sent %s for %s' % (sent, f['ticket'][2]),
                    'It is not for today.')
            elif passage and rid != passage['mail']:
                add(7, 'older pass', rid, 'Pass %d, sent %s' % (f['ticket'][0], sent),
                    'Replaced by a higher numbered pass, even though it arrived in your inbox.')
            elif passage and gate and result['decision']:
                add(1, 'old gate in email', rid,
                    'Your own pass email sent %s, which says Gate %s' % (sent, gate[1]),
                    'It proves which bus is yours, but a gate written in an email may be out of '
                    'date and cannot authorise a move.')

    name, others = same_name(store, org, staff)
    for other in others:
        passes = []
        for address in store.addresses(org, other):
            for rid, _, f in store.rows('mail', (org, address)):
                if f['ticket'] and not f['odd'] and f['sent'] <= at and f['received'] <= at:
                    owner = store.resolve(org, address, f['sent'])
                    if owner and owner[1] == other:
                        passes.append((f['sent'], rid))
        if passes:
            add(6, 'same name', max(passes)[1], 'A pass for another %s (%d other active employees '
                'share your name)' % (name, len(others)),
                'A name proves nothing. Your login, not your name, picks the employee.')
            break

    if passage and passage['trip'] and result['decision']:
        used = {result['decision']['sheet'], result['decision']['marshal']}
        today = store.dispatch_at(org, passage['trip'], day.isoformat(), at)
        for rid, r, f in sorted(today, key=lambda row: (row[1].get('revision', 0), row[0]), reverse=True):
            if rid in used or f['odd']:
                continue
            if r.get('status') == 'draft':
                add(9, 'draft sheet', rid, 'A draft sheet showing Gate %d' % r['gate'],
                    'A draft is not approved.')
            elif (r.get('kind'), r.get('status')) in (('sheet', 'approved'), ('marshal', 'confirmed')):
                add(10, 'replaced record', rid, 'An earlier %s (revision %d, Gate %d)' % (
                    'sheet' if r['kind'] == 'sheet' else 'confirmation', r['revision'], r['gate']),
                    'A newer revision replaces it.')
        yesterday = (day - timedelta(days=1)).isoformat()
        for rid, r, f in store.dispatch_at(org, passage['trip'], yesterday, at):
            if not f['odd']:
                add(11, 'yesterday’s record', rid, 'Yesterday’s confirmation showing Gate %d' % r['gate'],
                    'It is for a different day.')

    shown, kinds = [], Counter()
    for item in sorted(found, key=lambda item: item['rank']):
        kinds[item['kind']] += 1
        if kinds[item['kind']] <= limit_per_kind:
            shown.append({k: item[k] for k in ('kind', 'id', 'what', 'why')})
    return shown


# ---------------------------------------------------------------- together

def present(store, question):
    """Everything about one question. An unmatched login gets the card and nothing else."""
    result = solver.answer(store, question)
    out = {'time': clock(question['at']), 'card': card(store, question, result)}
    if result['identity']:
        out.update(question=question.get('text'), proof=proof(store, question, result),
                   rejected=rejected(store, question, result), groups=safe_result(result),
                   rider=person_name(store, question['org'], result['identity']['staff']))
    return out


def changes(before, after):
    """What differs between two stops: keys to highlight, and words for them.

    Only the new state is described, so a withdrawn or forgotten record is never
    named again."""
    keys, words = [], []
    old, new = before['card'], after['card']
    for key, label in (('headline', 'Answer'), ('reason', 'Reason'), ('route', 'Route'),
                       ('departure', 'Departure')):
        if old.get(key) != new.get(key):
            keys.append(key)
            if key == 'headline':
                words.append('Answer is now: %s' % new['headline'])
            elif key == 'route' and new.get(key):
                words.append('Route: %s' % new[key])

    def lines(stop):
        return {line['key']: line for group in stop.get('proof', []) for line in group['lines']}

    was, now = lines(before), lines(after)
    for key, line in now.items():
        if was.get(key) != line:
            keys.append(key)
            if key != 'identity':
                words.append(line['text'] + (' [%s]' % line['ids'][0] if line['ids'] else ''))
    return {'keys': keys, 'words': words}


def walk(dataset, login, org=None):
    stops, previous = [], None
    for hhmm in STOPS:
        stop = present(dataset.store, dataset.question(login, hhmm, org))
        stop['hhmm'] = hhmm
        stop['changed'] = changes(previous, stop) if previous else {'keys': [], 'words': []}
        stops.append(stop)
        previous = stop
    return stops


# ---------------------------------------------------------------- replay

def scratch_copy(store, org, staff, trip, day):
    """A small throwaway store with just this rider's records."""
    scratch = Store()
    addresses = store.addresses(org, staff)
    rows = list(store.rows('staff', (org, staff))) + list(store.rows('notes', (org, staff)))
    tables = ['staff'] * len(store.rows('staff', (org, staff))) + \
             ['notes'] * len(store.rows('notes', (org, staff)))
    for address in addresses:
        for row in store.rows('address', (org, address)):
            rows.append(row)
            tables.append('aliases')
            for other in store.rows('staff', (org, row[2]['staff'])):
                rows.append(other)
                tables.append('staff')
        for row in store.rows('mail', (org, address)):
            rows.append(row)
            tables.append('mail')
    for row in store.rows('dispatch', (org, trip, day)):
        rows.append(row)
        tables.append('dispatch')
    for table, (_, record, _) in zip(tables, rows):
        scratch._add(table, record)
    return scratch


def replay(store, question):
    """Deliver the newest event once, then replay it twice, on a throwaway copy."""
    result = solver.answer(store, question)
    if not result['identity']:
        return {'card': {'state': 'nomatch', 'headline': NO_LOGIN}}
    passage, at = result['passage'], when(question['at'])
    if not passage:
        return {'message': 'There is no event to replay yet.', 'steps': []}
    org, day = question['org'], at.astimezone(IST).date().isoformat()
    decision = result['decision'] or {}
    used = [decision.get(k) for k in ('sheet', 'marshal') if decision.get(k)]
    if used:
        table, rid = 'dispatch', max(used, key=lambda i: (when(record_in(store, 'dispatch', i)['at']), i))
    else:
        table, rid = 'mail', passage['mail']
    event = record_in(store, table, rid)
    if event.get('id') != rid:
        return {'message': 'There is no event to replay yet.', 'steps': []}

    scratch = scratch_copy(store, org, result['identity']['staff'], passage['trip'], day)
    scratch._unindex(table, rid, scratch.records[table].pop(rid)[0])

    def state(label, added):
        answer = solver.answer(scratch, question)
        return {'label': label, 'changed_store': added, 'headline': card(scratch, question, answer)['headline'],
                'groups': safe_result(answer)}

    steps = [state('Before the event arrives', None)]
    for label in ('Event arrives', 'Replay 1', 'Replay 2'):
        steps.append(state(label, scratch.ingest(table, dict(event))))
    unchanged = all(not s['changed_store'] and s['groups'] == steps[1]['groups'] for s in steps[2:])
    what = ('the boarding staff confirmation' if event.get('kind') == 'marshal'
            else 'the transport sheet' if event.get('kind') == 'sheet' else 'your boarding pass email')
    message = ('Replayed %s twice: nothing changed.' if unchanged
               else 'Replaying %s CHANGED SOMETHING.') % what
    return {'message': message, 'event': {'id': rid, 'what': what}, 'steps': steps}
