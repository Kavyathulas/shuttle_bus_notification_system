"""Terminal demo. Reads records only: nothing is sent, booked or created.

    python demo.py                      Mira at 9:00, then the whole walk-through
    python demo.py x619660816597        start from another question ID
    python demo.py --data DIR --large DIR
"""
import argparse
import sys
from pathlib import Path

import chief
import solver
from solver import when

HERE = Path(__file__).resolve().parent
MIRA = 'mira.sen@tamarind.example'


def title(text):
    print('\n%s\n%s' % (text, '=' * len(text)))


def show_card(card, indent='  '):
    print(indent + card['headline'])
    if card.get('reason'):
        print(indent + card['reason'])
    if card.get('route') or card.get('departure'):
        print(indent + 'Route %s, departs %s' % (card.get('route') or 'unknown', card.get('departure') or 'unknown'))


def one_question(dataset, question):
    shown = chief.present(dataset.store, question)
    title('1. One question')
    print('Question %s at %s from %s: "%s"' % (
        question['id'], shown['time'], question.get('login'), question.get('text')))
    print('\nAnswer')
    show_card(shown['card'])
    if 'proof' not in shown:
        return
    print('\nProof')
    for group in shown['proof']:
        print('  %s' % group['group'])
        for line in group['lines']:
            print('    %s %s' % (line['text'], ('[%s]' % ', '.join(line['ids'])) if line['ids'] else ''))
    title('2. A tempting record that was turned down')
    if not shown['rejected']:
        print('Nothing tempting is readable at this time.')
        return
    first = shown['rejected'][0]
    print('%s [%s]\n  Why not: %s' % (first['what'], first['id'], first['why']))
    if shown['rejected'][1:]:
        print('\nAlso turned down:')
        for item in shown['rejected'][1:]:
            print('  - %s [%s]: %s\n      %s' % (item['what'], item['id'], item['kind'], item['why']))


def clock_walk(dataset):
    title('3. The clock walk for %s' % MIRA)
    for stop in chief.walk(dataset, MIRA):
        print('\n%s' % stop['time'])
        show_card(stop['card'])
        for words in stop['changed']['words']:
            print('    changed: %s' % words)


def find_rider(dataset, route, name, hhmm='09:00'):
    """A login asking at that time whose own bus is on that route."""
    at = when('%sT%s+05:30' % (dataset.day, hhmm))
    for question in dataset.questions:
        if when(question.get('at')) != at:
            continue
        result = solver.answer(dataset.store, question)
        if (result['decision'] or {}).get('route') == route and \
                chief.person_name(dataset.store, question['org'], result['identity']['staff']) == name:
            return question['login']
    return None


def compare(dataset):
    title('4. Two riders at 9:00 am (%d questions in this company)' % len(dataset.questions))
    robin = find_rider(dataset, 'R070', 'Robin Kaur')
    for label, login in (('Mira', MIRA), ('Robin', robin)):
        if not login:
            print('\n%s: not found in this folder.' % label)
            continue
        question = dataset.question(login, '09:00')
        shown = chief.present(dataset.store, question)
        print('\n%s, "%s"' % (shown.get('rider', label), question.get('text')))
        show_card(shown['card'])
        if 'groups' in shown:
            d = shown['groups']['decision'] or {}
            print('  sheet %s, confirmation %s' % (d.get('sheet'), d.get('marshal')))


def forgotten_note(dataset):
    title('5. A forgotten note stays out')
    store = dataset.store
    before = solver.answer(store, dataset.question(MIRA, '08:53'))
    if not before['note']:
        print('No note applies to %s at 8:53 in this folder.' % MIRA)
        return
    note_id = before['note']['source']
    print('8:53 am  one personal note applies [%s] %s' % (note_id, chief.HIDDEN))
    record = chief.record_in(store, 'notes', note_id)
    secret = record['text']
    for hhmm in ('08:54', '09:00'):
        question = dataset.question(MIRA, hhmm)
        everything = repr((solver.answer(store, question), chief.present(store, question)))
        print('%s  note group: %s; its text appears anywhere in the answer or proof: %s' % (
            chief.clock(question['at']), solver.answer(store, question)['note'],
            'YES' if secret in everything else 'no'))
    changed = store.ingest('notes', dict(record))
    print('Delivering the original note record again changes the store: %s. 8:54 note group: %s' % (
        changed, solver.answer(store, dataset.question(MIRA, '08:54'))['note']))
    print('The note is filtered on every request; no answer is cached.')


def duplicate(dataset, question):
    title('6. A duplicate event, replayed twice')
    out = chief.replay(dataset.store, question)
    for step in out.get('steps', []):
        added = step['changed_store']
        print('  %-26s %-28s %s' % (
            step['label'], '' if added is None else 'store changed: %s' % ('yes' if added else 'no'),
            step['headline']))
    if out.get('event'):
        print('Event: %s [%s]' % (out['event']['what'], out['event']['id']))
    print(out.get('message', chief.NO_LOGIN))


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('question', nargs='?', help='a question ID from --data (default: Mira at 9:00)')
    cli.add_argument('--data', type=Path, default=HERE / 'data' / '1000' / 'shuttle')
    cli.add_argument('--large', type=Path, default=HERE / 'data' / '10000' / 'shuttle')
    args = cli.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    dataset = chief.Dataset(args.data)
    if args.question:
        question = next((q for q in dataset.questions if q['id'] == args.question), None)
        if not question:
            cli.error('no question %s in %s' % (args.question, args.data))
    else:
        question = dataset.question(MIRA, '09:00')
    print('Chief, your office assistant. Preview mode: nothing is sent.')
    one_question(dataset, question)
    clock_walk(dataset)
    compare(chief.Dataset(args.large) if args.large.is_dir() else dataset)
    forgotten_note(dataset)
    duplicate(dataset, question)


if __name__ == '__main__':
    main()
