"""Serveur HTTP local de l'Observatoire MUSE 0.23 (transport uniquement).

Usage :
    python3 -m app.server [--demo] [--data-dir DIR]
                          [--host 127.0.0.1] [--port 8765]

Sécurité (outil local mono-utilisateur) :
- écoute loopback uniquement (toute autre adresse est refusée au démarrage) ;
- en-têtes Host et Origin vérifiés : loopback seulement, rejet propre en 403 ;
- fichiers statiques en liste blanche stricte : /, /index.html, /app.js,
  /styles.css — aucun .bak, aucun path traversal possible ;
- corps POST limité à 64 Ko (413 au-delà), JSON objet obligatoire ;
- timeouts socket, en-têtes CSP/nosniff, aucune stacktrace au client ;
- SIGINT/SIGTERM ferment proprement runtimes, registry et serveur.

Le répertoire de données par défaut est ``<projet>/data`` (relatif au projet,
jamais dans le code livré : il est créé au premier lancement et ne doit pas
être versionné/livré).
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.api import AppContext, handle

MAX_BODY_BYTES = 64 * 1024
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

# Liste blanche stricte : chemin URL -> (fichier, type MIME).
STATIC_WHITELIST = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}

_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}


def _hostname_of(authority: str) -> str:
    """Extrait le hostname d'un en-tête Host ou d'une Origin, sans le port."""
    authority = authority.strip()
    if "://" in authority:
        authority = authority.split("://", 1)[1]
    authority = authority.split("/", 1)[0]
    if authority.startswith("["):  # IPv6 littéral [::1]:8765
        end = authority.find("]")
        return authority[1:end].lower() if end > 0 else ""
    return authority.split(":", 1)[0].lower()


class ObservatoryHandler(BaseHTTPRequestHandler):
    server_version = "MUSE-Observatory/0.23"
    protocol_version = "HTTP/1.1"
    timeout = 15  # timeout socket (lecture de la requête)

    # -- utilitaires ----------------------------------------------------
    @property
    def ctx(self) -> AppContext:
        return self.server.app_context  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args) -> None:  # journal concis, sans corps
        sys.stderr.write("[observatoire] %s\n" % (fmt % args))

    def handle(self) -> None:
        # Sur mobile, Safari ferme ou réinitialise souvent une connexion
        # (arrière-plan iOS, rechargement) avant même la lecture de la
        # requête : ce n'est pas une erreur de la machine, pas de traceback.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    def _send(self, status: int, payload: bytes, content_type: str,
              extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        for key, value in _SECURITY_HEADERS.items():
            self.send_header(key, value)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                # Le navigateur a fermé la connexion (fréquent sur mobile) :
                # ce n'est pas une erreur de la machine.
                self.close_connection = True

    def _send_json(self, status: int, data: dict,
                   extra: dict | None = None) -> None:
        payload = json.dumps(data, ensure_ascii=False,
                             allow_nan=False).encode("utf-8")
        self._send(status, payload, "application/json; charset=utf-8", extra)

    def _send_error(self, status: int, code: str, message: str,
                    extra: dict | None = None) -> None:
        self.close_connection = True
        self._send_json(status, {"error": {"code": code, "message": message}},
                        extra)

    def _check_host_origin(self) -> bool:
        host = self.headers.get("Host", "")
        if _hostname_of(host) not in LOOPBACK_HOSTS:
            self._send_error(403, "forbidden_host",
                             "En-tête Host non loopback refusé.")
            return False
        origin = self.headers.get("Origin")
        if origin and _hostname_of(origin) not in LOOPBACK_HOSTS:
            self._send_error(403, "forbidden_origin",
                             "Origine non loopback refusée.")
            return False
        return True

    # -- routage ---------------------------------------------------------
    def _dispatch(self) -> None:
        if not self._check_host_origin():
            return
        split = urlsplit(self.path)
        path = split.path
        # Aucune normalisation complaisante : %2e%2e, //, .bak etc. ne
        # correspondent simplement à rien dans la liste blanche ni l'API.
        if path in STATIC_WHITELIST:
            if self.command not in ("GET", "HEAD"):
                self._send_error(405, "method_not_allowed",
                                 "Méthode non autorisée.",
                                 {"Allow": "GET, HEAD"})
                return
            filename, content_type = STATIC_WHITELIST[path]
            try:
                payload = (STATIC_DIR / filename).read_bytes()
            except OSError:
                self._send_error(500, "static_unavailable",
                                 f"Fichier statique absent : {filename}")
                return
            self._send(200, payload, content_type)
            return

        if path == "/api/visual/stream":
            if self.command != "GET":
                self._send_error(405, "method_not_allowed",
                                 "Méthode non autorisée.",
                                 {"Allow": "GET"})
                return
            self._send_stream()
            return

        if path == "/api" or path.startswith("/api/"):
            if self.command not in ("GET", "POST"):
                self._send_error(405, "method_not_allowed",
                                 "Méthode non autorisée.",
                                 {"Allow": "GET, POST"})
                return
            body = None
            if self.command == "POST":
                body = self._read_json_body()
                if body is _BODY_ERROR:
                    return
            query = {k: v[0] for k, v in parse_qs(split.query).items()}
            status, data = handle(self.command, path, query, body, self.ctx)
            self._send_json(status, data)
            return

        self._send_error(404, "not_found", f"Chemin inconnu : {path}")

    def _send_stream(self) -> None:
        """Flux SSE plateforme : diffs réels, heartbeat, lecture seule.

        Thread dédié (ThreadingHTTPServer) : le flux ne bloque ni
        l'API ni les appels modèle. Déconnexion mobile absorbée ;
        EventSource reconnecte tout seul côté navigateur.
        """
        from app.visual import stream_events
        self.close_connection = True
        try:
            self.connection.settimeout(60)
        except OSError:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            for item in stream_events(self.ctx.registry,
                                      self.ctx.data_dir):
                payload = ("event: " + item["event"] + "\n"
                           "data: " + json.dumps(
                               item["data"], ensure_ascii=False,
                               allow_nan=False, default=str)
                           + "\n\n").encode("utf-8")
                self.wfile.write(payload)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, TimeoutError,
                OSError):
            self.close_connection = True

    def _read_json_body(self):
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            return {}
        try:
            length = int(raw_length)
        except ValueError:
            self._send_error(400, "validation_error",
                             "Content-Length invalide.")
            return _BODY_ERROR
        if length < 0:
            self._send_error(400, "validation_error",
                             "Content-Length invalide.")
            return _BODY_ERROR
        if length > MAX_BODY_BYTES:
            self._send_error(413, "payload_too_large",
                             f"Corps trop gros : maximum {MAX_BODY_BYTES} octets.")
            return _BODY_ERROR
        if length == 0:
            return {}
        content_type = (self.headers.get("Content-Type") or "").lower()
        if "application/json" not in content_type:
            self._send_error(400, "validation_error",
                             "Content-Type application/json requis.")
            return _BODY_ERROR
        try:
            raw = self.rfile.read(length)
        except OSError:
            self._send_error(400, "validation_error", "Corps illisible.")
            return _BODY_ERROR
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_error(400, "validation_error", "JSON invalide.")
            return _BODY_ERROR
        if not isinstance(parsed, dict):
            self._send_error(400, "validation_error",
                             "Le corps JSON doit être un objet.")
            return _BODY_ERROR
        return parsed

    do_GET = _dispatch
    do_POST = _dispatch
    do_HEAD = _dispatch
    do_PUT = _dispatch
    do_PATCH = _dispatch
    do_DELETE = _dispatch
    do_OPTIONS = _dispatch


class _BodyError:
    pass


_BODY_ERROR = _BodyError()


class ObservatoryServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, context: AppContext):
        self.app_context = context
        super().__init__(address, ObservatoryHandler)


def make_server(host: str = "127.0.0.1", port: int = 8765,
                data_dir: str | Path = DEFAULT_DATA_DIR,
                ) -> tuple[ObservatoryServer, AppContext]:
    """Crée le serveur (sans le lancer). Port 0 = éphémère, pour les tests."""
    if host not in LOOPBACK_HOSTS:
        raise ValueError(
            f"Adresse d'écoute refusée : {host!r}. "
            "L'Observatoire n'écoute qu'en loopback (127.0.0.1, localhost, ::1)."
        )
    context = AppContext(data_dir)
    server = ObservatoryServer((host, port), context)
    return server, context


def _seed_demo(data_dir: Path) -> str:
    """Import paresseux du chantier scripts/ ; message clair si absent."""
    try:
        from scripts.seed_demo import seed_demo
    except Exception as exc:
        raise SystemExit(
            "Mode --demo indisponible : scripts.seed_demo est absent ou "
            f"illisible ({type(exc).__name__}: {exc}). "
            "Lancez sans --demo, ou attendez la livraison du chantier scripts/."
        ) from exc
    return seed_demo(data_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m app.server",
        description="Observatoire MUSE 0.23 — serveur local (loopback).",
    )
    parser.add_argument("--demo", action="store_true",
                        help="amorce l'instance de démonstration étiquetée DÉMO")
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR),
                        help="répertoire de données (défaut : <projet>/data)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="adresse loopback d'écoute (défaut : 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765,
                        help="port d'écoute (défaut : 8765)")
    args = parser.parse_args(argv)

    if not (0 <= args.port <= 65535):
        parser.error("--port doit être entre 0 et 65535")
    data_dir = Path(args.data_dir).expanduser()
    if not data_dir.is_absolute():
        data_dir = (Path.cwd() / data_dir).resolve()

    if args.demo:
        demo_id = _seed_demo(data_dir)
        print(f"Instance de démonstration prête : {demo_id}")

    try:
        server, context = make_server(args.host, args.port, data_dir)
    except ValueError as exc:
        parser.error(str(exc))
        return 2  # inatteignable, parser.error lève SystemExit

    host, port = server.server_address[0], server.server_address[1]
    print(f"Observatoire MUSE 0.23 : http://{host}:{port}/  "
          f"(données : {data_dir})")
    print("Ctrl+C pour arrêter proprement.")

    def _shutdown(signum, frame):  # noqa: ARG001 - signature signal
        # shutdown() doit être appelé depuis un autre thread que serve_forever.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        context.close()       # runtimes + registry, checkpoint WAL
        server.server_close()
        print("Observatoire arrêté proprement.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
