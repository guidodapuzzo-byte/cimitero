# genera_cimitero_v10.py — V10 PARALLELO
# Motore ITA invariato per provider italiani
# Motore EN parallelo solo per provider stranieri
# 70% ITA / 30% EN in ogni cimitero da 1280 controlli

import json
import random
import os

def carica_json(nome):
    with open(nome, "r", encoding="utf-8") as f:
        return json.load(f)

try:
    ITA = carica_json("dream_words.json")
except:
    ITA = {}

EN = carica_json("dream_words_en.json")

HOSTING_ITA = EN.get("hosting_italiani", ["blogspot.com", "altervista.org"])
HOSTING_EN = EN.get("hosting_stranieri", ["wordpress.com", "tumblr.com"])

def prendi(lista_diz, chiavi_possibili, fallback):
    for k in chiavi_possibili:
        if k in lista_diz and isinstance(lista_diz[k], list) and len(lista_diz[k]) > 0:
            return lista_diz[k]
    return fallback

# Chiavi allineate a dream_words.json (28 dicembre 2026): prima si
# cercavano "parole"/"fandom", che nel file non esistono, e il motore
# ITA girava con 4 parole e 3 fandom di ripiego. Ora le stesse liste
# che legge anche la macchina: emozioni+animali_e_cose come parole,
# anime+musica+calcio come fandom, nickname tra i nomi.
def unisci(diz, chiavi, fallback):
    out = []
    for k in chiavi:
        if isinstance(diz.get(k), list):
            out += diz[k]
    return out or fallback

ITA_NOMI = unisci(ITA, ["nomi", "nickname"], ["anna", "luca", "marco", "giulia"])
ITA_PAROLE = unisci(ITA, ["emozioni", "animali_e_cose", "tecnologia"], ["luna", "sole", "stella", "amore"])
ITA_NUMERI = prendi(ITA, ["numeri", "numbers"], ["88", "69", "2005", "2007"])
ITA_FANDOM = unisci(ITA, ["anime", "musica", "calcio"], ["naruto", "goku", "pikachu"])

EN_NOMI = EN["nomi"]
EN_NICK = EN["nick"]
EN_FANDOM = EN["fandom"]
EN_BAND = EN["band"]
EN_PAROLE = EN["parole"]
EN_NUMERI = EN["numeri"]

def genera_base_ita():
    scelta = random.choice(["nome+numero", "parola+numero", "fandom+numero", "nome+parola"])
    if scelta == "nome+numero":
        return random.choice(ITA_NOMI) + random.choice(ITA_NUMERI)
    elif scelta == "parola+numero":
        return random.choice(ITA_PAROLE) + random.choice(ITA_NUMERI)
    elif scelta == "fandom+numero":
        return random.choice(ITA_FANDOM) + random.choice(ITA_NUMERI)
    else:
        return random.choice(ITA_NOMI) + random.choice(ITA_PAROLE)

def genera_base_en():
    scelta = random.choice(EN["combinazioni"])
    if scelta == "nome+numero":
        return random.choice(EN_NOMI) + random.choice(EN_NUMERI)
    elif scelta == "nick+nome":
        return random.choice(EN_NICK) + random.choice(EN_NOMI)
    elif scelta == "fandom+numero":
        return random.choice(EN_FANDOM) + random.choice(EN_NUMERI)
    elif scelta == "band+numero":
        return random.choice(EN_BAND) + random.choice(EN_NUMERI)
    elif scelta == "nick+fandom":
        return random.choice(EN_NICK) + random.choice(EN_FANDOM)
    elif scelta == "nome+parola":
        return random.choice(EN_NOMI) + random.choice(EN_PAROLE)
    else:
        return random.choice(EN_PAROLE) + random.choice(EN_NUMERI)

def pulisci_per_provider(base, provider):
    base = base.lower().strip()
    base = "".join(c for c in base if c.isalnum())
    if provider == "tumblr.com":
        base = base[:32]
        if len(base) < 3:
            base = base + "2005"
    if provider == "wordpress.com":
        if len(base) < 4:
            base = base + "blog"
    if provider == "livejournal.com":
        if len(base) < 3:
            base = base + "blog"
    return base

def genera_url_ita():
    provider = random.choice(HOSTING_ITA)
    base = genera_base_ita()
    base = pulisci_per_provider(base, provider)
    if provider == "altervista.org":
        return f"{base}.altervista.org"
    if provider == "digilander.libero.it":
        return f"{base}.digilander.libero.it"
    if provider == "supereva.it":
        return f"{base}.supereva.it"
    return f"{base}.{provider}"

def genera_url_en():
    provider = random.choice(HOSTING_EN)
    base = genera_base_en()
    base = pulisci_per_provider(base, provider)
    return f"{base}.{provider}"

def genera_cimitero(numero):
    totale = 1280
    n_ita = int(totale * 0.70)
    n_en = totale - n_ita
    # Deduplica dentro il ciclo (28 dicembre 2026): senza, ~79/1280
    # indirizzi si ripetevano e venivano verificati due volte a notte.
    # Si rigenera finche' gli indirizzi unici non raggiungono la quota.
    urls = []
    visti = set()
    while len(urls) < n_ita:
        u = genera_url_ita()
        if u not in visti:
            visti.add(u)
            urls.append(u)
    while len(urls) < totale:
        u = genera_url_en()
        if u not in visti:
            visti.add(u)
            urls.append(u)
    random.shuffle(urls)
    os.makedirs("cimiteri", exist_ok=True)
    for i in range(8):
        chunk = urls[i*160:(i+1)*160]
        data = {
            "cimitero": numero,
            "chunk": i,
            "totale": totale,
            "ita": n_ita,
            "en": n_en,
            "urls": chunk
        }
        with open(f"cimiteri/cimitero_{numero:04d}_{i}.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        with open("manifest.json", "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except:
        manifest = {}
    # Manifest reso vero a ogni ciclo (28 dicembre 2026), stessi
    # campi e tipi di prima: la macchina legge solo ultimo_ciclo,
    # ma nessun campo deve dichiarare cose false.
    import datetime
    manifest["ultimo_ciclo"] = numero
    manifest["totale_cimiteri"] = numero + 1
    manifest["totale_tombe"] = totale
    manifest["prossimo_ciclo"] = numero + 1
    manifest["aggiornato"] = datetime.date.today().isoformat()
    manifest["ultimo_aggiornamento"] = f"cimitero_{numero:04d}"
    manifest["contenitori"] = [
        {"file": f"cimitero_{numero:04d}_{i}.json", "tombe": 160,
         "anni": "formulati, da verificare"} for i in range(8)
    ]
    manifest["nota"] = ("1 ciclo = 1280 indirizzi formulati = griglia 32x40, "
                        "8 chunk da 160. Indirizzi formulati dal generatore, "
                        "mai verificati come esistiti: la macchina ripete la domanda.")
    manifest["motore"] = "parallelo ITA 70% / EN 30%"
    with open("manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Cimitero {numero:04d} generato: {n_ita} ITA + {n_en} EN = {totale}")

if __name__ == "__main__":
    import sys
    try:
        with open("manifest.json", "r", encoding="utf-8") as f:
            m = json.load(f)
            ultimo = m.get("ultimo_ciclo", -1)
    except:
        ultimo = -1
    if len(sys.argv) > 1:
        numero = int(sys.argv[1])
    else:
        numero = ultimo + 1
    genera_cimitero(numero)
