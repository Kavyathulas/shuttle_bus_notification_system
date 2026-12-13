"""Measure the solver against a naive baseline at both company sizes.

    python bench.py                 about 5 minutes
    python bench.py --quick         baseline sampled at both sizes, under a minute

Entry:    read the folder once, build indexes once, answer every question.
Baseline: re-read the folder and rebuild everything for every question.
Both use the same rules (solver.py), so only the reuse differs. Each run is a
separate process, and its peak memory is read from the operating system.
Numbers marked "est." are scaled up from a sample; everything else is measured.
"""
import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import solver

HERE = Path(__file__).resolve().parent
SIZES = ('1000', '10000')
MIRA = 'mira.sen@tamarind.example'


def peak_mib():
    """Peak resident memory of this process."""
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    'PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                    'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage',
                    'PagefileUsage', 'PeakPagefileUsage')]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel, psapi = ctypes.WinDLL('kernel32'), ctypes.WinDLL('psapi')
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return counters.PeakWorkingSetSize / 2 ** 20
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (2 ** 20 if sys.platform == 'darwin' else 2 ** 10)


def machine():
    name, ram = platform.processor(), None
    if sys.platform == 'win32':
        import ctypes
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
            name = winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()
        kib = ctypes.c_ulonglong()
        if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kib)):
            ram = kib.value / 2 ** 20
    else:
        try:
            ram = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2 ** 30
        except (ValueError, OSError):
            pass
    return '%s, %s logical CPUs, %s RAM, %s, Python %s' % (
        name, os.cpu_count(), '%.0f GB' % ram if ram else 'unknown', platform.platform(),
        platform.python_version())


# ---------------------------------------------------------------- child runs

def line(store, question):
    return json.dumps(dict(q=question['id'], **solver.answer(store, question))) + '\n'


def child_entry(folder, out, sample):
    store = solver.Store.load(folder)
    with open(out, 'w', encoding='utf-8') as sink:
        for question in solver.read(folder, 'questions'):
            sink.write(line(store, question))
    return {'peak': peak_mib()}


def child_baseline(folder, out, sample):
    questions = list(solver.read(folder, 'questions'))
    total = len(questions)
    if sample and sample < total:
        questions = [questions[i * total // sample] for i in range(sample)]
    each = []
    with open(out, 'w', encoding='utf-8') as sink:
        for question in questions:
            started = time.perf_counter()
            store = solver.Store.load(folder)
            sink.write(line(store, question))
            del store
            each.append(time.perf_counter() - started)
    return {'peak': peak_mib(), 'asked': len(questions), 'total': total,
            'median': statistics.median(each), 'mean': statistics.mean(each)}


def child_update(folder, out, sample):
    """Change one record that matters to Mira at 9:00, then ask the same question."""
    store = solver.Store.load(folder)
    question = next(q for q in solver.read(folder, 'questions')
                    if solver.lower(q['login']) == MIRA and 'T09:00' in q['at'])
    before = solver.answer(store, question)
    record = store.records['dispatch'][before['decision']['marshal']][0]
    versions = [dict(record, gate=record['gate'] + 1), dict(record)]
    times = []
    for turn in range(2000):
        started = time.perf_counter()
        store.ingest('dispatch', versions[turn % 2])
        answer = solver.answer(store, question)
        times.append(time.perf_counter() - started)
        if turn == 0:
            after = answer
    org, staff = question['org'], before['identity']['staff']
    addresses = store.addresses(org, staff)
    day = record['day']
    read_again = {
        'alias rows': sum(len(store.rows('address', (org, a))) for a in addresses),
        'emails': sum(len(store.rows('mail', (org, a))) for a in addresses),
        'dispatch rows': len(store.rows('dispatch', (org, record['trip'], day))),
        'notes': len(store.rows('notes', (org, staff))),
    }
    return {'seconds': statistics.median(times), 'question': question['id'],
            'before': before['decision']['gate'], 'after': after['decision']['gate'],
            'read_again': read_again}


CHILDREN = {'entry': child_entry, 'baseline': child_baseline, 'update': child_update}


# ---------------------------------------------------------------- parent

def run(mode, folder, out, sample=0):
    started = time.perf_counter()
    done = subprocess.run([sys.executable, str(HERE / 'bench.py'), '--child', mode, str(folder),
                           str(out), str(sample)], capture_output=True, text=True, check=True)
    result = json.loads(done.stdout)
    result['wall'] = time.perf_counter() - started
    return result


def points(size, out):
    done = subprocess.run([sys.executable, str(HERE / 'check.py'), 'shuttle', size, str(out)],
                          capture_output=True, text=True)
    found = [row for row in done.stdout.splitlines() if row.startswith('Correct groups')]
    return found[0].split('|')[1].strip() if found else 'not graded'


def seconds(value):
    return '%.0f s' % value if value >= 100 else '%.2f s' % value


def main():
    if sys.argv[1:2] == ['--child']:
        mode, folder, out, sample = sys.argv[2:6]
        print(json.dumps(CHILDREN[mode](Path(folder), out, int(sample))))
        return
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--quick', action='store_true', help='sample the baseline at both sizes')
    cli.add_argument('--sample', type=int, default=25, help='questions in a sampled baseline')
    args = cli.parse_args()
    print('Machine: %s\n' % machine(), flush=True)
    rows, notes = [], []
    with tempfile.TemporaryDirectory() as temp:
        for size in SIZES:
            folder = HERE / 'data' / size / 'shuttle'
            out = Path(temp) / ('%s.jsonl' % size)
            for name in solver.TABLES + ('questions',):
                (folder / (name + '.jsonl')).read_bytes()  # warm the file cache for every run alike

            runs = [run('entry', folder, out) for _ in range(5)]
            entry_wall = statistics.median(r['wall'] for r in runs)
            entry_peak = max(r['peak'] for r in runs)
            entry_points = points(size, out)
            update = run('update', folder, out)

            full = size == '1000' and not args.quick
            base_out = Path(temp) / ('base-%s.jsonl' % size)
            print('%s: running the %s baseline...' % (size, 'full' if full else 'sampled'), flush=True)
            base = run('baseline', folder, base_out, 0 if full else args.sample)
            if full:
                base_total, base_points = seconds(base['wall']), points(size, base_out)
            else:
                base_total = '%s est.' % seconds(base['mean'] * base['total'])
                entry_rows = set(out.read_text(encoding='utf-8').splitlines())
                same = all(r in entry_rows for r in base_out.read_text(encoding='utf-8').splitlines())
                base_points = 'not measured (%d sampled rows %s the entry’s)' % (
                    base['asked'], 'match' if same else 'DIFFER FROM')
            rows.append((size, 'Baseline', base_total, '%.0f' % base['peak'],
                         seconds(base['median']), base_points))
            rows.append((size, 'Entry', seconds(entry_wall), '%.0f' % entry_peak,
                         '%.3f ms' % (update['seconds'] * 1000), entry_points))
            notes.append('%s: after changing the confirmation for question %s the gate went %s -> %s. '
                         'Records looked at again: %s.' % (
                             size, update['question'], update['before'], update['after'],
                             ', '.join('%d %s' % (n, k) for k, n in update['read_again'].items())))
    print('\n| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |')
    print('| ---: | --- | ---: | ---: | ---: | ---: |')
    for row in rows:
        print('| %s |' % ' | '.join(('{:,}'.format(int(row[0])),) + row[1:]))
    print()
    print('\n'.join(notes))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    main()
