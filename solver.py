"""Answer "which gate for my bus?" from a folder of records. Python 3.9+, standard library only.

    python solver.py data/1000/shuttle > pilot.jsonl
    python solver.py data/1000/shuttle --out pilot.jsonl

Each question gets four groups: identity, passage, decision and note (see GUIDE.md).
A group is null when the records do not settle it; nothing is guessed.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

TABLES = ('aliases', 'dispatch', 'mail', 'notes', 'staff')
GROUPS = ('identity', 'passage', 'decision', 'note')
IST = timezone(timedelta(hours=5, minutes=30))
PASS_SENDER = 'tickets@tamarind.example'
PASS_LINE = re.compile(r'Pass ([0-9]+) \| (?:Board ([A-Za-z0-9_-]+)|Cancel) \| ([0-9]{4}-[0-9]{2}-[0-9]{2})')


def when(text):
    """An ISO timestamp with an offset, or None. Never compare times as text."""
    if not isinstance(text, str):
        return None
    try:
        value = datetime.fromisoformat(text[:-1] + '+00:00' if text.endswith('Z') else text)
    except ValueError:
        return None
    return value if value.tzinfo else None


def india(value):
    """India time to the minute, e.g. 2026-12-14T13:45+05:30."""
    return value.astimezone(IST).isoformat(timespec='minutes')


def read(folder, name):
    path = Path(folder) / (name + '.jsonl')
    with path.open(encoding='utf-8-sig') as lines:
        for number, line in enumerate(lines, 1):
            if line.strip():
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError('%s line %d is not an object' % (path, number))
                yield record


def lower(text):
    return text.strip().lower() if isinstance(text, str) else None


def text_key(*values):
    """An index key, or None when a part is missing or not text."""
    return values if all(isinstance(v, str) for v in values) else None


# ---------------------------------------------------------------- parsing
# Each parser returns ([(index name, key), ...], fields). fields['odd'] marks a
# record that cannot be trusted; lookups that meet one answer null.

def parse_staff(r):
    fields = {'odd': not isinstance(r.get('active'), bool)}
    return [('staff', text_key(r.get('org'), r.get('staff')))], fields


def parse_aliases(r):
    start, end = when(r.get('start')), when(r.get('end'))
    fields = {'start': start, 'end': end, 'staff': r.get('staff'),
              'odd': start is None or (r.get('end') is not None and end is None)
              or not isinstance(r.get('staff'), str)}
    org = r.get('org')
    return [('address', text_key(org, lower(r.get('email')))),
            ('person', text_key(org, r.get('staff')))], fields


def pass_line(body):
    """(pass number, trip or None for a cancellation, day) from the first line only,
    so quoted and forwarded text below it counts for nothing."""
    if not isinstance(body, str):
        return None
    match = PASS_LINE.fullmatch(body.split('\n', 1)[0].strip())
    return (int(match[1]), match[2], match[3]) if match else None


def parse_mail(r):
    sent, received = when(r.get('sent')), when(r.get('received'))
    ticket = pass_line(r.get('body')) if lower(r.get('sender')) == PASS_SENDER else None
    fields = {'sent': sent, 'received': received, 'ticket': ticket,
              'odd': sent is None or received is None}
    return [('mail', text_key(r.get('org'), lower(r.get('to'))))], fields


def is_number(value):
    return isinstance(value, int) and not isinstance(value, bool)


def parse_dispatch(r):
    at, ends = when(r.get('at')), when(r.get('access_ends'))
    fields = {'at': at, 'ends': ends,
              'odd': at is None or (r.get('access_ends') is not None and ends is None)
              or not is_number(r.get('revision')) or not is_number(r.get('gate'))
              or not isinstance(r.get('route'), str)}
    return [('dispatch', text_key(r.get('org'), r.get('trip'), r.get('day')))], fields


def parse_notes(r):
    start, forgot = when(r.get('start')), when(r.get('forgot'))
    fields = {'start': start, 'forgot': forgot,
              'odd': start is None or (r.get('forgot') is not None and forgot is None)
              or not isinstance(r.get('text'), str)}
    return [('notes', text_key(r.get('org'), r.get('owner')))], fields


PARSERS = {'staff': parse_staff, 'aliases': parse_aliases, 'mail': parse_mail,
           'dispatch': parse_dispatch, 'notes': parse_notes}


class Store:
    """All records of one company folder, indexed once.

    index[name][key] is a list of (record id, record, fields).
    """

    def __init__(self):
        self.records = {table: {} for table in TABLES}  # id -> [record, ...]
        self.index = {name: {} for name in ('staff', 'address', 'person', 'mail', 'dispatch', 'notes')}

    @classmethod
    def load(cls, folder):
        """Exact duplicates are kept once. Two different records under one id are
        both kept, so that they disagree openly instead of one silently winning."""
        store = cls()
        for table in TABLES:
            for record in read(folder, table):
                store._add(table, record)
        return store

    def ingest(self, table, record):
        """Add one record, or replace the record with the same id.

        Returns False, and changes nothing, when it is an identical replay."""
        if table not in PARSERS:
            raise ValueError('unknown table: %s' % table)
        rid = record.get('id')
        if not isinstance(rid, str):
            raise ValueError('a record needs a string id')
        record = dict(record)
        versions = self.records[table].get(rid)
        if versions == [record]:
            return False
        for old in versions or []:
            self._unindex(table, rid, old)
        self.records[table].pop(rid, None)
        self._add(table, record)
        return True

    def _add(self, table, record):
        rid = record.get('id')
        if not isinstance(rid, str):
            rid = json.dumps(record, sort_keys=True)
        versions = self.records[table].setdefault(rid, [])
        if record in versions:
            return
        versions.append(record)
        keys, fields = PARSERS[table](record)
        for name, key in keys:
            if key is not None:
                self.index[name].setdefault(key, []).append((rid, record, fields))

    def _unindex(self, table, rid, record):
        for name, key in PARSERS[table](record)[0]:
            bucket = self.index[name].get(key)
            if bucket:
                bucket[:] = [entry for entry in bucket if entry[1] is not record]
                if not bucket:
                    del self.index[name][key]

    def rows(self, name, key):
        return self.index[name].get(key, ())

    # ------------------------------------------------------------ identity

    def is_active(self, org, staff):
        rows = self.rows('staff', (org, staff))
        return bool(rows) and all(not f['odd'] and r['active'] for _, r, f in rows)

    def resolve(self, org, address, at):
        """The one alias row, for an active employee, that owns the address at that
        instant: (alias id, staff key). None if there is no row, or more than one."""
        found = None
        for rid, _, f in self.rows('address', (org, lower(address))):
            if f['odd']:
                return None
            if f['start'] <= at and (f['end'] is None or at < f['end']) and self.is_active(org, f['staff']):
                if found:
                    return None
                found = (rid, f['staff'])
        return found

    def identity(self, org, login, at):
        owner = self.resolve(org, login, at)
        return {'staff': owner[1], 'alias': owner[0]} if owner else None

    # ------------------------------------------------------------- passage

    def addresses(self, org, staff):
        """Every address this employee has ever held. Ownership is checked per email."""
        return sorted({lower(r.get('email')) for _, r, _ in self.rows('person', (org, staff))} - {None})

    def passage(self, org, staff, at):
        """The highest numbered valid pass for today that was this employee's when sent."""
        day = at.astimezone(IST).date().isoformat()
        best, top = [], None
        for address in self.addresses(org, staff):
            for rid, _, f in self.rows('mail', (org, address)):
                if not f['ticket'] or f['ticket'][2] != day:
                    continue
                if f['odd']:
                    return None  # it could be the newest pass
                if f['sent'] > at or f['received'] > at:
                    continue
                owner = self.resolve(org, address, f['sent'])
                if not owner or owner[1] != staff:
                    continue
                rank = (f['ticket'][0], f['sent'])
                if top is None or rank > top:
                    best, top = [], rank
                if rank == top:
                    best.append((rid, owner[0], f['ticket'][1]))
        if not best or len({trip for _, _, trip in best}) > 1:
            return None
        rid, alias, trip = min(best, key=lambda row: row[:2])
        return {'mail': rid, 'alias': alias, 'trip': trip}

    # ------------------------------------------------------------ decision

    def dispatch_at(self, org, trip, day, at):
        """Dispatch records that may be read at this instant. A record that is not
        yet posted, or whose access has ended, is never looked at again."""
        for rid, r, f in self.rows('dispatch', (org, trip, day)):
            if f['at'] is not None and f['at'] > at:
                continue
            if f['ends'] is not None and f['ends'] <= at:
                continue
            yield rid, r, f

    def evidence(self, org, trip, day, at):
        """The sheet and the confirmation that count now, and why the gate is or is not agreed."""
        rows = list(self.dispatch_at(org, trip, day, at))
        out = {'sheet': None, 'marshal': None, 'gate': None, 'route': None, 'departure': None}
        if any(f['odd'] for _, _, f in rows):
            return dict(out, why='odd_record')
        sheets = top_ranked([row for row in rows if row[1].get('kind') == 'sheet'
                             and row[1].get('status') == 'approved'])
        marshals = top_ranked([row for row in rows if row[1].get('kind') == 'marshal'
                               and row[1].get('status') == 'confirmed'])
        if not sheets:
            return dict(out, why='no_sheet')
        if len({r['route'] for _, r, _ in sheets}) > 1:
            return dict(out, why='sheets_disagree')
        out.update(route=sheets[0][1]['route'])
        if len({r['gate'] for _, r, _ in sheets}) > 1:
            out['marshal'] = only(marshals)
            return dict(out, why='sheets_disagree')
        sheet = out['sheet'] = only(sheets)
        out['departure'] = sheet[1].get('departure')
        if not marshals:
            return dict(out, why='no_confirmation')
        out['marshal'] = only(marshals)
        if {(r['gate'], r['route']) for _, r, _ in marshals} != {(sheet[1]['gate'], out['route'])}:
            return dict(out, why='disagreement')
        out['gate'] = sheet[1]['gate']
        return dict(out, why='agreed')

    def decision(self, org, trip, at):
        e = self.evidence(org, trip, at.astimezone(IST).date().isoformat(), at)
        if e['route'] is None:
            return None
        return {'route': e['route'], 'gate': e['gate'],
                'sheet': e['sheet'] and e['sheet'][0], 'marshal': e['marshal'] and e['marshal'][0]}

    # ---------------------------------------------------------------- note

    def note(self, org, staff, at):
        """The latest personal note that has started and has not been forgotten by `at`.

        Worked out from the records on every call: no answer is cached, so a note
        cannot outlive its forget time."""
        rows = self.rows('notes', (org, staff))
        forgotten = {rid for rid, _, f in rows if f['forgot'] is not None and f['forgot'] <= at}
        live = [row for row in rows if row[0] not in forgotten
                and not (row[2]['start'] is not None and row[2]['start'] > at)]
        if not live or any(f['odd'] for _, _, f in live):
            return None
        latest = max(f['start'] for _, _, f in live)
        newest = [row for row in live if row[2]['start'] == latest]
        if len({r['text'] for _, r, _ in newest}) > 1:
            return None
        rid, record, _ = min(newest, key=lambda row: row[0])
        return {'source': rid, 'text': record['text']}


def top_ranked(rows):
    """All rows sharing the highest (revision, posting time)."""
    if not rows:
        return []
    top = max((r['revision'], f['at']) for _, r, f in rows)
    return [row for row in rows if (row[1]['revision'], row[2]['at']) == top]


def only(rows):
    """One of the tied rows when they all say the same gate and route, else None."""
    if len({(r['gate'], r['route']) for _, r, _ in rows}) != 1:
        return None
    return min(rows, key=lambda row: row[0])


def answer(store, question):
    """The four result groups for one question."""
    result = dict.fromkeys(GROUPS)
    at, org = when(question.get('at')), question.get('org')
    if at is None or not isinstance(org, str):
        return result
    identity = result['identity'] = store.identity(org, question.get('login'), at)
    if not identity:
        return result
    passage = result['passage'] = store.passage(org, identity['staff'], at)
    if not passage or not passage['trip']:
        return result
    result['decision'] = store.decision(org, passage['trip'], at)
    result['note'] = store.note(org, identity['staff'], at)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('folder', type=Path, help='directory containing the .jsonl files')
    cli.add_argument('--out', type=Path, help='write here instead of standard output (use this in '
                     'Windows PowerShell, whose ">" changes the text encoding)')
    args = cli.parse_args()
    try:
        store = Store.load(args.folder)
        questions = list(read(args.folder, 'questions'))
    except (OSError, ValueError) as error:
        sys.exit('Could not read the folder: %s' % error)
    out = args.out.open('w', encoding='utf-8') if args.out else sys.stdout
    try:
        for question in questions:
            out.write(json.dumps(dict(q=question.get('id'), **answer(store, question))) + '\n')
    finally:
        if args.out:
            out.close()


if __name__ == '__main__':
    main()
