"""Local web page for Chief. Python 3.9+, standard library only.

    python app.py                 the bundled 1,000 and 10,000 data, http://localhost:8000
    python app.py <folder>        any other folder with the same .jsonl files

Listens on this computer only. Preview mode: nothing is sent, booked or created.
The one outside call is the optional "AI wording" box (see ai.py).
"""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import ai
import chief
from demo import find_rider

HERE = Path(__file__).resolve().parent
BUNDLED = [('1000', '1,000 people', HERE / 'data' / '1000' / 'shuttle'),
           ('10000', '10,000 people', HERE / 'data' / '10000' / 'shuttle')]
STATIC = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript')}
MIRA = 'mira.sen@tamarind.example'


def load_datasets(folder):
    if folder:  # a fresh folder is shown on its own, never mixed with the bundled data
        dataset = chief.Dataset(folder)
        dataset.label = folder.resolve().name
        return {'folder': dataset}
    datasets = {}
    for key, label, path in BUNDLED:
        if path.is_dir():
            datasets[key] = chief.Dataset(path)
            datasets[key].label = label
    return datasets


def at_time(dataset, query):
    hhmm = query.get('at', '09:00')
    if hhmm not in chief.STOPS:
        raise ValueError('unknown time')
    return dataset.question(query.get('login', MIRA), hhmm)


def riders(dataset):
    """Every login that asks something in questions.jsonl, once, ignoring case, with the
    staff name where it matches one active employee at the time it asked."""
    rows = []
    for (org, login), asked in dataset.by_login.items():
        if org != dataset.org or login is None:
            continue
        name = None
        for question in asked:
            at = chief.when(question.get('at'))
            found = at and dataset.store.identity(org, login, at)
            if found:
                name = chief.person_name(dataset.store, org, found['staff'])
                break
        rows.append({'login': login, 'name': name})
    # By the part before "@", so mira.sen@ comes before mira.sen.2ed64f6@.
    return sorted(rows, key=lambda row: (row['login'].split('@')[0], row['login']))


def unknown_login(dataset):
    """An address no record in this company holds, for showing a failed match."""
    number, login = 1, 'nobody@tamarind.example'
    while dataset.store.rows('address', (dataset.org, login)):
        number += 1
        login = 'nobody%d@tamarind.example' % number
    return login


def meta(datasets):
    big = datasets.get('10000') or next(iter(datasets.values()))
    # The story's second rider: asks at 9:00, is on R070 and is called Robin Kaur.
    robin = find_rider(big, 'R070', 'Robin Kaur')
    return {'datasets': [{'key': k, 'label': d.label, 'unknown': unknown_login(d)}
                         for k, d in datasets.items()],
            'stops': list(chief.STOPS), 'mira': MIRA, 'robin': robin,
            'compare_size': next(k for k, d in datasets.items() if d is big)}


def make_handler(datasets):
    pages = {path: ((HERE / 'web' / name).read_bytes(), kind) for path, (name, kind) in STATIC.items()}
    about = meta(datasets)
    lists = {key: riders(dataset) for key, dataset in datasets.items()}

    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, kind='application/json'):
            self.send_response(status)
            self.send_header('Content-Type', kind + '; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; img-src data:")
            self.end_headers()
            self.wfile.write(body)

        def json(self, data, status=200):
            self.send(status, json.dumps(data).encode('utf-8'))

        def route(self, method):
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            if self.headers.get('Host', '').rsplit(':', 1)[0] not in ('localhost', '127.0.0.1'):
                return self.json({'error': 'local use only'}, 403)
            origin = self.headers.get('Origin')
            if origin and urlparse(origin).hostname not in ('localhost', '127.0.0.1'):
                return self.json({'error': 'local use only'}, 403)
            if method == 'GET' and url.path in pages:
                return self.send(200, *pages[url.path])
            if method == 'GET' and url.path == '/api/meta':
                return self.json(about)
            size = query.get('size', next(iter(datasets)))
            dataset = datasets.get(size)
            if not dataset:
                return self.json({'error': 'unknown data set'}, 404)
            if (method, url.path) == ('GET', '/api/riders'):
                return self.json({'riders': lists[size]})
            try:
                if (method, url.path) == ('GET', '/api/walk'):
                    return self.json({'stops': chief.walk(dataset, query.get('login', MIRA))})
                question = at_time(dataset, query)
            except ValueError as error:
                return self.json({'error': str(error)}, 400)
            if (method, url.path) == ('GET', '/api/answer'):
                return self.json(chief.present(dataset.store, question))
            if (method, url.path) == ('POST', '/api/replay'):
                return self.json(chief.replay(dataset.store, question))
            if (method, url.path) == ('POST', '/api/wording'):
                return self.json(ai.wording(chief.present(dataset.store, question)['card']))
            return self.json({'error': 'not found'}, 404)

        def do_GET(self):
            self.route('GET')

        def do_POST(self):
            self.route('POST')

        def log_message(self, *args):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    # On Windows, address reuse would let a second copy silently share the port.
    allow_reuse_address = sys.platform != 'win32'


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('folder', nargs='?', type=Path)
    cli.add_argument('--port', type=int, default=8000)
    args = cli.parse_args()
    if args.folder and not (args.folder / 'questions.jsonl').is_file():
        cli.error('no questions.jsonl in %s' % args.folder)
    datasets = load_datasets(args.folder)
    if not datasets:
        cli.error('no data folder found')
    try:
        server = Server(('127.0.0.1', args.port), make_handler(datasets))
    except OSError:
        cli.error('port %d is busy. Try: python app.py --port %d' % (args.port, args.port + 1))
    print('Open http://localhost:%d  (Ctrl+C to stop). Preview mode: nothing is sent.' % args.port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
