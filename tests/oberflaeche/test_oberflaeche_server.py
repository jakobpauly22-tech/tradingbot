"""Server und Sicherheit der neuen Oberfläche (Jakob 23.12.2026, Schritt 2)."""
import re
import socket
from pathlib import Path

import pytest

from hilfen import Client
from tradingbot.oberflaeche import server as sv

WEB = Path(sv.__file__).with_name("web")


@pytest.fixture
def s():
    gerufen = []
    x = sv.Server(lambda: (3, b'{"a": 1}'), lambda n, i: gerufen.append((n, i)) or {"ok": True})
    x.gerufen = gerufen
    yield x
    x.schliessen()


@pytest.fixture
def c(s):
    c = Client(s.neue_adresse())
    assert c.anmelden()[0] == 303 and c.daten() == {"a": 1}
    return c


def test_nur_eigener_rechner(s):
    assert s._http.server_address[0] == "127.0.0.1"
    assert not s._http.allow_reuse_address


def test_einmal_schluessel_gilt_genau_einmal_und_steht_danach_nirgends(s):
    c = Client(s.neue_adresse())
    schluessel = c.start.split("k=")[1]
    status, kopf = c.anmelden()
    assert status == 303 and kopf["Location"] == "/" and schluessel not in str(kopf)
    assert "HttpOnly" in kopf["Set-Cookie"] and "SameSite=Strict" in kopf["Set-Cookie"]
    assert Client(f"http://{c.host}{c.start}").anmelden()[0] == 403
    for pfad in ("/", "/seite.js", "/stil.css", "/daten"):
        status, kopf, inhalt = c.roh("GET", pfad)
        assert status == 200 and schluessel.encode() not in inhalt and schluessel not in str(kopf)


def test_schluessel_verfaellt_und_neue_adresse_beendet_die_alte_sitzung(s, c, monkeypatch):
    neu = Client(s.neue_adresse())
    assert c.daten() == 403 and c.auftrag("x") == 403
    monkeypatch.setattr(sv, "SCHLUESSEL_S", -1.0)
    assert neu.anmelden()[0] == 403


def test_ohne_sitzung_gibt_es_nichts(s):
    c = Client(s.neue_adresse())
    assert [c.roh("GET", p)[0] for p in ("/", "/seite.js", "/daten", "/start", "/start?k=falsch", "/start?k=%C3%A4")] == [403] * 6
    c.cookie = f"sitzung{s.port}=falsch"
    assert c.daten() == 403


@pytest.mark.parametrize("kopf", [{"Host": "boese.example"}, {"Host": "localhost:1"}, {"Origin": "http://boese.example"}, {"Origin": "null"},
                                  {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}])
def test_fremde_herkunft_wird_abgewiesen(s, c, kopf):
    assert c.roh("GET", "/daten", kopf)[0] == 403
    assert c.roh("POST", "/auftrag", kopf, b'{"auftrag": "senden"}')[0] == 403 and s.gerufen == []


def test_ablehnung_kommt_immer_an(s, c):
    """Ohne Lesen der Anfrage brach Windows die Verbindung gelegentlich ab (23.12.2026)."""
    gross = b"x" * (sv.MAX_BYTES - 1)
    assert {c.roh("POST", "/auftrag", {"X-Siegel": "falsch"}, gross)[0] for _ in range(60)} == {403} and s.gerufen == []


def test_auftrag_nur_per_post_mit_siegel_herkunft_und_json(s, c):
    gut = b'{"auftrag": "senden", "inhalt": {}}'
    assert c.roh("GET", "/auftrag")[0] == 404 and c.roh("GET", "/auftrag?auftrag=senden")[0] == 404
    assert c.roh("POST", "/auftrag", {"X-Siegel": "falsch"}, gut)[0] == 403
    assert c.roh("POST", "/auftrag", {}, gut, ohne=("Origin",))[0] == 403
    assert c.roh("POST", "/auftrag", {"Content-Type": "text/plain"}, gut)[0] == 400
    assert c.roh("PUT", "/auftrag", {}, gut)[0] == 405
    for schlecht in (b"[]", b"{", b'{"auftrag": 1}', b'{"auftrag": "x", "inhalt": [1]}', b"\xff"):
        assert c.roh("POST", "/auftrag", {}, schlecht)[0] == 400
    assert c.roh("POST", "/auftrag", {"Content-Length": str(sv.MAX_BYTES + 1)})[0] == 413
    assert s.gerufen == []
    assert c.auftrag("senden") == {"ok": True} and s.gerufen == [("senden", {})]


def test_zweites_fenster_wird_abgewiesen_und_f5_nicht(s, c):
    zweites = Client(f"http://{c.host}{c.start}", kennung="ein-anderes-fenster-1")
    zweites.cookie, zweites.siegel = c.cookie, c.siegel
    assert zweites.daten() == 409 and zweites.auftrag("senden") == 409 and s.gerufen == []
    assert c.roh("GET", "/")[0] == 200 and c.daten() == {"a": 1}                       # F5: Seite neu, gleiche Kennung


def test_unveraenderter_stand_ohne_inhalt(c):
    assert c.roh("GET", "/daten", {"X-Stand": "3"})[0] == 204


def test_strenge_koepfe_auf_jeder_antwort(c):
    for methode, pfad in (("GET", "/"), ("GET", "/daten"), ("GET", "/gibtesnicht"), ("POST", "/auftrag"), ("DELETE", "/")):
        _, kopf, _ = c.roh(methode, pfad)
        csp = kopf["Content-Security-Policy"]
        assert "default-src 'none'" in csp and "unsafe" not in csp and "http" not in csp
        assert kopf["Cache-Control"] == "no-store" and kopf["Referrer-Policy"] == "no-referrer" and "Python" not in str(kopf)


def test_fehlertexte_ohne_pfad_und_wortlaut(s, c):
    s.daten_fn = lambda: 1 / 0
    status, _, inhalt = c.roh("GET", "/daten")
    assert status == 500 and inhalt.decode() == sv.TEXTE[500]
    v = socket.create_connection(("127.0.0.1", s.port), timeout=5)
    v.sendall(b"GET /geheim<script> HTTP/9.9\r\n\r\n")
    assert b"geheim" not in v.recv(4000)
    v.close()


def test_seite_laedt_nichts_fremdes_und_setzt_nie_html():
    html, js, css = ((WEB / n).read_text(encoding="utf-8") for n in ("index.html", "seite.js", "stil.css"))
    assert not re.search(r"https?:|//[a-z]", html) and "url(" not in css and "@import" not in css
    assert re.findall(r"https?://[^\"]*", js) == ["http://www.w3.org/2000/svg"]
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\b|new Function|DOMParser|setAttribute\(\"on", js)
    assert not re.search(r"<style|style=|<script(?! src)|\son\w+=", html)
