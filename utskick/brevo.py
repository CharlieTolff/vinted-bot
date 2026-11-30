"""Utskick till väntelistan via Brevo. Skriver aldrig ut mejladresser eller nummer (loggen är öppen)."""
import json, os, sys, urllib.request, urllib.error

API = "https://api.brevo.com/v3"
MAPP = os.path.dirname(__file__)


def anrop(metod, vag, data=None):
    req = urllib.request.Request(API + vag, method=metod, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"api-key": os.environ["BREVO_KEY"], "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode()
            return r.status, (json.loads(text) if text else {})
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            svar = json.loads(text)
        except ValueError:
            svar = {}
        return e.code, {"code": svar.get("code"), "message": svar.get("message")}


def antal_med_sms(lista):
    med, alla, offset = 0, 0, 0
    while True:
        s, d = anrop("GET", f"/contacts/lists/{lista}/contacts?limit=500&offset={offset}")
        if s != 200:
            print("Kunde inte läsa kontakterna:", s, d)
            return None, None
        kontakter = d.get("contacts", [])
        for k in kontakter:
            alla += 1
            if (k.get("attributes") or {}).get("SMS") and not k.get("smsBlacklisted"):
                med += 1
        if len(kontakter) < 500:
            return alla, med
        offset += 500


def kolla():
    s, d = anrop("GET", "/account")
    if s == 200:
        for p in d.get("plan", []):
            print("Plan:", p.get("type"), "krediter:", p.get("credits"), p.get("creditsType"))
    s, d = anrop("GET", "/contacts/lists?limit=50")
    for l in d.get("lists", []):
        alla, med = antal_med_sms(l["id"])
        print(f"Lista {l['id']}: {l['name']!r}, {l.get('uniqueSubscribers', l.get('totalSubscribers'))} kontakter, {med} med mobilnummer")
    s, d = anrop("GET", "/senders")
    print("Avsändare:", [(x.get("name"), x.get("active")) for x in d.get("senders", [])])


def skicka(lista, vad="bada"):
    if not lista.isdigit():
        sys.exit("Ange listans id.")
    lista = int(lista)
    mejl = json.load(open(os.path.join(MAPP, "mejl.json"), encoding="utf-8"))
    html = open(os.path.join(MAPP, "mejl.html"), encoding="utf-8").read()
    sms = json.load(open(os.path.join(MAPP, "sms.json"), encoding="utf-8"))
    if vad in ("bada", "mejl"):
        s, d = anrop("POST", "/emailCampaigns", {
            "name": mejl["namn"], "subject": mejl["amne"], "previewText": mejl.get("forhand", ""),
            "sender": mejl["avsandare"], "replyTo": mejl["avsandare"]["email"],
            "htmlContent": html, "recipients": {"listIds": [lista]}, "inlineImageActivation": False,
        })
        print("Mejlkampanj skapad:", s, d.get("id", d))
        if s == 201:
            s2, d2 = anrop("POST", f"/emailCampaigns/{d['id']}/sendNow")
            print("Mejlet skickas:", s2, d2 or "ok")
    if vad in ("bada", "sms"):
        s, d = anrop("POST", "/smsCampaigns", {
            "name": sms["namn"], "sender": sms["avsandare"], "content": sms["text"],
            "recipients": {"listIds": [lista]}, "unicodeEnabled": False,
        })
        print("Sms-kampanj skapad:", s, d.get("id", d))
        if s == 201:
            s2, d2 = anrop("POST", f"/smsCampaigns/{d['id']}/sendNow")
            print("Sms:et skickas:", s2, d2 or "ok")


if __name__ == "__main__":
    {"kolla": lambda: kolla(), "skicka": lambda: skicka(sys.argv[2] if len(sys.argv) > 2 else "", sys.argv[3] if len(sys.argv) > 3 else "bada")}[sys.argv[1]]()
