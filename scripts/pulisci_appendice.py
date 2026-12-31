# pulisci_appendice.py — pulizia di APPENDICE, tre stati.
#
# Toglie solo i morti certi (404/410, typo wordpress, frasi di
# piattaforma su pagina corta, DNS inesistente, supereva) e i
# duplicati. Timeout, 403, 429, 5xx non sono una morte: l'indirizzo
# resta. Nel dubbio si tiene.
#
# Applicazione una sola volta per ciclo (registro-cicli.json);
# --forza per la pulizia manuale fuori dal ciclo notturno.
# --dry-run scrive la proposta in dryrun/ senza toccare l'archivio.
# --risultati applica risultati gia' verificati, senza riverificare.
# Se le uscite in una notte superano la soglia di sanita', non si
# scrive nulla: un blocco massiccio non deve diventare un'ecatombe.

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archivio
from verifica import verifica_coda


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ciclo", type=int, default=None,
                        help="ciclo di riferimento (default: manifest ultimo_ciclo)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--risultati", default=None)
    parser.add_argument("--forza", action="store_true",
                        help="applica anche se la pulizia di questo ciclo e' gia' segnata")
    args = parser.parse_args()

    if args.ciclo is None:
        with open("manifest.json", encoding="utf-8") as f:
            ciclo = json.load(f)["ultimo_ciclo"]
    else:
        ciclo = args.ciclo

    registro = archivio.leggi_registro()
    if archivio.gia_applicato(registro, "pulizia", ciclo) \
            and not args.forza and not args.dry_run:
        print(f"Pulizia ciclo {ciclo}: gia' applicata, niente da fare")
        return

    _testo, intro, urls = archivio.leggi_appendice()
    promossi_oggi = []
    if os.path.exists("promossi-oggi.txt"):
        with open("promossi-oggi.txt", encoding="utf-8") as f:
            promossi_oggi = [r.strip() for r in f if r.strip()]
    promossi_chiavi = {archivio.chiave(u) for u in promossi_oggi}
    da_verificare = [u for u in urls if archivio.chiave(u) not in promossi_chiavi]

    if args.risultati:
        with open(args.risultati, encoding="utf-8") as f:
            risultati = {u: tuple(v) for u, v in json.load(f).items()}
        mancanti = [u for u in da_verificare if u not in risultati]
        if mancanti:
            raise archivio.ArchivioNonValido(
                f"risultati incompleti: mancano {len(mancanti)} indirizzi")
        statistiche_verifica = {"coda": len(da_verificare), "da_file": args.risultati}
    else:
        checkpoint = f"checkpoint-pulizia-{ciclo}.json"
        esiti, statistiche_verifica = verifica_coda(
            da_verificare, checkpoint=checkpoint)
        risultati = {u: (s, m) for u, s, m in esiti}

    tenuti, stats = archivio.applica_pulizia(urls, risultati, promossi_oggi)
    incerti = archivio.leggi_incerti()
    archivio.valida(tenuti, incerti, ciclo)
    nuovo_testo = intro + "\n\n" + "".join(u + "\n" for u in tenuti)
    riepilogo = {
        "ciclo": ciclo,
        "appendice_prima": len(urls),
        **stats,
        "verifica": statistiche_verifica,
    }

    if args.dry_run:
        os.makedirs("dryrun", exist_ok=True)
        archivio.scrivi_atomico("dryrun/APPENDICE-pulita.md", nuovo_testo)
        archivio.scrivi_atomico(
            "dryrun/risultati-pulizia.json",
            json.dumps({u: list(risultati[u]) for u in da_verificare},
                       ensure_ascii=False, sort_keys=True))
        archivio.scrivi_atomico(
            "dryrun/riepilogo-pulizia.json",
            json.dumps(riepilogo, ensure_ascii=False, indent=2))
        print(f"DRY-RUN pulizia ciclo {ciclo}: {stats['tenuti']} tenuti, "
              f"{stats['morti_certi_tolti']} morti certi, "
              f"{stats['duplicati_tolti']} duplicati. Archivio non toccato")
        return

    archivio.scrivi_atomico(archivio.APPENDICE, nuovo_testo)
    registro = archivio.segna_applicato(
        registro, "pulizia", ciclo, nuovo_testo, incerti)
    archivio.scrivi_atomico(
        archivio.REGISTRO, json.dumps(registro, ensure_ascii=False, indent=2) + "\n")
    checkpoint = f"checkpoint-pulizia-{ciclo}.json"
    if os.path.exists(checkpoint):
        os.remove(checkpoint)
    archivio.commit_fase(
        [archivio.APPENDICE, archivio.REGISTRO],
        f"Ciclo {ciclo}: pulizia appendice")
    print(f"Pulito ciclo {ciclo}: {stats['tenuti']} tenuti "
          f"({stats['incerti_tenuti']} incerti), "
          f"{stats['morti_certi_tolti']} morti certi tolti, "
          f"{stats['duplicati_tolti']} duplicati tolti, da {len(urls)}")
    print(json.dumps(statistiche_verifica, ensure_ascii=False))


if __name__ == "__main__":
    main()
