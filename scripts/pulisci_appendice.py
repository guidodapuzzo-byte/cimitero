# pulisci_appendice.py - pulisce APPENDICE.md attuale
# Rileggie ogni URL con lo stesso controllo soft-404 e toglie i morti.
# Da lanciare una volta da Actions: python scripts/pulisci_appendice.py
# Poi fai commit. La pagina web si aggiorna da sola.
# V3: SUPEREVA ESCLUSO - wildcard, qualsiasi sottodominio risponde 200 con lo stesso portale
# V4: + TOGLIE DUPLICATI - tiene solo la prima occorrenza di ogni URL
# V5: + WORDPRESS TYPO - "doesn't exist" / "do you want to register" / redirect a wordpress.com/typo

import requests, os

APPENDICE = "APPENDICE.md"
FRASI_MORTE = [
    "blog non trovato", "blog not found",
    "questo blog e stato rimosso", "questo blog e' stato rimosso",
    "this blog has been removed", "this blog is no longer available",
    "is no longer available", "il blog che stavi cercando non esiste",
    "il blog che stai cercando non esiste", "non esiste alcun blog",
    "blog does not exist", "does not exist",
    "doesn't exist", "doesn\u2019t exist", "doesnt exist",
    "do you want to register", "want to register",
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

def e_morto(url):
    # SUPEREVA ESCLUSO: wildcard, qualsiasi sottodominio risponde 200 con lo stesso portale
    if "supereva.it" in url.lower():
        return True, "supereva - wildcard"
    try:
        clean = url.replace("https://","").replace("http://","")
        r = requests.get("https://" + clean, timeout=10, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
        if r.status_code != 200:
            return True, f"HTTP {r.status_code}"
        # WORDPRESS TYPO: sito inesistente -> redirect a wordpress.com/typo/?...
        # Esempio: soulamanda.wordpress.com -> "soulamanda.wordpress.com doesn't exist"
        if "wordpress.com/typo" in r.url.lower():
            return True, "wordpress typo - doesn't exist"
        testo = r.text.lower()
        for frase in FRASI_MORTE:
            if frase in testo:
                return True, frase
        for p in PAROLE_PARKING:
            if p in testo:
                return True, f"parking {p}"
        if len(r.text) < 1500 and ("not found" in testo or "non trovato" in testo or "removed" in testo):
            return True, "corta+errore"
        return False, "vivo"
    except Exception as e:
        return True, str(e)[:60]

def main():
    with open(APPENDICE, encoding="utf-8") as f:
        righe = f.read().splitlines()
    intro = righe[:2]
    urls = [r.strip() for r in righe[2:] if r.strip().startswith("http")]
    vivi = []
    morti = []
    duplicati = []
    visti = set()
    rimossi_supereva = 0
    for u in urls:
        chiave = u.lower().strip()
        if chiave in visti:
            print(f"DUPLICATO {u} - tolto, tenuto il primo")
            duplicati.append(u)
            continue
        visti.add(chiave)
        morto, motivo = e_morto(u)
        if morto:
            print(f"MORTO {u} - {motivo}")
            morti.append(u)
            if "supereva" in motivo:
                rimossi_supereva += 1
        else:
            vivi.append(u)
    with open(APPENDICE, "w", encoding="utf-8") as f:
        f.write(intro[0] + "\n")
        f.write("\n")
        for u in vivi:
            f.write(u + "\n")
    print(f"Pulito: {len(vivi)} vivi tenuti, {len(morti)} tolti ({rimossi_supereva} supereva), {len(duplicati)} duplicati tolti, da {len(urls)}")

if __name__ == "__main__":
    main()
