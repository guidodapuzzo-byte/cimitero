# pulisci_appendice.py - pulisce APPENDICE.md attuale
# V6: TOGLIE SOLO I MORTI CERTI. Timeout, 403, 429, 5xx e altri errori
# di rete NON sono una morte: l'indirizzo resta in appendice.
# Motivo (verifica 28 dicembre 2026): in una settimana erano usciti 140
# indirizzi, ricontrollati uno a uno 138 erano vivi, 0 morti certi,
# 2 incerti (timeout). Il criterio precedente dichiarava morto anche
# chi non rispondeva una volta sola, e la pulizia quotidiana da
# GitHub Actions, senza pause tra le richieste, si faceva bloccare
# dalle piattaforme (429/403/timeout) scambiando il blocco per morte.
#
# Regole V6:
# - MORTO CERTO (tolto): HTTP 404/410, redirect wordpress.com/typo,
#   frasi di piattaforma inequivocabili su pagina corta, supereva
#   wildcard, duplicati.
# - MORTO CERTO anche: DNS inesistente (NXDOMAIN), come nel cancello
#   di ingresso: un esistente che perde il DNS non resta incerto per sempre.
# - INCERTO (tenuto): timeout, errori di rete, 401/403/429, 5xx,
#   qualsiasi status diverso da 200/404/410. Un retry dopo pausa.
# - Pausa tra le richieste per non farsi bloccare.
# - Frasi generiche ("does not exist", "couldn't find", "in vendita"
#   ecc.) tolte dalla lista: possono stare nel contenuto di un blog
#   vivo. Restano solo le frasi che una piattaforma scrive quando
#   il blog non c'e' piu', e solo se la pagina e' corta.

import requests, os, socket, time

APPENDICE = "APPENDICE.md"
PAUSA = 0.7          # secondi tra una richiesta e l'altra
TIMEOUT = 15
UA = "Mozilla/5.0 (compatible; STILL-RESPONDING-archivio/1.0; +https://github.com/guidodapuzzo-byte/cimitero)"

# Solo frasi di piattaforma, inequivocabili. Valgono solo su pagina corta.
FRASI_MORTE = [
    "blog non trovato", "blog not found",
    "questo blog e stato rimosso", "questo blog e' stato rimosso",
    "this blog has been removed", "this blog is no longer available",
    "il blog che stavi cercando non esiste",
    "il blog che stai cercando non esiste", "non esiste alcun blog",
    "blog does not exist",
    "this tumblr has been deleted", "this site has been archived",
    "blog rimosso", "blog cancellato", "blog deleted",
    "account suspended", "account sospeso",
]
PAROLE_PARKING = ["dominio in vendita", "domain for sale", "buy this domain", "sedo.com"]

def controlla(url):
    """Ritorna (stato, motivo): stato in {'vivo', 'morto', 'incerto'}."""
    if "supereva.it" in url.lower():
        return "morto", "supereva - wildcard"
    clean = url.replace("https://", "").replace("http://", "")
    for tentativo in (1, 2):
        try:
            r = requests.get("https://" + clean, timeout=TIMEOUT,
                             headers={"User-Agent": UA}, allow_redirects=True)
        except requests.exceptions.ConnectionError as e:
            causa = e.__cause__ or e
            testo_err = str(e).lower()
            if isinstance(causa, socket.gaierror) or "getaddrinfo" in testo_err \
                    or "name or service not known" in testo_err \
                    or "nodename nor servname" in testo_err:
                return "morto", "DNS inesistente"
            if tentativo == 1:
                time.sleep(3)
                continue
            return "incerto", f"rete: {str(e)[:60]}"
        except Exception as e:
            if tentativo == 1:
                time.sleep(3)
                continue
            return "incerto", f"rete: {str(e)[:60]}"
        if r.status_code in (404, 410):
            return "morto", f"HTTP {r.status_code}"
        if "wordpress.com/typo" in r.url.lower():
            return "morto", "wordpress typo - doesn't exist"
        if r.status_code != 200:
            # 403/429/5xx/altro: blocco o guasto momentaneo, non morte.
            if tentativo == 1 and (r.status_code == 429 or r.status_code >= 500):
                time.sleep(5)
                continue
            return "incerto", f"HTTP {r.status_code}"
        testo = r.text.lower()
        if len(r.text) < 20000:
            for frase in FRASI_MORTE:
                if frase in testo:
                    return "morto", frase
            for p in PAROLE_PARKING:
                if p in testo:
                    return "morto", f"parking {p}"
        return "vivo", "vivo"

def main():
    with open(APPENDICE, encoding="utf-8") as f:
        righe = f.read().splitlines()
    intro = righe[:2]
    urls = [r.strip() for r in righe[2:] if r.strip().startswith("http")]
    # Promossi stanotte dal cancello (28 dicembre 2026): verificati
    # vivi poche ore fa, non si riverificano la stessa notte. Il file
    # esiste solo nel run notturno; nella pulizia manuale e' assente
    # e il controllo resta integrale.
    promossi_oggi = set()
    if os.path.exists("promossi-oggi.txt"):
        with open("promossi-oggi.txt", encoding="utf-8") as f:
            promossi_oggi = {r.strip().lower() for r in f if r.strip()}
    vivi, morti, incerti, duplicati = [], [], [], []
    visti = set()
    for u in urls:
        chiave = u.lower().strip()
        if chiave in visti:
            print(f"DUPLICATO {u} - tolto, tenuto il primo")
            duplicati.append(u)
            continue
        visti.add(chiave)
        if chiave in promossi_oggi:
            vivi.append(u)
            continue
        stato, motivo = controlla(u)
        if stato == "morto":
            print(f"MORTO {u} - {motivo}")
            morti.append(u)
        elif stato == "incerto":
            print(f"INCERTO (tenuto) {u} - {motivo}")
            incerti.append(u)
            vivi.append(u)
        else:
            vivi.append(u)
        time.sleep(PAUSA)
    with open(APPENDICE, "w", encoding="utf-8") as f:
        f.write(intro[0] + "\n")
        f.write("\n")
        for u in vivi:
            f.write(u + "\n")
    print(f"Pulito: {len(vivi)} tenuti ({len(incerti)} incerti), "
          f"{len(morti)} morti certi tolti, {len(duplicati)} duplicati tolti, da {len(urls)}")

if __name__ == "__main__":
    main()
