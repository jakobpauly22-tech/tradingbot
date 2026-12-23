"""Lokaler Webserver der neuen Oberfläche (Jakob 23.12.2026, docs/OBERFLAECHE.md, Abschnitt Sicherheit). Nur Standardbibliothek.

- Hört nur auf 127.0.0.1, freier Port, nicht mit anderen Programmen teilbar.
- `neue_adresse()` gibt eine Adresse mit Einmal-Schlüssel. Der erste Aufruf tauscht ihn gegen eine Sitzung (Cookie, HttpOnly,
  SameSite=Strict) und leitet auf „/“ um; danach ist er wertlos. Jede neue Adresse beendet die alte Sitzung.
- Jede Anfrage: Host-Kopf und Herkunft geprüft. Aufträge nur per POST mit Origin, JSON und Siegel.
- Eine Sitzung gehört einem Fenster (`X-Fenster`, liegt im sessionStorage und übersteht F5); ein zweites wird abgewiesen.
- Der Server kennt weder Journal noch Broker: Er gibt fertige Bytes aus (`daten_fn`) und reicht Aufträge weiter (`auftrag_fn`).
- Nichts wird protokolliert; Fehlertexte sind fest und enthalten weder Pfad noch Schlüssel."""
from __future__ import annotations

import hmac
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

WEB = Path(__file__).with_name("web")
DATEIEN = {"/": ("index.html", "text/html; charset=utf-8"), "/stil.css": ("stil.css", "text/css; charset=utf-8"),
           "/seite.js": ("seite.js", "text/javascript; charset=utf-8")}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
       "frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types 'none'")
KOPF = {"Content-Security-Policy": CSP, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY", "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()"}
MAX_BYTES = 64 * 1024
SCHLUESSEL_S = 60.0                                        # so lange gilt ein Einmal-Schlüssel
TEXTE = {400: "Anfrage nicht verstanden.", 403: "Kein Zugriff. Bitte das Programm neu öffnen.", 404: "Nicht gefunden.",
         405: "Nicht erlaubt.", 409: "Die Seite ist schon in einem anderen Fenster offen.", 413: "Anfrage zu groß.", 500: "Fehler im Programm."}


class _Http(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False                            # unter Windows könnte sonst ein anderes Programm den Port mitbenutzen

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):       # abgebrochene Verbindungen: still
        pass


class Server:
    def __init__(self, daten_fn, auftrag_fn):
        """`daten_fn() -> (stand, bytes)`; `auftrag_fn(name, inhalt) -> dict`. Beide laufen in Server-Threads."""
        self.daten_fn, self.auftrag_fn = daten_fn, auftrag_fn
        self._sperre = threading.Lock()
        self._schluessel: tuple[str, float] | None = None
        self._sitzung = self._siegel = self._fenster = None
        self.letzter_kontakt: float | None = None          # monotone Zeit der letzten gültigen Datenabfrage dieser Sitzung
        self._http = _Http(("127.0.0.1", 0), _handler(self))
        self.port = self._http.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.1}, name="Oberfläche", daemon=True)
        self._thread.start()

    def neue_adresse(self) -> str:
        with self._sperre:
            self._schluessel = (secrets.token_urlsafe(32), time.monotonic())
            self._sitzung = self._siegel = self._fenster = self.letzter_kontakt = None
            return f"http://{self.host}/start?k={self._schluessel[0]}"

    def schliessen(self) -> None:
        self._http.shutdown()
        self._http.server_close()

    # --- Prüfungen (Server-Threads) ---------------------------------------------------------------------------------------
    def einloesen(self, schluessel: str) -> str | None:
        with self._sperre:
            s = self._schluessel
            if s is None or not hmac.compare_digest(s[0].encode(), schluessel.encode()):
                return None
            self._schluessel = None
            if time.monotonic() - s[1] > SCHLUESSEL_S:
                return None
            self._sitzung, self._siegel = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            return self._sitzung

    def sitzung_ok(self, wert: str) -> bool:
        with self._sperre:
            return self._sitzung is not None and hmac.compare_digest(self._sitzung.encode(), wert.encode())

    def siegel_ok(self, wert: str) -> bool:
        with self._sperre:
            return self._siegel is not None and hmac.compare_digest(self._siegel.encode(), wert.encode())

    def fenster_ok(self, kennung: str) -> bool:
        """Das erste Fenster einer Sitzung bleibt das einzige."""
        if not 16 <= len(kennung) <= 100:
            return False
        with self._sperre:
            if self._fenster is None:
                self._fenster = kennung
            return hmac.compare_digest(self._fenster.encode(), kennung.encode())

    def kontakt(self) -> str:
        with self._sperre:
            self.letzter_kontakt = time.monotonic()
            return self._siegel or ""


def _handler(server: Server):
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "lokal", ""
        timeout = 15

        def log_message(self, *a):
            pass

        def send_error(self, code, message=None, explain=None):      # auch die eingebauten Fehler ohne Wortlaut der Anfrage
            self._antwort(code if code in TEXTE else 405 if code == 501 else 400)

        def _antwort(self, code: int, inhalt: bytes | None = None, art: str = "text/plain; charset=utf-8", **kopf):
            self._rest_lesen()
            inhalt = TEXTE.get(code, "").encode("utf-8") if inhalt is None else inhalt
            self.send_response(code)
            for n, w in {**KOPF, "Content-Type": art, "Content-Length": str(len(inhalt)), **{k.replace("_", "-"): w for k, w in kopf.items()}}.items():
                self.send_header(n, w)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(inhalt)
            self.close_connection = True

        def _rest_lesen(self) -> bytes:
            """Inhalt der Anfrage, höchstens einmal und höchstens MAX_BYTES. Auch vor einer Ablehnung: Ungelesene Daten ließen Windows
            die Verbindung hart abbrechen, und die Ablehnung käme nicht an."""
            laenge = str((getattr(self, "headers", None) or {}).get("Content-Length") or "")
            if getattr(self, "_gelesen", False) or not (laenge.isascii() and laenge.isdigit()) or int(laenge) > MAX_BYTES:
                return b""
            self._gelesen = True
            return self.rfile.read(int(laenge))

        def _kopf(self, name: str) -> str:
            return str(self.headers.get(name) or "").encode("ascii", "replace").decode()

        def _cookie(self) -> str:
            name = f"sitzung{server.port}="
            return next((t.strip()[len(name):] for t in self._kopf("Cookie").split(";") if t.strip().startswith(name)), "")

        def _herkunft_ok(self, *, auftrag: bool) -> bool:
            if self.headers.get_all("Host") != [server.host]:
                return False
            origin, seite = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site")
            if (auftrag or origin is not None) and origin != f"http://{server.host}":
                return False
            return seite in (None, "same-origin") or (seite == "none" and not auftrag)

        def _sicher(self, f):
            try:
                f()
            except (ConnectionError, TimeoutError):
                pass
            except Exception:  # noqa: BLE001 – kein Wortlaut nach außen
                try:
                    self._antwort(500)
                except OSError:
                    pass

        def do_GET(self):
            self._sicher(self._get)

        def do_POST(self):
            self._sicher(self._post)

        def _get(self):
            teil = urlsplit(self.path)
            if not self._herkunft_ok(auftrag=False):
                return self._antwort(403)
            if teil.path == "/start":
                sitzung = server.einloesen((parse_qs(teil.query).get("k") or [""])[0])
                if sitzung is None:
                    return self._antwort(403)
                return self._antwort(303, b"", Location="/", Set_Cookie=f"sitzung{server.port}={sitzung}; HttpOnly; SameSite=Strict; Path=/")
            if not server.sitzung_ok(self._cookie()):
                return self._antwort(403)
            if teil.path in DATEIEN:
                name, art = DATEIEN[teil.path]
                return self._antwort(200, (WEB / name).read_bytes(), art)
            if teil.path == "/daten":
                if not server.fenster_ok(self._kopf("X-Fenster")):
                    return self._antwort(409)
                siegel = server.kontakt()
                stand, inhalt = server.daten_fn()
                if self._kopf("X-Stand") == str(stand):
                    return self._antwort(204, b"", X_Siegel=siegel)
                return self._antwort(200, inhalt, "application/json; charset=utf-8", X_Siegel=siegel, X_Stand=str(stand))
            return self._antwort(404)

        def _post(self):
            if not self._herkunft_ok(auftrag=True) or not server.sitzung_ok(self._cookie()) or not server.siegel_ok(self._kopf("X-Siegel")):
                return self._antwort(403)
            if not server.fenster_ok(self._kopf("X-Fenster")):
                return self._antwort(409)
            if urlsplit(self.path).path != "/auftrag":
                return self._antwort(404)
            laenge = self._kopf("Content-Length")
            if self._kopf("Content-Type").split(";")[0].strip() != "application/json" or not laenge.isdigit():
                return self._antwort(400)
            if int(laenge) > MAX_BYTES:
                return self._antwort(413)
            try:
                x = json.loads(self._rest_lesen().decode("utf-8"))
                name, inhalt = x["auftrag"], x.get("inhalt") or {}
                if not isinstance(name, str) or not isinstance(inhalt, dict):
                    raise ValueError
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                return self._antwort(400)
            self._antwort(200, json.dumps(server.auftrag_fn(name, inhalt), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
    return Handler
