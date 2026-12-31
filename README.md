# STILL RESPONDING

*Un osservatorio di presenze marginali. / An observatory of marginal presences.*

[Italiano](#italiano) · [English](#english)

---

## Italiano

### Dove sei capitato

Sei capitato nel deposito di un osservatorio, non in un archivio morto.

Questo è il luogo dove viene costruito l'archivio pubblico. Qui ci sono i codici, i cicli generati giorno per giorno e i video.

L'archivio che puoi visitare è qui:

**https://guidodapuzzo-byte.github.io/cimitero/**

### Cos'è

Alcuni siti continuano a rispondere.

Sono pagine nate molti anni fa, rimaste ai margini del web, lontane dagli indici e dagli sguardi. Questo osservatorio non guarda solo ciò che è morto, ma ciò che continua a rispondere, ciò che resiste e ciò che forse non è mai esistito.

STILL RESPONDING è un lavoro articolato in tre forme interconnesse: un archivio, un dispositivo hardware e un video. Non sono tre lavori separati, ma tre modi di avvicinarsi alla stessa condizione: la persistenza di presenze digitali oltre il tempo e l'attenzione che le hanno prodotte.

Il progetto è nato con il nome STRING CEMETERY. È poi divenuto STILL RESPONDING.

### 1. L'archivio

Un archivio in crescita di siti marginali.

Ogni giorno una GitHub Action genera 1.280 indirizzi candidati. Gli indirizzi non vengono presi da un indice: vengono generati combinando nomi, parole, riferimenti di fandom, nomi di band e numeri — i materiali con cui un tempo venivano nominati i siti personali — sulle vecchie piattaforme di hosting che un tempo ospitavano quelle pagine.

Poi vengono controllati. All'inizio lo facevo uno a uno, ma le attese si accumulavano, quelli che non rispondevano in modo chiaro restavano in sospeso e la notte non bastava più a controllarli tutti. Adesso l'archivio tiene aperte più attese insieme, con un limite per piattaforma, perché non voglio nemmeno bussare troppo forte. Chi risponde entra in appendice. Chi è finito davvero viene lasciato andare. Chi non risponde, o risponde male, non lo dichiaro morto subito: resta in attesa per qualche ciclo, poi se continua a non rispondere viene scartato. Non è una cosa precisa, a volte una piattaforma blocca e sembra tutto morto anche se non lo è, per questo preferisco aspettare.

La macchina invece continua a chiedere un indirizzo alla volta. Quello non è cambiato.

Il numero 1.280 indica la dimensione di ogni ciclo quotidiano di ricerca, non la dimensione totale dell'archivio. L'archivio cresce nel tempo, un ciclo alla volta.

Il repository non è semplicemente un backend tecnico: rende visibile il processo, conservando i risultati accumulati e l'infrastruttura attraverso cui vengono trovati.

L'archivio è liberamente accessibile. Ogni indirizzo può essere visitato. I siti non vengono toccati, solo visitati.

### 2. La macchina

Un piccolo dispositivo hardware, costruito attorno a un ESP32-C3 e a un display TFT da 1,8 pollici, conduce un'osservazione autonoma e in tempo reale dell'archivio.

Legge il ciclo corrente dal file `manifest.json` e recupera la lista corrispondente di 1.280 domini candidati. Poi li controlla autonomamente, uno a uno, applicando una propria verifica soft-404: una risposta HTTP 200 non è sufficiente; la pagina deve essere effettivamente accessibile e consultabile.

Ogni dominio lascia una traccia sul display, mentre un contatore registra il numero di pagine effettivamente accessibili. Il contatore è contrassegnato dalla parola REALE (per esempio, REALE 875/1280).

Il processo è sequenziale e avviene nel tempo fisico. Il suo avanzamento viene salvato, permettendo alla macchina di riprendere dal punto in cui si era fermata dopo essere stata spenta.

Il dispositivo non scrive su GitHub né modifica l'archivio pubblico. Il server aggiorna l'archivio in modo indipendente, mentre il dispositivo hardware conduce la propria osservazione degli stessi domini.

La macchina non è una dashboard che mostra un risultato già stabilito. È un osservatore autonomo: una presenza fisica che interroga lentamente la rete, un indirizzo alla volta.

L'archivio conserva i risultati di una ricerca. La macchina ripete la domanda.

### 3. Il video

La terza parte è un video di 2 minuti e 27 secondi, costruito a partire da 64 screenshot raccolti dall'archivio.

Blog personali, fan page, piccoli siti commerciali, fotografie, pagine vuote, identità incompiute. Lingue diverse, periodi diversi, frammenti diversi di vita online.

Alle 23:03 qualcuno ha cominciato a bussare a quarantanove porte. Non cercava i proprietari. Cercava una risposta.

Il video si chiude su una pagina il cui messaggio, in cinese, dice: «Qui non ci sono articoli!» La pagina è ancora lì.

- Video (italiano): https://guidodapuzzo-byte.github.io/cimitero/still-responding-it.mp4
- Video (inglese): https://guidodapuzzo-byte.github.io/cimitero/still-responding-en.mp4

L'archivio raccoglie tracce. La macchina ne interroga la persistenza. Il video incontra gli spazi e i frammenti rimasti.

Una civiltà aveva imparato a pubblicare. Non aveva imparato a spegnere.

Da qualche parte, una pagina sta ancora caricando.

La permanenza è involontaria.

Still responding.

### Struttura del repository

- `index.html` — la pagina pubblica dell'archivio
- `APPENDICE.md` — la lista dei domini che continuano a rispondere
- `incerti.json` — quelli in attesa, non ancora vivi e non ancora morti
- `registro-cicli.json` — l'ultimo ciclo applicato, per non fare le cose due volte
- `manifest.json` — il ciclo corrente letto dalla macchina
- `cimiteri/` — i cicli generati giorno per giorno
- `scripts/` — i codici che generano, aggiornano e puliscono l'archivio
- `dream_words.json`, `dream_words_en.json` — le parole che generano i nomi da cercare
- `still-responding-it.mp4`, `still-responding-en.mp4` — il video, in italiano e in inglese
- `.github/` — l'automazione quotidiana

— Nymorix
(Guido D'Apuzzo)

---

## English

### Where you have landed

You have landed in the depot of an observatory, not in a dead archive.

This is where the public archive is built. Here are the code, the cycles generated day by day, and the videos.

The archive you can visit is here:

**https://guidodapuzzo-byte.github.io/cimitero/**

### What it is

Some websites keep responding.

They are pages born many years ago, left at the margins of the web, far from indexes and gazes. This observatory does not only look at what has died, but at what keeps responding, what resists, and what perhaps never existed.

STILL RESPONDING is a work articulated in three interconnected forms: an archive, a hardware device, and a video. They are not three separate works, but three ways of approaching the same condition: the persistence of digital presences beyond the time and attention that originally produced them.

The project began under the name STRING CEMETERY. It has since become STILL RESPONDING.

### 1. The archive

A growing archive of marginal websites.

Every day, a GitHub Action generates 1,280 candidate addresses. The addresses are not taken from an index: they are generated by combining names, words, fandom references, band names and numbers — the materials from which personal pages were once named — across the old hosting platforms where such pages once lived.

Then they are checked. At first I did it one by one, but the waits kept piling up, the ones that did not answer clearly stayed pending, and the night was no longer enough to check them all. Now the archive keeps several waits open at the same time, with a limit for each platform, because I do not want to knock too hard either. Those that respond enter the appendix. Those that are really finished are let go. Those that do not answer, or answer badly, I do not declare dead right away: they stay waiting for a few cycles, then if they still do not answer they are discarded. It is not a precise thing, sometimes a platform blocks and everything looks dead even if it is not, that is why I prefer to wait.

The machine, instead, keeps asking one address at a time. That has not changed.

The number 1,280 refers to the size of each daily search cycle, not to the total size of the archive. The archive grows over time, one cycle at a time.

The repository is not simply a technical backend: it makes the process visible, preserving the accumulated results and the infrastructure through which they are found.

The archive is freely accessible. Every address can be visited. The sites are not touched, only visited.

### 2. The machine

A small hardware device, built around an ESP32-C3 and a 1.8-inch TFT display, performs an independent, live observation of the archive.

It reads the current cycle from the archive's `manifest.json` file and retrieves the corresponding list of 1,280 candidate domains. It then checks them autonomously, one by one, applying its own soft-404 verification: an HTTP 200 response is not enough; the page must be genuinely accessible and viewable.

Each domain leaves a trace on the display, while a counter records the number of genuinely accessible pages. The counter is labelled REALE (for example, REALE 875/1280).

The process is sequential and takes place in physical time. Its progress is saved, allowing the machine to resume from where it stopped after being switched off.

The device does not write to GitHub or modify the public archive. The server independently updates the archive, while the hardware device conducts its own observation of the same domains.

The machine is not a dashboard displaying an already established result. It is an autonomous observer: a physical presence that slowly interrogates the network, one address at a time.

The archive preserves the results of a search. The machine repeats the question.

### 3. The video

The third part is a 2:27-minute video built from 64 screenshots collected from the archive.

Personal blogs, fan pages, small commercial websites, photographs, empty pages, unfinished identities. Different languages, different periods, different fragments of online life.

At 23:03, someone began knocking on forty-nine doors. They were not looking for the owners. They were looking for a reply.

The video ends on a page whose message, in Chinese, reads: "There are no articles here!" The page is still there.

- Video (English): https://guidodapuzzo-byte.github.io/cimitero/still-responding-en.mp4
- Video (Italian): https://guidodapuzzo-byte.github.io/cimitero/still-responding-it.mp4

The archive collects traces. The machine questions their persistence. The video encounters the spaces and fragments left behind.

A civilization had learned how to publish. It had not learned how to switch off.

Somewhere, a page is still loading.

The permanence is involuntary.

Still responding.

### Repository structure

- `index.html` — the public archive page
- `APPENDICE.md` — the list of domains that keep responding
- `incerti.json` — the ones still waiting, not yet alive and not yet dead
- `registro-cicli.json` — the last cycle applied, so things are not done twice
- `manifest.json` — the current cycle read by the machine
- `cimiteri/` — the cycles generated day by day
- `scripts/` — the code that generates, updates and cleans the archive
- `dream_words.json`, `dream_words_en.json` — the words that generate the names to search for
- `still-responding-en.mp4`, `still-responding-it.mp4` — the video, in English and Italian
- `.github/` — the daily automation

— Nymorix
(Guido D'Apuzzo)
