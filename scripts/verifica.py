# verifica.py — criterio unico di verifica per STILL RESPONDING.
#
# Prima questo criterio viveva in due copie (aggiorna_appendice.py e
# pulisci_appendice.py), gia' un po' divergenti. Qui sta in un posto solo,
# usato dal cancello di ingresso e dalla pulizia.
#
# Tre stati, come deciso il 28 dicembre 2026:
# - VIVO: risponde 200 e la pagina non dichiara la propria fine.
# - MORTO CERTO: 404/410, redirect wordpress.com/typo, frasi di
#   piattaforma inequivocabili su pagina corta, DNS inesistente,
#   supereva wildcard.
# - INCERTO: timeout, errori di rete, 401/403/429, 5xx, qualsiasi
#   status diverso da 200/404/410. Nel dubbio si tiene: un blocco
#   non e' una morte.

import socket
import time

import requests

PAUSA = 0.7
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


def verifica_coda(urls):
    """Verifica in sequenza, una domanda alla volta.
    Ritorna lista di (url, stato, motivo) nell'ordine della coda."""
    risultati = []
    for url in urls:
        stato, motivo = controlla(url)
        risultati.append((url, stato, motivo))
        time.sleep(PAUSA)
    return risultati
