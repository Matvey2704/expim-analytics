"""Local demo server. No third-party dependencies required."""
import argparse
import json
import logging
import sqlite3
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from app.db import DEFAULT_DB, ROOT, connect, initialize
from app.domain import ValidationError, add_operation
from app.report import report


class Handler(SimpleHTTPRequestHandler):
    database = DEFAULT_DB

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / 'static'), **kwargs)

    def json_response(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != '/api/report':
            if url.path.startswith('/api/'):
                return self.json_response(404, {'error': 'Маршрут не найден.'})
            return super().do_GET()
        query = parse_qs(url.query)
        db = connect(self.database)
        try:
            db.execute('BEGIN')
            self.json_response(200, report(db, query.get('start', ['2026-12-01'])[0], query.get('end', ['2026-12-31'])[0]))
        except ValidationError as exc:
            self.json_response(400, {'error': str(exc)})
        except Exception:
            logging.exception('Report failed')
            self.json_response(500, {'error': 'Не удалось построить отчёт. Повторите запрос.'})
        finally:
            db.close()

    def do_POST(self):
        kind = urlsplit(self.path).path.removeprefix('/api/')
        if kind not in ('receipts', 'sales'):
            return self.json_response(404, {'error': 'Маршрут не найден.'})
        db = connect(self.database)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16384:
                raise ValidationError('Некорректный размер запроса.')
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValidationError('Ожидается объект с данными операции.')
            add_operation(db, kind, payload)
            self.json_response(201, {'ok': True})
        except (ValidationError, json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            self.json_response(400, {'error': str(exc) if isinstance(exc, ValidationError) else 'Проверьте формат запроса.'})
        except sqlite3.OperationalError:
            self.json_response(503, {'error': 'База данных занята. Повторите попытку.'})
        except Exception:
            logging.exception('Write failed')
            self.json_response(500, {'error': 'Не удалось сохранить операцию. Повторите попытку.'})
        finally:
            db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='EXPIM local prototype')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', default=str(DEFAULT_DB))
    args = parser.parse_args()
    Handler.database = args.db
    connection = connect(args.db)
    initialize(connection)
    connection.close()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'EXPIM → http://127.0.0.1:{args.port}', flush=True)
    server.serve_forever()
