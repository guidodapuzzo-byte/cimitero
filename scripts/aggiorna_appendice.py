# aggiorna_appendice.py — cancello di ingresso.
#
# Verifica candidati nuovi + incerti in attesa, tre stati:
# - VIVO -> entra in APPENDICE, in fondo, nell'ordine della coda.
# - MORTO CERTO -> scartato.
# - INCERTO -> resta in incerti.json, ricontrollato ai cicli
#   successivi, scartato dopo 7 cicli incerti consecutivi.
#
# Applicazione una sola volta per ciclo (registro-cicli.json):
# rieseguire non duplica ingressi ne' incrementa due volte i
# tentativi. Con --dry-run verifica e scrive solo la proposta in
# dryrun/, senza toccare l'archivio. Con --risultati applica
# risultati gia' verificati (dal checkpoint o da un dry-run),
# senza riverificare.

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archivio
from verifica import verifica_coda


def raccogli_candidati(numero):
    candidati = []
    for path in sorted(glob.glob(f"cimiteri/cimitero_{numero:04d}_*.json")):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("urls", []):
            url = str(item).strip()
            if not url.startswith("http"):
                url = "https://" + url
            candidati.append(url)
    return candidati


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ciclo", type=int, default=None,
                        help="ciclo da verificare (default: manifest ultimo_ciclo)")
    parser.add_argument("--dry-run", action="store_true",
                        help="verifica e scrive la proposta in dryrun/, non applica")
    parser.add_argument("--risultati", default=None,
                        help="file JSON di risultati gia' verificati da applicare")
    args = parser.parse_args()

    if args.ciclo is None:
        with open("manifest.json", encoding="utf-8") as f:
            ciclo = json.load(f)["ultimo_ciclo"]
    else:
        ciclo = args.ciclo

    registro = archivio.leggi_registro()
    if archivio.gia_applicato(registro, "verifica", ciclo) and not args.dry_run:
        print(f"Verifica ciclo {ciclo}: gia' applicata, niente da fare")
        return

    testo, _intro, urls = archivio.leggi_appendice()
    esistenti = {archivio.chiave(u) for u in urls}
    incerti = archivio.leggi_incerti()
    candidati = raccogli_candidati(ciclo)
    if len(candidati) != 1280 or len({archivio.chiave(u) for u in candidati}) != 1280:
        raise archivio.ArchivioNonValido(
            f"candidati ciclo {ciclo}: {len(candidati)} "
            f"({len({archivio.chiave(u) for u in candidati})} unici), attesi 1280 unici")

    coda = {}
    for url, info in incerti.items():
        if archivio.chiave(url) not in esistenti:
            coda[url] = info
    nuovi = 0
    chiavi_coda = {archivio.chiave(u) for u in coda}
    for url in candidati:
        if archivio.chiave(url) not in esistenti and archivio.chiave(url) not in chiavi_coda:
            coda[url] = {"tentativi": 0, "primo_ciclo": ciclo}
            chiavi_coda.add(archivio.chiave(url))
            nuovi += 1

    if args.risultati:
        with open(args.risultati, encoding="utf-8") as f:
            risultati = {u: tuple(v) for u, v in json.load(f).items()}
        mancanti = [u for u in coda if u not in risultati]
        if mancanti:
            raise archivio.ArchivioNonValido(
                f"risultati incompleti: mancano {len(mancanti)} indirizzi della coda")
        statistiche_verifica = {"coda": len(coda), "da_file": args.risultati}
    else:
        checkpoint = f"checkpoint-verifica-{ciclo}.json"
        esiti, statistiche_verifica = verifica_coda(list(coda), checkpoint=checkpoint)
        risultati = {u: (s, m) for u, s, m in esiti}

    promossi, restano, stats = archivio.applica_verifica(
        urls, incerti, coda, risultati, ciclo)
    nuovi_urls = urls + promossi
    archivio.valida(nuovi_urls, restano, ciclo)

    nuovo_testo = testo
    if promossi:
        if not nuovo_testo.endswith("\n"):
            nuovo_testo += "\n"
        nuovo_testo += "".join(u + "\n" for u in promossi)
    riepilogo = {
        "ciclo": ciclo,
        "candidati_nuovi_in_coda": nuovi,
        "coda_verificata": len(coda),
        **stats,
        "appendice_prima": len(urls),
        "appendice_dopo": len(nuovi_urls),
        "incerti_prima": len(incerti),
        "verifica": statistiche_verifica,
        "promossi": promossi,
    }

    if args.dry_run:
        os.makedirs("dryrun", exist_ok=True)
        archivio.scrivi_atomico("dryrun/APPENDICE.md", nuovo_testo)
        archivio.scrivi_atomico(
            "dryrun/incerti.json",
            json.dumps(restano, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        archivio.scrivi_atomico(
            "dryrun/risultati-verifica.json",
            json.dumps({u: list(risultati[u]) for u in coda},
                       ensure_ascii=False, sort_keys=True))
        archivio.scrivi_atomico(
            "dryrun/riepilogo-verifica.json",
            json.dumps(riepilogo, ensure_ascii=False, indent=2))
        print(f"DRY-RUN ciclo {ciclo}: {stats['promossi']} promossi, "
              f"{stats['scartati_morti_certi']} morti certi, "
              f"{stats['scartati_scaduti']} scaduti, {stats['in_attesa']} in attesa. "
              f"Proposta in dryrun/, archivio non toccato")
        return

    archivio.scrivi_atomico(archivio.APPENDICE, nuovo_testo)
    archivio.scrivi_atomico(
        archivio.INCERTI,
        json.dumps(restano, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    registro = archivio.segna_applicato(
        registro, "verifica", ciclo, nuovo_testo, restano)
    archivio.scrivi_atomico(
        archivio.REGISTRO, json.dumps(registro, ensure_ascii=False, indent=2) + "\n")
    # Promossi di stanotte: la pulizia della stessa notte li salta,
    # verificati vivi poche ore fa. File locale del run, mai committato.
    with open("promossi-oggi.txt", "w", encoding="utf-8") as f:
        for url in promossi:
            f.write(url + "\n")
    checkpoint = f"checkpoint-verifica-{ciclo}.json"
    if os.path.exists(checkpoint):
        os.remove(checkpoint)
    archivio.commit_fase(
        [archivio.APPENDICE, archivio.INCERTI, archivio.REGISTRO],
        f"Ciclo {ciclo}: ingresso in appendice")
    print(f"Ingresso ciclo {ciclo}: {nuovi} candidati nuovi, coda {len(coda)}, "
          f"{stats['promossi']} promossi, "
          f"{stats['scartati_morti_certi'] + stats['scartati_scaduti']} scartati, "
          f"{stats['in_attesa']} in attesa, appendice {len(nuovi_urls)}")
    print(json.dumps(statistiche_verifica, ensure_ascii=False))


if __name__ == "__main__":
    main()
