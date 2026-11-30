"""Visar antal köp i Stripe och hur mejlutskicken gått i Brevo. Skriver aldrig ut mejl, namn eller nummer (loggen är öppen)."""
import base64, json, os, time, urllib.request
from collections import Counter


def hamta(url, rubriker):
    with urllib.request.urlopen(urllib.request.Request(url, headers=rubriker), timeout=60) as r:
        return json.load(r)


def stripe(vag):
    nyckel = os.environ["STRIPE_KEY"].strip()
    return hamta("https://api.stripe.com/v1/" + vag, {"Authorization": "Basic " + base64.b64encode((nyckel + ":").encode()).decode()})


sedan = int(time.time()) - 14 * 86400
kop, startade, belopp, efter = Counter(), 0, 0, ""
while True:
    d = stripe(f"checkout/sessions?limit=100&created[gte]={sedan}" + (f"&starting_after={efter}" if efter else ""))
    for s in d["data"]:
        startade += 1
        if s.get("status") == "complete" and s.get("payment_status") in ("paid", "no_payment_required"):
            kop[(s.get("metadata") or {}).get("plan", "?")] += 1
            belopp += s.get("amount_total") or 0
    if not d.get("has_more"):
        break
    efter = d["data"][-1]["id"]
print(f"Kassor öppnade senaste 14 dagarna: {startade}")
print(f"Betalda köp: {sum(kop.values())} {dict(kop)}  Summa: {belopp / 100:.0f} kr")
d = stripe("subscriptions?status=active&limit=100")
print(f"Aktiva månadsprenumerationer: {len(d['data'])}")

d = hamta("https://api.brevo.com/v3/emailCampaigns?limit=5&sort=desc&statistics=globalStats",
          {"api-key": os.environ["BREVO_KEY"], "Accept": "application/json"})
for k in d.get("campaigns", []):
    g = ((k.get("statistics") or {}).get("globalStats") or {})
    print(f"Mejl {k.get('name')!r} ({k.get('status')}): levererade {g.get('delivered')}, öppnade {g.get('uniqueViews')}, klick {g.get('uniqueClicks')}, studsar {(g.get('hardBounces') or 0) + (g.get('softBounces') or 0)}, avregistrerade {g.get('unsubscriptions')}")
