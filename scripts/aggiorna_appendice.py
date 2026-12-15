# aggiorna_appendice.py - V2 con controllo soft-404
# Ora prima di aggiungere un sito in APPENDICE.md lo ricontrolla davvero:
# - deve dare 200
# - non deve contenere frasi di "blog non trovato / rimosso"
# - non deve essere una pagina parking
# Se e' un soft-404, non lo aggiunge.

import json, os, glob, requests, re

APPENDICE = "APPENDICE.md"
INTRO_1 = "STILL RESPONDING — Appendix. Siti che continuano a rispondere, trovati dal dispositivo. Clicca e visita, non scrivere dentro."
INTRO_2 = ""

FRASI_MORTE = [
    "blog non trovato", "blog not found",
    "questo blog e stato rimosso", "questo blog e' stato rimosso",
    "this blog has been removed", "this blog is no longer available",
    "is no longer available", "il blog che stavi cercando non esiste",
    "il blog che stai cercando non esiste", "non esiste alcun blog",
    "blog does not exist", "does not exist",
    "there's nothing here", "there is nothing here",
    "couldn't find", "could not find",
    "pagina non trovata", "page not found",
    "pagina non esiste", "sito non trovato", "site not found",
    "this tumblr has been deleted", "this site has been archived",
    "blog rimosso", "blog cancellato", "blog deleted",
    "account suspended", "account sospeso",
    "this page is no longer available",
]

PAROLE_PARKING = ["dominio in vendita", "domain for sale", "buy this domain", "parcheggiato", "sedo.com", "in vendita"]

def e_morto_soft404(url):
    """True se e' un finto vivo: 200 ma pagina di 'non trovato'"""
    try:
        r = requests.get("https://" + url.replace("https://","").replace("http://",""), timeout=10, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
        # Se dopo redirect finisce su home del provider, e' morto
        finale = r.url.lower()
        if "blogger.com" in finale or "wordpress.com/" in finale and url.split(".")[0] not in finale:
            # Redirect a home generica, non al blog
            if r.url.count("/") <= 3:
                return True, f"redirect a home {r.url}"
        if r.status_code != 200:
            return True, f"HTTP {r.status_code}"
        testo = r.text.lower()
        for frase in FRASI_MORTE:
            if frase in testo:
                return True, f"soft-404: {frase}"
        for p in PAROLE_PARKING:
            if p in testo:
                return True, f"parking: {p}"
        # Pagina troppo corta + errore
        if len(r.text) < 1500 and ("not found" in testo or "non trovato" in testo or "removed" in testo or "rimosso" in testo):
            return True, "pagina corta + errore"
        return False, "vivo vero"
    except Exception as e:
        return True, f"errore {str(e)[:60]}"

def leggi_appendice():
    if not os.path.exists(APPENDICE):
        return set(), []
    with open(APPENDICE, encoding="utf-8") as f:
        righe = f.read().splitlines()
    esistenti = set(r.strip() for r in righe[2:] if r.strip().startswith("http"))
    return esistenti, righe[:2]

def trova_nuovo_cimitero():
    with open("manifest.json", encoding="utf-8") as f:
        return json.load(f).get("ultimo_ciclo")

def raccogli_vivi(numero):
    vivi = []
    for path in sorted(glob.glob(f"cimiteri/cimitero_{numero:04d}_*.json")):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        lista = data.get("vivi") or data.get("domini") or data.get("urls") or []
        if isinstance(data, list):
            lista = data
        for item in lista:
            if isinstance(item, dict):
                url = item.get("url") or item.get("dominio") or item.get("sito") or ""
            else:
                url = str(item)
            url = url.strip()
            if url and not url.startswith("http"):
                url = "https://" + url
            if url:
                vivi.append(url)
    return vivi

def main():
    esistenti, intro = leggi_appendice()
    if not intro:
        intro = [INTRO_1, INTRO_2]
    numero = trova_nuovo_cimitero()
    nuovi = raccogli_vivi(numero)
    aggiunti = 0
    scartati = 0
    with open(APPENDICE, "a", encoding="utf-8") as f:
        for url in nuovi:
            if url in esistenti:
                continue
            morto, motivo = e_morto_soft404(url)
            if morto:
                print(f"SCARTATO {url} - {motivo}")
                scartati += 1
                continue
            f.write(url + "\n")
            esistenti.add(url)
            aggiunti += 1
            print(f"AGGIUNTO {url}")
    print(f"Appendice: {aggiunti} aggiunti, {scartati} scartati soft-404, totale {len(esistenti)}")

if __name__ == "__main__":
    main()
