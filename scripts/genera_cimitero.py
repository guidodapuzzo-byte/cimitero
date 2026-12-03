"""
STRING CEMETERY - Generatore cimiteri per GitHub Actions
- Legge dream_words.json e manifest.json
- Legge TUTTI i cimiteri esistenti per non ripetere mai un dominio
- Genera 1280 domini nuovi e unici per il prossimo ciclo
- Li divide in 8 chunk da 160 (come vuole l'ESP)
- Aggiorna manifest.json con ultimo_ciclo
- Se eseguito in locale o in Actions fa la stessa cosa
Uso: python scripts/genera_cimitero.py
"""

import json, random, os, glob, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # scripts/ -> root repo
CIMITERI_DIR = ROOT / "cimiteri"
CIMITERI_DIR.mkdir(exist_ok=True)

def carica_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def pulisci_base(s: str) -> str:
    s = s.lower().strip()
    s = s.replace(" ", "").replace("'", "").replace("à","a").replace("è","e").replace("é","e").replace("ì","i").replace("ò","o").replace("ù","u")
    s = re.sub(r"[^a-z0-9_]", "", s)
    return s or "dark"

def main():
    dream = carica_json(ROOT / "dream_words.json", {})
    manifest = carica_json(ROOT / "manifest.json", {"ultimo_ciclo": 0, "totale_cimiteri": 1})

    # --- 1. Carica tutti i domini gia' usati ---
    usati = set()
    for p in glob.glob(str(CIMITERI_DIR / "cimitero_*.json")):
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
                for obj in data:
                    if isinstance(obj, dict) and "dominio" in obj:
                        usati.add(obj["dominio"].lower())
        except Exception as e:
            print(f"Skip {p}: {e}")
    print(f"Domini gia' usati: {len(usati)}")

    # --- 2. Prossimo ciclo ---
    ultimo = manifest.get("ultimo_ciclo", 0)
    prossimo = ultimo + 1
    print(f"Genero cimitero_{prossimo:04d}")

    # Seed deterministico per ciclo, cosi' puoi rigenerare lo stesso se serve
    random.seed(1000 + prossimo)

    nomi = dream.get("nomi", [])
    nick = dream.get("nickname", [])
    anime = dream.get("anime", [])
    musica = dream.get("musica", [])
    calcio = dream.get("calcio", [])
    emozioni = dream.get("emozioni", [])
    tecnologia = dream.get("tecnologia", [])
    animali = dream.get("animali_e_cose", [])
    hosting = dream.get("hosting", ["splinder.com", "digilander.libero.it", "altervista.org"])
    numeri = dream.get("numeri", ["87","88","90","01","69"])

    def pick(arr, fallback="dark"):
        if not arr:
            return fallback
        return pulisci_base(str(random.choice(arr)))

    def genera_uno() -> str:
        h = random.choice(hosting) if hosting else "splinder.com"
        numero = random.choice(numeri) if numeri else "87"
        t = random.randint(0, 9)
        if t == 0:
            base = pick(nick) + pick(nomi) + numero
        elif t == 1:
            base = pick(nomi) + pick(emozioni)
        elif t == 2:
            base = pick(anime) + numero
        elif t == 3:
            base = f"xX_{pick(nick)}_Xx"
        elif t == 4:
            base = pick(nomi) + pick(calcio) + numero
        elif t == 5:
            base = pick(emozioni) + pick(animali)
        elif t == 6:
            base = pick(tecnologia) + pick(nomi)
        elif t == 7:
            base = pick(musica) + numero
        elif t == 8:
            base = pick(nomi) + "_" + pick(animali) + numero
        else:
            base = pick(nick) + "-" + pick(emozioni) + numero

        base = pulisci_base(base)
        if "/" in h:
            # es. geocities.com/Hollywood/ -> geocities.com/Hollywood/base
            # hosting gia' contiene il quartiere
            return f"{h}/{base}"
        else:
            return f"{base}.{h}"

    # --- 3. Genera 1280 unici ---
    nuovi = []
    visti_nuovi = set()
    tentativi = 0
    # Anni pesati 2001-2009, piu' densi 2003-2006
    anni_pesati = [2001,2002,2003,2003,2004,2004,2004,2005,2005,2005,2006,2006,2007,2008,2009]
    while len(nuovi) < 1280 and tentativi < 20000:
        tentativi += 1
        d = genera_uno().lower()
        if d in usati or d in visti_nuovi:
            continue
        if len(d) < 5 or len(d) > 60:
            continue
        visti_nuovi.add(d)
        nuovi.append({
            "dominio": d,
            "ultima_cattura": random.choice(anni_pesati),
            "note": ""
        })
    print(f"Generati {len(nuovi)} nuovi, tentativi {tentativi}")
    if len(nuovi) < 1280:
        print("ATTENZIONE: non sono riuscito a generare 1280 unici, controlla dream_words.json")
        return 1

    # --- 4. Dividi in 8 chunk da 160 ---
    for chunk_idx in range(8):
        chunk = nuovi[chunk_idx*160:(chunk_idx+1)*160]
        out_path = CIMITERI_DIR / f"cimitero_{prossimo:04d}_{chunk_idx}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=2)
        print(f"Scritto {out_path.name} - {len(chunk)} domini")

    # --- 5. Aggiorna manifest ---
    manifest["ultimo_ciclo"] = prossimo
    manifest["totale_cimiteri"] = prossimo + 1
    manifest["ultimo_aggiornamento"] = f"cimitero_{prossimo:04d}"
    # Mantieni altri campi se c'erano
    with open(ROOT / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Manifest aggiornato: ultimo_ciclo={prossimo}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
