# Aggiorna APPENDICE.md con i nuovi vivi
# Viene chiamato dall'Action dopo aver generato il nuovo cimitero
# Legge i JSON del nuovo cimitero, prende gli URL vivi (200), li aggiunge in fondo a APPENDICE.md senza duplicati
# L'appendice ha solo 2 righe iniziali + lista URL, nient'altro
# V3: SUPEREVA ESCLUSO - wildcard, qualsiasi sottodominio risponde 200 con lo stesso portale
# V4: INTRO allineata ad APPENDICE.md + se APPENDICE.md manca, la ricrea con intro

import json
import os
import glob

APPENDICE = "APPENDICE.md"
INTRO_1 = "STILL RESPONDING — Appendix. Siti che continuano a rispondere, trovati dal dispositivo. Clicca e visita, non scrivere dentro."
INTRO_2 = ""

def leggi_appendice_esistente():
    if not os.path.exists(APPENDICE):
        return set(), []
    with open(APPENDICE, "r", encoding="utf-8") as f:
        righe = f.read().splitlines()
    # Prime 2 righe sono intro, resto sono URL
    esistenti = set()
    for r in righe[2:]:
        r = r.strip()
        if r.startswith("http"):
            esistenti.add(r)
    return esistenti, righe[:2]

def trova_nuovo_cimitero():
    # Legge manifest.json per sapere ultimo_ciclo
    with open("manifest.json", "r", encoding="utf-8") as f:
        manifest = json.load(f)
    ultimo = manifest.get("ultimo_ciclo")
    return ultimo

def raccogli_vivi(numero):
    vivi = []
    # Cerca cimiteri/cimitero_XXXX_*.json
    pattern = f"cimiteri/cimitero_{numero:04d}_*.json"
    for path in sorted(glob.glob(pattern)):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Il JSON puo avere "vivi" come lista di dict o lista di stringhe, o "domini"
        # Proviamo tutte le forme
        lista = data.get("vivi") or data.get("domini") or data.get("urls") or []
        if isinstance(lista, list):
            for item in lista:
                if isinstance(item, dict):
                    url = item.get("url") or item.get("dominio") or item.get("sito")
                else:
                    url = str(item)
                if url:
                    url = url.strip()
                    if not url.startswith("http"):
                        url = "https://" + url
                    vivi.append(url)
        # Se il JSON e una lista diretta di stringhe
        elif isinstance(data, list):
            for url in data:
                url = str(url).strip()
                if not url.startswith("http"):
                    url = "https://" + url
                vivi.append(url)
    return vivi

def main():
    # Se APPENDICE.md non esiste o è vuota, creala subito con l'intro giusta
    # Così non resta mai un file senza intro
    if not os.path.exists(APPENDICE) or os.path.getsize(APPENDICE) == 0:
        with open(APPENDICE, "w", encoding="utf-8") as f:
            f.write(INTRO_1 + "\n")
            f.write("\n")
    esistenti, intro = leggi_appendice_esistente()
    if not intro:
        intro = [INTRO_1, INTRO_2]
    numero = trova_nuovo_cimitero()
    nuovi = raccogli_vivi(numero)
    aggiunti = 0
    scartati_supereva = 0
    with open(APPENDICE, "a", encoding="utf-8") as f:
        for url in nuovi:
            # SUPEREVA ESCLUSO: wildcard, qualsiasi sottodominio risponde 200 con lo stesso portale
            if "supereva.it" in url.lower():
                print(f"SCARTATO supereva {url}")
                scartati_supereva += 1
                continue
            if url not in esistenti:
                f.write(url + "\n")
                esistenti.add(url)
                aggiunti += 1
    print(f"Appendice aggiornata: {aggiunti} nuovi da cimitero {numero:04d}, {scartati_supereva} supereva scartati, totale {len(esistenti)}")

if __name__ == "__main__":
    main()
