# archivio.py — applicazione dei risultati senza refusi.
#
# La verifica puo' interrompersi, essere rieseguita, cadere a meta'.
# L'elenco no: qui stanno le regole che lo proteggono.
# - chiavi uniche: niente duplicati in APPENDICE o negli incerti,
#   niente intersezioni tra i due elenchi;
# - validazione prima di scrivere: se qualcosa non torna, non si
#   scrive nulla e l'archivio resta com'era;
# - applicazione una sola volta per ciclo: il registro ricorda
#   l'ultimo ciclo applicato per verifica e per pulizia, riapplicare
#   gli stessi risultati e' un no-op (tentativi incrementati una
#   sola volta, nessun ingresso doppio);
# - scrittura atomica: file temporaneo, poi rinomina;
# - soglie di sanita': ingressi o uscite anomali in una notte fermano
#   tutto senza scrivere, chiedono occhio umano.

import hashlib
import json
import os
import subprocess
import time
from urllib.parse import urlparse

APPENDICE = "APPENDICE.md"
INCERTI = "incerti.json"
REGISTRO = "registro-cicli.json"
INTRO = ("STILL RESPONDING — Appendix. Siti che continuano a rispondere, "
         "trovati dal dispositivo. Clicca e visita, non scrivere dentro.")
MAX_TENTATIVI = 7
SOGLIA_INGRESSI = 400        # promossi in una notte: oltre, qualcosa non torna
SOGLIA_USCITE_QUOTA = 0.05   # morti certi tolti: oltre il 5% dell'elenco, stop
SOGLIA_USCITE_MIN = 20


class ArchivioNonValido(Exception):
    pass


def chiave(url):
    """Chiave canonica di un indirizzo, per duplicati e intersezioni."""
    u = url.strip().lower()
    for prefisso in ("https://", "http://"):
        if u.startswith(prefisso):
            u = u[len(prefisso):]
            break
    return u.rstrip("/")


def leggi_appendice(path=APPENDICE):
    """Ritorna (testo_esistente, intro, urls). Il testo esistente si
    conserva com'e': gli ingressi si aggiungono in fondo, in ordine."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return INTRO + "\n\n", INTRO, []
    with open(path, encoding="utf-8") as f:
        testo = f.read()
    righe = testo.splitlines()
    intro = righe[0] if righe else INTRO
    urls = [r.strip() for r in righe[1:] if r.strip().startswith("http")]
    return testo, intro, urls


def leggi_incerti(path=INCERTI):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def leggi_registro(path=REGISTRO):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def scrivi_atomico(path, contenuto):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(contenuto)
    os.replace(tmp, path)


def hash_stato(testo_appendice, incerti):
    h = hashlib.sha256()
    h.update(testo_appendice.encode("utf-8"))
    h.update(json.dumps(incerti, sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def valida(urls_appendice, incerti, ciclo):
    """Invarianti dell'elenco. Solleva ArchivioNonValido se qualcosa
    non torna: in quel caso non si scrive nulla."""
    chiavi = [chiave(u) for u in urls_appendice]
    if len(set(chiavi)) != len(chiavi):
        dup = [c for c in set(chiavi) if chiavi.count(c) > 1][:5]
        raise ArchivioNonValido(f"duplicati in APPENDICE: {dup}")
    chiavi_incerti = [chiave(u) for u in incerti]
    if len(set(chiavi_incerti)) != len(chiavi_incerti):
        raise ArchivioNonValido("duplicati negli incerti")
    intersezione = set(chiavi) & set(chiavi_incerti)
    if intersezione:
        raise ArchivioNonValido(
            f"indirizzi sia in APPENDICE sia negli incerti: {sorted(intersezione)[:5]}")
    for u in list(urls_appendice) + list(incerti):
        p = urlparse(u)
        if p.scheme not in ("http", "https") or not p.hostname or "." not in p.hostname:
            raise ArchivioNonValido(f"indirizzo non valido: {u}")
    for u, info in incerti.items():
        if not isinstance(info, dict):
            raise ArchivioNonValido(f"incerto senza scheda: {u}")
        tentativi = info.get("tentativi")
        primo = info.get("primo_ciclo")
        if not isinstance(tentativi, int) or not 1 <= tentativi <= MAX_TENTATIVI:
            raise ArchivioNonValido(f"tentativi fuori intervallo per {u}: {tentativi}")
        if not isinstance(primo, int) or not 1 <= primo <= ciclo:
            raise ArchivioNonValido(f"primo_ciclo non valido per {u}: {primo}")


def gia_applicato(registro, fase, ciclo):
    return registro.get(fase, {}).get("ultimo_ciclo_applicato", 0) >= ciclo


def segna_applicato(registro, fase, ciclo, testo_appendice, incerti):
    registro[fase] = {
        "ultimo_ciclo_applicato": ciclo,
        "hash_stato": hash_stato(testo_appendice, incerti),
    }
    return registro


def applica_verifica(urls_appendice, incerti, coda, risultati, ciclo):
    """Cancello di ingresso, funzione pura.
    coda: {url: info} incerti passati + candidati nuovi (tentativi 0).
    risultati: {url: (stato, motivo)}.
    Ritorna (promossi, nuovi_incerti, statistiche)."""
    esistenti = {chiave(u) for u in urls_appendice}
    promossi, restano = [], {}
    scartati_morti = scartati_scaduti = 0
    for url, info in coda.items():
        if chiave(url) in esistenti:
            continue
        stato, _motivo = risultati[url]
        if stato == "vivo":
            promossi.append(url)
        elif stato == "morto":
            scartati_morti += 1
        else:
            tentativi = info.get("tentativi", 0) + 1
            if tentativi >= MAX_TENTATIVI:
                scartati_scaduti += 1
            else:
                restano[url] = {"tentativi": tentativi,
                                "primo_ciclo": info.get("primo_ciclo", ciclo)}
    if len(promossi) > SOGLIA_INGRESSI:
        raise ArchivioNonValido(
            f"{len(promossi)} ingressi in una notte: oltre la soglia di "
            f"sanita' ({SOGLIA_INGRESSI}), non scrivo nulla")
    statistiche = {
        "promossi": len(promossi),
        "scartati_morti_certi": scartati_morti,
        "scartati_scaduti": scartati_scaduti,
        "in_attesa": len(restano),
    }
    return promossi, restano, statistiche


def applica_pulizia(urls_appendice, risultati, promossi_oggi=()):
    """Pulizia a tre stati, funzione pura. Toglie solo morti certi
    e duplicati (tiene il primo). Ritorna (tenuti, statistiche)."""
    promossi = {chiave(u) for u in promossi_oggi}
    tenuti, visti = [], set()
    morti = duplicati = incerti_tenuti = 0
    for url in urls_appendice:
        c = chiave(url)
        if c in visti:
            duplicati += 1
            continue
        visti.add(c)
        if c in promossi:
            tenuti.append(url)
            continue
        stato, _motivo = risultati[url]
        if stato == "morto":
            morti += 1
        else:
            if stato == "incerto":
                incerti_tenuti += 1
            tenuti.append(url)
    soglia = max(SOGLIA_USCITE_MIN, int(len(urls_appendice) * SOGLIA_USCITE_QUOTA))
    if morti > soglia:
        raise ArchivioNonValido(
            f"{morti} uscite in una notte su {len(urls_appendice)}: oltre la "
            f"soglia di sanita' ({soglia}), non scrivo nulla")
    statistiche = {
        "tenuti": len(tenuti),
        "morti_certi_tolti": morti,
        "duplicati_tolti": duplicati,
        "incerti_tenuti": incerti_tenuti,
    }
    return tenuti, statistiche

def commit_fase(file_ammessi, messaggio):
    """In GitHub Actions, salva subito la fase appena applicata:
    commit atomico dei soli file ammessi e push con rebase.
    Cosi' se la fase successiva cade, questa resta in archivio.
    Fuori da Actions non fa nulla: il salvataggio e' di chi esegue."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return False
    def git(*args):
        return subprocess.run(["git"] + list(args), capture_output=True, text=True)
    git("config", "user.name", "cimitero-bot")
    git("config", "user.email", "cimitero-bot@users.noreply.github.com")
    git("add", *file_ammessi)
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("Fase gia' salvata, nessun commit")
        return False
    fuori = [r for r in git("diff", "--cached", "--name-only").stdout.splitlines()
             if r and r not in file_ammessi]
    if fuori:
        raise ArchivioNonValido(f"file fuori fase nel commit: {fuori}")
    esito = git("commit", "-m", messaggio)
    if esito.returncode != 0:
        raise ArchivioNonValido(f"commit di fase fallito: {esito.stderr[:200]}")
    for tentativo in (1, 2, 3):
        if git("pull", "--rebase", "origin", "main").returncode == 0 and \
                git("push", "origin", "HEAD:main").returncode == 0:
            print(f"Fase salvata: {messaggio}")
            return True
        print(f"Push di fase rifiutato, riprovo ({tentativo}/3)")
        time.sleep(10)
    raise ArchivioNonValido("push di fase fallito dopo 3 tentativi")
