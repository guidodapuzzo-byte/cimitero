# Aggiorna APPENDICE.md con i nuovi vivi — V5 CANCELLO DI INGRESSO
# Prima (V4): TUTTI i 1280 candidati del ciclo entravano in APPENDICE
# (raccogli_vivi leggeva "urls", cioe' l'intera lista generata, non i
# verificati) e l'unico filtro era pulisci_appendice.py la stessa notte.
# Con il vecchio criterio binario un vivo bloccato (403/429/timeout)
# veniva tolto la notte stessa dell'ingresso: perso, perche' il
# generatore riformula a caso senza memoria.
# Con il criterio V6 (incerto = tenuto) il rischio si rovescia: ogni
# notte entrano ~1200 candidati e gli incerti (inclusi i sottodomini
# inesistenti, errore DNS) restano in APPENDICE per sempre.
#
# V5: verifica PRIMA dell'ingresso, tre stati come nella pulizia:
# - VIVO (200 senza frasi di piattaforma) -> entra in APPENDICE.
# - MORTO CERTO (404/410, typo wordpress, frasi di piattaforma su
#   pagina corta, DNS inesistente, supereva) -> scartato.
# - INCERTO (timeout, 403, 429, 5xx, rete) -> NON entra subito:
#   va in incerti.json e viene ricontrollato ai cicli successivi.
#   Promosso appena risponde vivo; scartato dopo MAX_TENTATIVI cicli
#   incerti consecutivi o alla prima morte certa.
# Cosi' un vivo bloccato una notte non si perde, e APPENDICE resta
# solo "siti che continuano a rispondere".

import json
import os
import glob
import socket
import time

import requests

APPENDICE = "APPENDICE.md"
INCERTI = "incerti.json"
INTRO_1 = "STILL RESPONDING — Appendix. Siti che continuano a rispondere, trovati dal dispositivo. Clicca e visita, non scrivere dentro."
PAUSA = 0.7
TIMEOUT = 15
MAX_TENTATIVI = 7
UA = "Mozilla/5.0 (compatible; STILL-RESPONDING-archivio/1.0; +https://github.com/guidodapuzzo-byte/cimitero)"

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
    """Ritorna (stato, motivo): stato in {'vivo', 'morto', 'incerto'}.
    Stesso criterio di pulisci_appendice.py V6, piu': DNS inesistente
    (NXDOMAIN) e' morte certa, non incertezza."""
    if "supereva.it" in url.lower():
        return "morto", "supereva - wildcard"
    clean = url.replace("https://", "").replace("http://", "").strip("/")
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


def leggi_appendice_esistente():
    if not os.path.exists(APPENDICE):
        return set()
    with open(APPENDICE, "r", encoding="utf-8") as f:
        righe = f.read().splitlines()
    return {r.strip() for r in righe[2:] if r.strip().startswith("http")}


def trova_nuovo_cimitero():
    with open("manifest.json", "r", encoding="utf-8") as f:
        return json.load(f).get("ultimo_ciclo")


def raccogli_candidati(numero):
    candidati = []
    for path in sorted(glob.glob(f"cimiteri/cimitero_{numero:04d}_*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("urls", []):
            url = str(item).strip()
            if not url.startswith("http"):
                url = "https://" + url
            candidati.append(url)
    return candidati


def leggi_incerti():
    if os.path.exists(INCERTI):
        with open(INCERTI, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def main():
    if not os.path.exists(APPENDICE) or os.path.getsize(APPENDICE) == 0:
        with open(APPENDICE, "w", encoding="utf-8") as f:
            f.write(INTRO_1 + "\n\n")
    esistenti = leggi_appendice_esistente()
    numero = trova_nuovo_cimitero()
    incerti = leggi_incerti()

    # Coda da verificare: incerti dei cicli passati + candidati nuovi,
    # senza duplicati e senza chi e' gia' in APPENDICE.
    coda = {}
    for url, info in incerti.items():
        if url not in esistenti:
            coda[url] = info
    nuovi = 0
    for url in raccogli_candidati(numero):
        if url not in esistenti and url not in coda:
            coda[url] = {"tentativi": 0, "primo_ciclo": numero}
            nuovi += 1

    promossi, scartati, restano = [], 0, {}
    for url, info in coda.items():
        stato, motivo = controlla(url)
        if stato == "vivo":
            promossi.append(url)
            print(f"VIVO {url} - entra in appendice")
        elif stato == "morto":
            scartati += 1
            print(f"MORTO {url} - {motivo}")
        else:
            info["tentativi"] = info.get("tentativi", 0) + 1
            if info["tentativi"] >= MAX_TENTATIVI:
                scartati += 1
                print(f"INCERTO {url} - {motivo}, {info['tentativi']} cicli: scartato")
            else:
                restano[url] = info
                print(f"INCERTO {url} - {motivo}, tentativo {info['tentativi']}/{MAX_TENTATIVI}")
        time.sleep(PAUSA)

    with open(APPENDICE, "a", encoding="utf-8") as f:
        for url in promossi:
            f.write(url + "\n")
    # Promossi di stanotte (28 dicembre 2026): gia' verificati vivi
    # dal cancello, la pulizia della stessa notte li salta invece di
    # riverificarli. File locale del run, mai committato.
    with open("promossi-oggi.txt", "w", encoding="utf-8") as f:
        for url in promossi:
            f.write(url + "\n")
    with open(INCERTI, "w", encoding="utf-8") as f:
        json.dump(restano, f, ensure_ascii=False, indent=2, sort_keys=True)
    print(f"Ingresso ciclo {numero:04d}: {nuovi} candidati nuovi, "
          f"{len(promossi)} promossi, {scartati} scartati, "
          f"{len(restano)} in attesa, appendice {len(esistenti) + len(promossi)}")


if __name__ == "__main__":
    main()
