"""Ein Client, der sich wie die Seite verhält, und ein Fenster ohne Edge."""
import http.client
import json
import threading
import time

KENNUNG = "fenster-0123456789abcdef"


class Client:
    def __init__(self, adresse: str, kennung: str = KENNUNG):
        self.host = adresse.split("/")[2]
        self.start, self.kennung, self.cookie, self.siegel = adresse[adresse.index("/start"):], kennung, "", ""

    def roh(self, methode, pfad, kopf=None, body=None, *, ohne=()):
        k = {"Host": self.host, "Cookie": self.cookie, "X-Fenster": self.kennung, "Sec-Fetch-Site": "same-origin"}
        if methode == "POST":
            k |= {"Origin": f"http://{self.host}", "Content-Type": "application/json", "X-Siegel": self.siegel}
        k |= kopf or {}
        v = http.client.HTTPConnection("127.0.0.1", int(self.host.split(":")[1]), timeout=10)
        try:
            v.putrequest(methode, pfad, skip_host=True, skip_accept_encoding=True)
            for n, w in k.items():
                if n not in ohne:
                    v.putheader(n, w)
            if body is not None:
                v.putheader("Content-Length", str(len(body)))
            v.endheaders(body)
            r = v.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            v.close()

    def anmelden(self):
        status, kopf, _ = self.roh("GET", self.start, {"Sec-Fetch-Site": "none"}, ohne=("Cookie", "X-Fenster"))
        if status == 303:
            self.cookie = kopf["Set-Cookie"].split(";")[0]
        return status, kopf

    def daten(self):
        status, kopf, inhalt = self.roh("GET", "/daten")
        self.siegel = kopf.get("X-Siegel", self.siegel)
        return json.loads(inhalt) if status == 200 else status

    def auftrag(self, name, **inhalt):
        status, _, x = self.roh("POST", "/auftrag", body=json.dumps({"auftrag": name, "inhalt": inhalt}).encode())
        return json.loads(x) if status == 200 else status


class Fenster:
    """Statt Edge: merkt sich die Adresse; `zu()` entspricht dem Schließen."""
    alle: list = []

    def __init__(self, adresse):
        self.adresse, self.offen = adresse, True
        Fenster.alle.append(self)

    def lebt(self):
        return self.offen

    def zu(self):
        self.offen = False

    schliessen = zu


def warten(bedingung, sekunden=8.0):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if (x := bedingung()):
            return x
        time.sleep(0.02)
    raise AssertionError("Zeit abgelaufen")


def als_seite(steuerung, spiel):
    """`laufen()` im Hauptthread (Journal), das Spiel der Seite daneben. Gibt (Ergebnis von laufen, Ergebnis des Spiels) zurück."""
    aus = {}

    def lauf():
        try:
            aus["x"] = spiel()
        except BaseException as f:  # noqa: BLE001 – im Hauptthread erneut werfen
            aus["f"] = f
        finally:
            steuerung._ende = True
    t = threading.Thread(target=lauf, daemon=True)
    t.start()
    ergebnis = steuerung.laufen()
    t.join(10)
    if "f" in aus:
        raise aus["f"]
    return ergebnis, aus.get("x")
