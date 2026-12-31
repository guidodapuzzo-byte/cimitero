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
#
# Motore (31 dicembre 2026): la verifica sequenziale non stava piu'
# nella notte (ciclo 31 annullato al limite di 6 ore). Ora l'archivio
# tiene aperte piu' attese insieme: 16 thread, al massimo 4 richieste
# contemporanee per piattaforma, e se una piattaforma blocca in serie
# (429/403) le sue richieste si fermano e i suoi indirizzi restano
# incerti, tenuti. Il criterio non cambia, cambia solo quante domande
# restano aperte contemporaneamente. La macchina continua a chiederne
# una al minuto, in tempo fisico.
# VERIFICA_PARALLELA=0 torna alla sequenza, una alla volta.

import json
import os
import random
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

UA = "Mozilla/5.0 (compatible; STILL-RESPONDING-archivio/1.0; +https://github.com/guidodapuzzo-byte/cimitero)"
TIMEOUT = (3, 8)          # connessione, lettura
TETTO_BYTE = 64 * 1024    # oltre non serve leggere: le frasi di morte
                          # valgono solo su pagina corta (< 20000 caratteri)
THREAD = 16
MAX_PER_PROVIDER = 4
BLOCCHI_PER_PAUSA = 8     # 429/403 consecutivi: la piattaforma si lascia in pace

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


def provider_di(url):
    host = urlparse(url if "://" in url else "https://" + url).hostname or ""
    parti = host.lower().split(".")
    return ".".join(parti[-2:]) if len(parti) >= 2 else host.lower()


def _leggi_pagina(r):
    """Scarica in streaming con tetto. Ritorna (testo, troncata)."""
    pezzi, totale = [], 0
    for pezzo in r.iter_content(chunk_size=8192):
        if not pezzo:
            continue
        pezzi.append(pezzo)
        totale += len(pezzo)
        if totale >= TETTO_BYTE:
            return b"".join(pezzi)[:TETTO_BYTE].decode("utf-8", "replace"), True
    return b"".join(pezzi).decode("utf-8", "replace"), False


def controlla(url):
    """Ritorna (stato, motivo): stato in {'vivo', 'morto', 'incerto'}."""
    if "supereva.it" in url.lower():
        return "morto", "supereva - wildcard"
    clean = url.replace("https://", "").replace("http://", "").strip("/")
    for tentativo in (1, 2):
        try:
            with requests.get("https://" + clean, timeout=TIMEOUT, stream=True,
                              headers={"User-Agent": UA},
                              allow_redirects=True) as r:
                if r.status_code in (404, 410):
                    return "morto", f"HTTP {r.status_code}"
                if "wordpress.com/typo" in r.url.lower():
                    return "morto", "wordpress typo - doesn't exist"
                if r.status_code != 200:
                    if tentativo == 1 and (r.status_code == 429 or r.status_code >= 500):
                        time.sleep(5)
                        continue
                    return "incerto", f"HTTP {r.status_code}"
                testo, troncata = _leggi_pagina(r)
        except requests.exceptions.ConnectionError as e:
            causa = e.__cause__ or e
            testo_err = str(e).lower()
            if isinstance(causa, socket.gaierror) or "getaddrinfo" in testo_err \
                    or "name or service not known" in testo_err \
                    or "nodename nor servname" in testo_err:
                return "morto", "DNS inesistente"
            return "incerto", f"rete: {str(e)[:60]}"
        except Exception as e:
            # Timeout e altri errori di rete: incerto, tenuto.
            # Il retry vero e' il ciclo successivo.
            return "incerto", f"rete: {str(e)[:60]}"
        if not troncata and len(testo) < 20000:
            basso = testo.lower()
            for frase in FRASI_MORTE:
                if frase in basso:
                    return "morto", frase
            for p in PAROLE_PARKING:
                if p in basso:
                    return "morto", f"parking {p}"
        return "vivo", "vivo"


class _Piattaforme:
    """Tetto di richieste contemporanee e interruttore anti-blocco,
    per piattaforma."""

    def __init__(self):
        self._lock = threading.Lock()
        self._semafori = {}
        self._blocchi_consecutivi = {}
        self._in_pausa = set()
        self.statistiche = {}

    def semaforo(self, provider):
        with self._lock:
            if provider not in self._semafori:
                self._semafori[provider] = threading.Semaphore(MAX_PER_PROVIDER)
                self.statistiche[provider] = {"verificate": 0, "blocchi": 0, "in_pausa": 0}
            return self._semafori[provider]

    def in_pausa(self, provider):
        with self._lock:
            return provider in self._in_pausa

    def registra(self, provider, stato, motivo):
        blocco = stato == "incerto" and motivo in ("HTTP 429", "HTTP 403")
        with self._lock:
            st = self.statistiche.setdefault(
                provider, {"verificate": 0, "blocchi": 0, "in_pausa": 0})
            st["verificate"] += 1
            if blocco:
                st["blocchi"] += 1
                self._blocchi_consecutivi[provider] = \
                    self._blocchi_consecutivi.get(provider, 0) + 1
                if self._blocchi_consecutivi[provider] >= BLOCCHI_PER_PAUSA:
                    self._in_pausa.add(provider)
            else:
                self._blocchi_consecutivi[provider] = 0

    def registra_pausa(self, provider):
        with self._lock:
            st = self.statistiche.setdefault(
                provider, {"verificate": 0, "blocchi": 0, "in_pausa": 0})
            st["in_pausa"] += 1


def _salva_checkpoint(path, risultati):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(risultati, f, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def verifica_coda(urls, checkpoint=None, parallela=None):
    """Verifica una coda di indirizzi.
    Ritorna (risultati, statistiche): risultati e' la lista di
    (url, stato, motivo) nell'ordine della coda, sempre.
    Con checkpoint, i risultati si accumulano in un file indicizzato
    per indirizzo: se il lavoro si interrompe, la ripresa salta chi
    e' gia' stato verificato in questo ciclo."""
    if parallela is None:
        parallela = os.environ.get("VERIFICA_PARALLELA", "1") != "0"
    urls = list(urls)
    gia = {}
    if checkpoint and os.path.exists(checkpoint):
        with open(checkpoint, encoding="utf-8") as f:
            gia = {u: tuple(v) for u, v in json.load(f).items()}
    da_fare = [u for u in urls if u not in gia]
    piattaforme = _Piattaforme()
    nuovi = {}
    lock = threading.Lock()
    contatore = [0]

    def una(url):
        provider = provider_di(url)
        if piattaforme.in_pausa(provider):
            piattaforme.registra_pausa(provider)
            return url, "incerto", "piattaforma in pausa (blocchi in serie)"
        with piattaforme.semaforo(provider):
            if piattaforme.in_pausa(provider):
                piattaforme.registra_pausa(provider)
                return url, "incerto", "piattaforma in pausa (blocchi in serie)"
            time.sleep(random.uniform(0, 0.2))
            stato, motivo = controlla(url)
        piattaforme.registra(provider, stato, motivo)
        return url, stato, motivo

    def raccogli(esito):
        url, stato, motivo = esito
        with lock:
            if url not in nuovi:      # prima risposta vince
                nuovi[url] = (stato, motivo)
            contatore[0] += 1
            if checkpoint and contatore[0] % 50 == 0:
                _salva_checkpoint(checkpoint, {**gia, **nuovi})
            if contatore[0] % 200 == 0:
                print(f"  verificate {contatore[0]}/{len(da_fare)}", flush=True)

    inizio = time.time()
    if parallela and len(da_fare) > 1:
        with ThreadPoolExecutor(max_workers=THREAD) as pool:
            for esito in pool.map(una, da_fare):
                raccogli(esito)
    else:
        for url in da_fare:
            raccogli(una(url))
            time.sleep(0.7)
    if checkpoint:
        _salva_checkpoint(checkpoint, {**gia, **nuovi})
    tutti = {**gia, **nuovi}
    risultati = [(u, tutti[u][0], tutti[u][1]) for u in urls]
    statistiche = {
        "coda": len(urls),
        "gia_verificate": len(urls) - len(da_fare),
        "secondi": round(time.time() - inizio, 1),
        "parallela": bool(parallela),
        "piattaforme": piattaforme.statistiche,
    }
    return risultati, statistiche
