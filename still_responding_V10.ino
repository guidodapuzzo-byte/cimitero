/*
 * ============================================================
 *  STILL RESPONDING - V10 ORIZZONTALE
 * ============================================================
 *  ESP32-C3 + TFT 1.8" 128x160
 *  Griglia 40 x 32 - ORIZZONTALE 160x128, ogni cella 4 x 4
 *
 *  LOGICA:
 *  - Ciclo da 1280 verifiche, circa 21 ore
 *  - Solo 10 pixel attivi lampeggianti + i vivi che respirano
 *  - Quando arriva l'11esimo, il più vecchio diventa traccia
 *  - Tracce: puntini 2x2, fissi, poco contrastati, non lampeggiano
 *  - Vivi (V10): respirano lentissimi e sfasati, poi si quietano
 *    in traccia ferma distinta fino a fine ciclo.
 *    Permanenza, non urgenza: l'osservatore non declama.
 *  - Stringa: typewriter 220ms, trattino basso _, 30 sec visibile
 *  - Ogni 10 min: mostra a caso un vivo già trovato, con "• "
 *  - Flash fine ciclo: teal complementare, non bianco
 *  - Testo stringa: grigio-teal complementare, basso contrasto
 *
 *  V9: legge chunk nel formato nuovo {"urls":[...]} e nel vecchio [{"dominio":...}]
 *  V9: schermo ruotato di 180 gradi, setRotation(3)
 *
 *  DOVE MODIFICARE: cerca il tag [MODIFICA]
 * ============================================================
 */

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include <Preferences.h>
#include <SPI.h>
#include <LittleFS.h>

// ------------------------------------------------------------
// [MODIFICA] - CONFIG WiFi e GitHub
// ------------------------------------------------------------
const char* WIFI_SSID = "NOME_HOTSPOT_O_WIFI"; // [MODIFICA] inserisci il tuo
const char* WIFI_PASS = "PASSWORD_WIFI";       // [MODIFICA] inserisci la tua, non pubblicarla


const char* GITHUB_USER   = "guidodapuzzo-byte";
const char* GITHUB_REPO   = "cimitero";
const char* GITHUB_BRANCH = "main";

// [MODIFICA] - Tempo tra una verifica e l'altra
// 60000 = reale, circa 21 ore per 1280
// 5000  = test veloce
const unsigned long CHECK_INTERVAL_MS = 60000;

// [MODIFICA] - Velocità macchina da scrivere
// 220 = lento, come piace a te. Più alto = più lento
const int TIPO_MS = 220;

// [MODIFICA] - Quanto resta visibile la stringa
// dopo aver finito di scrivere
// 30000 = 30 sec. Per 15 sec metti 15000
const unsigned long SITO_MOSTRATO_MS = 30000;

// [MODIFICA] - Quanti pixel attivi lampeggiano insieme
// 10 = minimale. Per 12 metti 12
const int MAX_ATTIVI = 10;

// [MODIFICA] - Ogni quanto mostrare un vivo già trovato
// 600000 = ogni 10 minuti
const unsigned long INTERVALLO_FANTASMA_MS = 600000;

// ------------------------------------------------------------
// [MODIFICA] V10 - RESPIRO E QUIETE DEI VIVI
// Il vivo appena trovato non lampeggia: respira lentissimo,
// sfasato rispetto agli altri, tra un livello quieto e una
// breve fase più chiara. Dopo TEMPO_QUIETE_VIVO_MS si quieta
// in traccia ferma 2x2 fino a fine ciclo.
// Permanenza, non urgenza.
// ------------------------------------------------------------
// Periodo del respiro: 10000 = 10 secondi
const unsigned long PERIODO_RESPIRO_VIVO_MS = 10000;
// Fase chiara: circa il 15% del periodo, il resto livello quieto
const int DUTY_RESPIRO_VIVO_PERCENT = 15;
// Dopo quanto il vivo si quieta: 2 ore
// Per 1 ora: (1UL * 60 * 60 * 1000). Per 30 min: (30UL * 60 * 1000)
const unsigned long TEMPO_QUIETE_VIVO_MS = (2UL * 60 * 60 * 1000);

// ------------------------------------------------------------
// PIN TFT 1.8"
// VCC -> 3V3, GND -> GND
// CS 7, RST 2, A0/DC 3, SDA 6, SCK 4, LED 10 o 3V3
// ------------------------------------------------------------
#define TFT_SCK  4
#define TFT_MOSI 6
#define TFT_MISO 5
#define TFT_CS   7
#define TFT_DC   3
#define TFT_RST  2
#define TFT_BL   10

Adafruit_ST7735 tft = Adafruit_ST7735(TFT_CS, TFT_DC, TFT_RST);
Preferences prefs;

// ------------------------------------------------------------
// GRIGLIA
// ------------------------------------------------------------
const int GRID_W = 40; // orizzontale: 40 colonne
const int GRID_H = 32; // orizzontale: 32 righe
const int CELL = 4;
const int COLOR_SIZE = 3;

// ------------------------------------------------------------
// STATI DEI PIXEL
// ------------------------------------------------------------
enum Stato : uint8_t {
  NON_CONTROLLATO = 0,
  MORTO_VERO      = 1,
  PARCHEGGIATO    = 2,
  FANTASMA_VIVO   = 3,
  SOGNATO         = 4,
  SOGNATO_MORTO   = 5
};

// ------------------------------------------------------------
// PALETTE - [MODIFICA] qui cambi i colori
// Rosa antico arancio = morto, bianco caldo = vivo
// Testo = grigio-teal complementare spento del rosa
// ------------------------------------------------------------
#define C_NERO               0x0000
#define C_GRIGLIA            0x20E2

#define C_ROSA_ANTICO        0xFC6D  // morto vero, acceso
#define C_ROSA_ANTICO_TENUE  0x9AA8  // parcheggiato
#define C_ROSA_ANTICO_OFF    0x5144  // morto, fase OFF lampeggio
#define C_BIANCO_CALDO       0xFF5A  // vivo, breve fase chiara del respiro
#define C_BIANCO_OFF         0x6AEA  // vivo, livello quieto del respiro (mai spento)
#define C_SOGNATO           0xCCF3  // Antique Pink #C99D9D - sognato
#define C_VIOLA_ANTICO       0xAAE9  // sognato morto
#define C_VIOLA_OFF          0x5144

// [MODIFICA] Colore testo stringa in basso
#define C_TXT                0x7D54  // grigio-teal #7FA8A0

// [MODIFICA] Flash fine ciclo, stesso colore del testo
#define C_FLASH_TEAL         0x7D54

// [MODIFICA] Tracce: colori permanenti, poco contrastati
// Sono i pixel già chiamati che non lampeggiano più
#define C_TRACCIA_MORTO         0x6BD1  // Blu Monitor Spento #6B7A8D - nuova traccia morto
#define C_TRACCIA_PARCHEGGIATO  0x8C0E  // Cenere Calda #8A8375 - nuova traccia parcheggiato
#define C_TRACCIA_SOGNATO       0x8C0E  // Cenere Calda #8A8375 - nuova traccia sognato
#define C_TRACCIA_SOGNATO_MORTO 0x6BD1  // Blu Monitor Spento #6B7A8D - nuova traccia sognato morto
#define C_TRACCIA_VIVO          0xB450  // Old Rose Spento #B08A82 - vivo quietato: più luminosa e calda delle tracce morte, distinta senza declamare

// ------------------------------------------------------------
// MEMORIA GRIGLIA
// ------------------------------------------------------------
uint8_t griglia[32][40];
bool    blinkOn[32][40];
bool    isTraccia[32][40];
unsigned long natoPixel[32][40];

int codaAttiviX[MAX_ATTIVI];
int codaAttiviY[MAX_ATTIVI];
int nAttivi = 0;

// Vivi trovati in questo ciclo, per mostrarli a caso
String aliveDomains[30];
int nAlive = 0;
unsigned long ultimoMostraFantasma = 0;
bool mostraFantasmaAttivo = false;

unsigned long ultimoBlink = 0;

// ------------------------------------------------------------
// LISTE DA GITHUB
// ------------------------------------------------------------
const int CHUNK_SIZE = 160;
const int TOTALE_TOMBE = 1280;

String lista_domains[160];
int    lista_anni[160];

int chunk_corrente_caricato = -1;
int ciclo_corrente = 0;
int indice_corrente = 0;
int ultimo_ciclo_disponibile = 0;

unsigned long ultimo_check = 0;

// --- STANDBY WiFi [MODIFICA] ---
// Se cade il WiFi, ferma tutto e tieni i pixel come sono
bool inStandbyWiFi = false;
unsigned long ultimoTentativoWiFi = 0;
const unsigned long RETRY_WIFI_MS = 5000; // riprova ogni 5 sec
int ordine[1280];

// Parole per i sogni
String dream_nomi[60];       int n_nomi = 0;
String dream_nick[60];       int n_nick = 0;
String dream_anime[60];      int n_anime = 0;
String dream_musica[60];     int n_musica = 0;
String dream_calcio[60];     int n_calcio = 0;
String dream_emozioni[60];   int n_emozioni = 0;
String dream_tecnologia[60]; int n_tecnologia = 0;
String dream_animali[60];    int n_animali = 0;
String dream_hosting[15];    int n_hosting = 0;
String dream_numeri[30];     int n_numeri = 0;

// ------------------------------------------------------------
// BARRA IN BASSO - macchina da scrivere
// Barra da y=144 a 160, alta 16px, con respiro
// ------------------------------------------------------------
const int BAR_Y0 = 112; // orizzontale: 128-16
const int BAR_H  = 16;

String sitoCorrente = "";
int sitoCharIdx = 0;
unsigned long ultimoTipo = 0;
unsigned long sitoMostratoFino = 0;
bool sitoAttivo = false;
int sitoScrollOffset = 0;
bool cursoreAcceso = true;
unsigned long ultimoCursore = 0;

// ============================================================
// COLORI PER STATO
// ============================================================
uint16_t coloreBrightPerStato(Stato s) {
  switch (s) {
    case MORTO_VERO:      return C_ROSA_ANTICO;
    case PARCHEGGIATO:    return C_ROSA_ANTICO_TENUE;
    case FANTASMA_VIVO:   return C_BIANCO_CALDO;
    case SOGNATO:         return C_SOGNATO;
    case SOGNATO_MORTO:   return C_VIOLA_ANTICO;
    default:              return C_NERO;
  }
}

uint16_t coloreDimPerStato(Stato s) {
  switch (s) {
    case MORTO_VERO:      return C_ROSA_ANTICO_OFF;
    case PARCHEGGIATO:    return C_ROSA_ANTICO_OFF;
    case FANTASMA_VIVO:   return C_BIANCO_OFF;
    case SOGNATO:         return C_SOGNATO;
    case SOGNATO_MORTO:   return C_VIOLA_OFF;
    default:              return C_NERO;
  }
}

// Colore traccia fissa, per stato
uint16_t coloreTracciaPerStato(Stato s) {
  switch (s) {
    case MORTO_VERO:      return C_TRACCIA_MORTO;
    case FANTASMA_VIVO:   return C_TRACCIA_VIVO;
    case PARCHEGGIATO:    return C_TRACCIA_PARCHEGGIATO;
    case SOGNATO:         return C_TRACCIA_SOGNATO;
    case SOGNATO_MORTO:   return C_TRACCIA_SOGNATO_MORTO;
    default:              return C_TRACCIA_MORTO;
  }
}

// ------------------------------------------------------------
// RITMI LAMPEGGIO
// [MODIFICA] qui cambi le velocità di lampeggio
// ------------------------------------------------------------
unsigned long periodoLampeggio(Stato s) {
  switch (s) {
    case MORTO_VERO:      return 2500; // lento
    case PARCHEGGIATO:    return 5000; // lentissimo
    case FANTASMA_VIVO:   return PERIODO_RESPIRO_VIVO_MS; // respiro lentissimo, non lampeggio
    case SOGNATO:         return 1000; // medio
    case SOGNATO_MORTO:   return 1500; // medio lento
    default:              return 0;
  }
}

// Ogni pixel ha inizio diverso, mai in sincrono
int offsetSfalsato(int x, int y, unsigned long periodo) {
  long v = (long)x * 53 + (long)y * 97 + (long)x * y * 17;
  if (periodo == 0) return 0;
  return v % periodo;
}

// V10: il vivo è in fase chiara solo per una piccola parte
// del periodo; il resto sta al livello quieto, mai spento.
bool vivoInFaseChiara(int x, int y, unsigned long ora) {
  unsigned long periodo = PERIODO_RESPIRO_VIVO_MS;
  int offset = offsetSfalsato(x, y, periodo);
  unsigned long faseChiara = periodo * DUTY_RESPIRO_VIVO_PERCENT / 100;
  return ((ora + offset) % periodo) < faseChiara;
}

// ============================================================
// GESTIONE 10 ATTIVI + TRACCE
// ============================================================
void diventaTraccia(int x, int y) {
  if (x < 0 || x >= GRID_W) return;
  if (y < 0 || y >= GRID_H) return;

  Stato s = (Stato)griglia[y][x];
  // V10: anche il vivo diventa traccia, quando si quieta.
  if (s == NON_CONTROLLATO) return;

  isTraccia[y][x] = true;
  blinkOn[y][x] = false;

  int px = x * CELL;
  int py = y * CELL;
  uint16_t c = coloreTracciaPerStato(s);

  tft.fillRect(px, py, CELL, CELL, C_GRIGLIA);
  // Traccia: puntino 2x2 centrato, poco contrastato
  tft.fillRect(px + 1, py + 1, 2, 2, c);
}

void aggiungiAttivo(int x, int y, Stato s) {
  natoPixel[y][x] = millis(); // <-- nascita, una sola volta, qui
  // Vivi: non entrano nella coda dei 10. Respirano lentissimi
  // e si quietano per età in aggiornaLampeggio().
  if (s == FANTASMA_VIVO) {
    // Forza il primo ridisegno al livello giusto del respiro.
    blinkOn[y][x] = !vivoInFaseChiara(x, y, natoPixel[y][x]);
    return;
  }
  if (s == NON_CONTROLLATO) return;

  // Se già in coda, non duplicare
  for (int i = 0; i < nAttivi; i++) {
    if (codaAttiviX[i] == x && codaAttiviY[i] == y) return;
  }

  // Coda piena: il più vecchio diventa traccia
  if (nAttivi >= MAX_ATTIVI) {
    int ox = codaAttiviX[0];
    int oy = codaAttiviY[0];
    diventaTraccia(ox, oy);

    for (int i = 0; i < MAX_ATTIVI - 1; i++) {
      codaAttiviX[i] = codaAttiviX[i + 1];
      codaAttiviY[i] = codaAttiviY[i + 1];
    }
    nAttivi = MAX_ATTIVI - 1;
  }

  codaAttiviX[nAttivi] = x;
  codaAttiviY[nAttivi] = y;
  nAttivi++;
}

// ============================================================
// DISEGNO PIXEL
// Attivi: 4x4 pieni, più grandi
// Tracce: 2x2, piccole
// Spenti: 3x3 neri
// ============================================================
// STILL RESPONDING - PIXEL CHE INVECCHIA - VERS. CON 3 COLORI ANALOG
// Niente più verde terminale, solo palette 1968-1978

#define TEMPO_2x2  (8UL * 60 * 1000)   // dopo 8 min: da 3x3 a 2x2
#define TEMPO_1x1  (30UL * 60 * 1000)  // dopo 30 min: da 2x2 a 1x1

// Colori fissi - Analog Future, basso contrasto
// Attivo = Old Rose Spento, Sogno = Cenere Calda, Morto = Blu Monitor Spento
#define COL_VIVO   tft.color565(176, 138, 130) // #B08A82 - Old Rose Spento
#define COL_SOGNO  tft.color565(138, 131, 117) // #8A8375 - Cenere Calda
#define COL_MORTO  tft.color565(107, 122, 141) // #6B7A8D - Blu Monitor Spento

// Sostituisce la vecchia disegnapixelConStato
// tipo: 0 = morto, 1 = attivo/vivo, 2 = bianco/sogno
// nato: millis() quando hai trovato il sito
// isRecente: true se è tra gli ultimi 10 arrivati
void disegnaPixelConStato(int xx, int yy, int s, bool blinkOn, unsigned long nato) {
  int x = xx * 4;
  int y = yy * 4;
  unsigned long eta = millis() - nato;

  // s qui e' Stato vero: 1=MORTO_VERO, 2=PARCHEGGIATO, 3=FANTASMA_VIVO, 4=SOGNATO, 5=SOGNATO_MORTO
  // Mappatura corretta sui 3 colori Analog, niente verde
  uint16_t col;
  bool isVivo = (s == FANTASMA_VIVO);
  bool isSogno = (s == SOGNATO);
  if (isVivo) col = COL_VIVO;
  else if (isSogno) col = COL_SOGNO;
  else col = COL_MORTO;

  int dim = 3;
  bool deveLampeggiare = false;
  int intervalloBlink = 900;

  if (isVivo) {
    // V10: qui solo il disegno iniziale, fermo. Il respiro
    // lentissimo e la quiete li governa aggiornaLampeggio().
    deveLampeggiare = false;
    if (eta < TEMPO_2x2) dim = 3;
    else dim = 2;
  } else {
    if (eta < TEMPO_2x2) {
      dim = 3;
      deveLampeggiare = blinkOn;
      intervalloBlink = (isSogno) ? 900 : 1400;
    } else if (eta < TEMPO_1x1) {
      dim = 2;
      deveLampeggiare = false;
    } else {
      dim = 1;
      deveLampeggiare = false;
    }
  }

  tft.fillRect(x, y, 4, 4, C_GRIGLIA);
  tft.fillRect(x, y, COLOR_SIZE, COLOR_SIZE, C_NERO);

  if (deveLampeggiare) {
    bool acceso = (millis() / intervalloBlink) % 2 == 0;
    if (!acceso) return;
  }

  if (dim == 3) {
    tft.fillRect(x + 1, y + 1, 3, 3, col);
  } else if (dim == 2) {
    tft.fillRect(x + 1, y + 1, 2, 2, col);
  } else {
    tft.drawPixel(x + 2, y + 2, col);
  }
}

// ============================================================
// FUNZIONI MANCANTI - aggiunte per far compilare, resto invariato
// ============================================================
// Disegna griglia vuota - chiamata da setup() e loop()
void disegnaGrigliaVuota() {
  tft.fillScreen(C_NERO);
  for (int y = 0; y < GRID_H; y++) {
    for (int x = 0; x < GRID_W; x++) {
      griglia[y][x] = NON_CONTROLLATO;
      blinkOn[y][x] = false;
      isTraccia[y][x] = false;
      natoPixel[y][x] = 0;
    }
  }
  nAttivi = 0;
  for (int y = 0; y < GRID_H; y++) {
    for (int x = 0; x < GRID_W; x++) {
      tft.fillRect(x * CELL, y * CELL, CELL, CELL, C_GRIGLIA);
      tft.fillRect(x * CELL, y * CELL, COLOR_SIZE, COLOR_SIZE, C_NERO);
    }
  }
}

// Disegna un pixel visibile - chiamata da flashCambioCiclo() e loop()
// Prende Stato vero e lo passa alla nuova funzione con invecchiamento
void disegnaPixelVisibile(int x, int y, Stato s) {
  if (x < 0 || x >= GRID_W) return;
  if (y < 0 || y >= GRID_H) return;
  if (natoPixel[y][x] == 0) natoPixel[y][x] = millis();
  griglia[y][x] = s;
  disegnaPixelConStato(x, y, (int)s, blinkOn[y][x], natoPixel[y][x]);
  aggiungiAttivo(x, y, s);
}

// ============================================================
// BARRA IN BASSO
// ============================================================
void pulisciBarra() {
  tft.fillRect(0, BAR_Y0, 160, BAR_H, C_NERO);
  tft.drawFastHLine(0, BAR_Y0, 160, C_ROSA_ANTICO);
}

void ripristinaUltimeRighe() {
  for (int yy = 28; yy < GRID_H; yy++) {
    for (int xx = 0; xx < GRID_W; xx++) {
      Stato s = (Stato)griglia[yy][xx];
      disegnaPixelConStato(xx, yy, s, blinkOn[yy][xx], natoPixel[yy][xx]);
    }
  }
  pulisciBarra();
}

// Avvia macchina da scrivere per un sito
void avviaSito(String dominio) {
  sitoCorrente = dominio;
  sitoCharIdx = 0;
  sitoScrollOffset = 0;
  sitoAttivo = true;
  mostraFantasmaAttivo = false;
  ultimoTipo = millis();
  ultimoCursore = millis();
  pulisciBarra();
  tft.setTextColor(C_TXT, C_NERO);
  tft.setTextSize(1);
}

// Avvia mostra di un vivo già trovato, con "• "
void avviaSitoFantasma() {
  if (nAlive == 0) return;
  String d = aliveDomains[random(nAlive)];
  sitoCorrente = "• " + d;
  sitoCharIdx = 0;
  sitoScrollOffset = 0;
  sitoAttivo = true;
  mostraFantasmaAttivo = true;
  ultimoTipo = millis();
  ultimoCursore = millis();
  pulisciBarra();
}

// Aggiorna macchina da scrivere, senza bloccare lampeggio
void aggiornaSito() {
  if (!sitoAttivo) return;
  unsigned long ora = millis();

  // [MODIFICA] Cursore: trattino basso _
  // Lampeggia e anticipa la prossima lettera
  if (ora - ultimoCursore > 250) {
    ultimoCursore = ora;
    cursoreAcceso = !cursoreAcceso;
    int charW = 6;
    int maxChars = 25; // ORIZZONTALE: 160px = 25 caratteri, prima era 20 per verticale 128px
    int visibili = min(sitoCharIdx, maxChars);
    int cursorX = 4 + visibili * charW;
    if (cursorX < 154) { // ORIZZONTALE: 160-6, prima 124 per verticale
      tft.fillRect(
        cursorX, BAR_Y0 + 12, 5, 1,
        cursoreAcceso ? C_ROSA_ANTICO : C_NERO
      );
    }
  }

  // Scrivi prossima lettera
  if (ora - ultimoTipo < TIPO_MS) return;
  ultimoTipo = ora;

  if (sitoCharIdx < (int)sitoCorrente.length()) {
    int maxChars = 25; // ORIZZONTALE: 160px = 25 caratteri, prima era 20 per verticale 128px
    int start = 0;
    if (sitoCharIdx >= maxChars) {
      start = sitoCharIdx - maxChars + 1;
    }

    pulisciBarra();
    tft.setTextColor(C_TXT, C_NERO);
    tft.setTextSize(1);
    tft.setCursor(4, BAR_Y0 + 5);

    String finestra =
      sitoCorrente.substring(start, sitoCharIdx + 1);
    tft.print(finestra);
    sitoCharIdx++;

    int cursorX = 4 + finestra.length() * 6;
    if (cursorX < 154) { // ORIZZONTALE: 160-6, prima 124 per verticale
      tft.fillRect(cursorX, BAR_Y0 + 12, 5, 1, C_ROSA_ANTICO);
    }
  } else {
    // Finito di scrivere, resta visibile
    if (sitoMostratoFino == 0) sitoMostratoFino = ora;
    if (ora - sitoMostratoFino > SITO_MOSTRATO_MS) {
      sitoAttivo = false;
      mostraFantasmaAttivo = false;
      sitoMostratoFino = 0;
      ripristinaUltimeRighe();
    }
  }
}

void mostraFrase(const char* frase) {
  tft.setTextColor(C_TXT, C_NERO);
  tft.setTextSize(1);
  tft.setCursor(4, BAR_Y0 + 5);
  tft.print(frase);
}

// [MODIFICA] Flash fine ciclo
// Ora è teal, non bianco. Per toglierlo, commenta la riga
void flashCambioCiclo() {
  tft.fillScreen(C_FLASH_TEAL);
  delay(800);
  tft.fillScreen(C_NERO);
  delay(400);
  for (int i = 0; i <= ciclo_corrente && i < 10; i++) {
    disegnaPixelVisibile(i, 0, FANTASMA_VIVO);
  }
  delay(1000);
}

// ============================================================
// LAMPEGGIO - su task separato, non si ferma mai
// Le tracce non lampeggiano, restano fisse
// ============================================================
void aggiornaLampeggio() {
  unsigned long ora = millis();
  if (ora - ultimoBlink < 80) return;
  ultimoBlink = ora;

  for (int y = 0; y < GRID_H; y++) {
    for (int x = 0; x < GRID_W; x++) {
      if (y >= 28) continue; // righe della barra orizzontale, gestite a parte
      Stato s = (Stato)griglia[y][x];
      if (s == NON_CONTROLLATO) continue;
      if (isTraccia[y][x]) continue; // traccia fissa, mai ridisegnata

      // V10: il vivo, dopo il tempo di respiro, si quieta in
      // traccia ferma distinta fino a fine ciclo.
      if (s == FANTASMA_VIVO && natoPixel[y][x] != 0 &&
          ora - natoPixel[y][x] >= TEMPO_QUIETE_VIVO_MS) {
        diventaTraccia(x, y);
        continue;
      }

      unsigned long periodo = periodoLampeggio(s);
      if (periodo == 0) continue;

      bool acceso;
      if (s == FANTASMA_VIVO) {
        acceso = vivoInFaseChiara(x, y, ora);
      } else {
        int offset = offsetSfalsato(x, y, periodo);
        acceso = ((ora + offset) % periodo) < (periodo / 2);
      }

      if (acceso != blinkOn[y][x]) {
        int px = x * CELL;
        int py = y * CELL;
        uint16_t c = acceso ? coloreBrightPerStato(s)
                            : coloreDimPerStato(s);
        tft.fillRect(px, py, CELL, CELL, C_GRIGLIA);
        if (s == FANTASMA_VIVO) {
          // Respiro 3x3, non cella piena: presenza minima.
          tft.fillRect(px, py, COLOR_SIZE, COLOR_SIZE, C_NERO);
          tft.fillRect(px + 1, py + 1, 3, 3, c);
        } else {
          tft.fillRect(px, py, 4, 4, c);
        }
        blinkOn[y][x] = acceso;
      }
    }
  }
}

// ============================================================
// GITHUB
// ============================================================
bool httpGetJson(const String& path, JsonDocument &doc) {
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;

  String url = "https://raw.githubusercontent.com/"
             + String(GITHUB_USER) + "/"
             + String(GITHUB_REPO) + "/"
             + String(GITHUB_BRANCH) + path;

  Serial.println("GET " + url);
  if (!http.begin(client, url)) return false;

  http.setTimeout(20000);
  int code = http.GET();
  if (code != 200) { http.end(); return false; }

  String payload = http.getString();
  http.end();

  DeserializationError err = deserializeJson(doc, payload);
  if (err) return false;
  return true;
}

bool caricaManifest() {
  JsonDocument doc;
  if (!httpGetJson("/manifest.json", doc)) return false;
  ultimo_ciclo_disponibile = doc["ultimo_ciclo"] | 0;
  return true;
}

bool caricaChunk(int ciclo, int chunkIdx) {
  char path[80];
  snprintf(path, sizeof(path),
           "/cimiteri/cimitero_%04d_%d.json", ciclo, chunkIdx);

  JsonDocument doc;
  if (!httpGetJson(String(path), doc)) return false;

  for (int i = 0; i < CHUNK_SIZE; i++) {
    lista_domains[i] = "";
    lista_anni[i] = 2004;
  }

  int n = 0;

  // Nuovo formato: {"urls": ["dominio1", "dominio2", ...]}
  JsonArray urls = doc["urls"].as<JsonArray>();
  if (!urls.isNull()) {
    for (JsonVariant v : urls) {
      if (n >= CHUNK_SIZE) break;
      String d = v.as<String>();
      d.replace("https://", "");
      d.replace("http://", "");
      lista_domains[n] = d;
      lista_anni[n] = 2004;
      n++;
    }
  } else {
    // Vecchio formato: [{"dominio": "...", "ultima_cattura": 2005}]
    for (JsonObject obj : doc.as<JsonArray>()) {
      if (n >= CHUNK_SIZE) break;
      String d = obj["dominio"].as<String>();
      d.replace("https://", "");
      d.replace("http://", "");
      lista_domains[n] = d;
      lista_anni[n] = obj["ultima_cattura"] | 2004;
      n++;
    }
  }

  if (n == 0) {
    chunk_corrente_caricato = -1;
    Serial.println("Chunk vuoto o formato non riconosciuto");
    return false;
  }

  chunk_corrente_caricato = chunkIdx;
  Serial.printf("Chunk %d caricato: %d domini\n", chunkIdx, n);
  return true;
}

bool caricaDreamWords() {
  JsonDocument doc;
  if (!httpGetJson("/dream_words.json", doc)) return false;

  auto caricaLista = [&](const char* chiave,
                         String* arr, int &n, int maxN) {
    n = 0;
    if (!doc.containsKey(chiave)) return;
    JsonArray a = doc[chiave].as<JsonArray>();
    for (JsonVariant v : a) {
      if (n >= maxN) break;
      arr[n++] = v.as<String>();
    }
  };

  caricaLista("nomi", dream_nomi, n_nomi, 60);
  caricaLista("nickname", dream_nick, n_nick, 60);
  caricaLista("anime", dream_anime, n_anime, 60);
  caricaLista("musica", dream_musica, n_musica, 60);
  caricaLista("calcio", dream_calcio, n_calcio, 60);
  caricaLista("emozioni", dream_emozioni, n_emozioni, 60);
  caricaLista("tecnologia", dream_tecnologia, n_tecnologia, 60);
  caricaLista("animali_e_cose", dream_animali, n_animali, 60);
  caricaLista("hosting", dream_hosting, n_hosting, 15);
  caricaLista("numeri", dream_numeri, n_numeri, 30);
  return true;
}

// ============================================================
// VERIFICA DOMINIO
// ============================================================
// ============================================================
// VERIFICA DOMINIO - VERSIONE SOFT-404
// Sostituisce la vecchia verificaDominio
// Prima: 200 = vivo. Ora: 200 + controllo testo.
// Perche': Blogspot, WordPress, Tumblr quando un blog e' cancellato
// non danno 404, danno 200 con una pagina "Blog non trovato".
// Quella pagina veniva scambiata per vivo.
// ============================================================
Stato verificaDominio(String dominio) {
  String host = dominio;
  String path = "/";
  int slash = dominio.indexOf('/');
  if (slash >= 0) {
    host = dominio.substring(0, slash);
    path = dominio.substring(slash);
    if (path.length() == 0) path = "/";
  }

  IPAddress ip;
  if (!WiFi.hostByName(host.c_str(), ip)) {
    return MORTO_VERO;
  }

  WiFiClient client;
  HTTPClient http;
  String url = "http://" + host + path;
  if (!http.begin(client, url)) return MORTO_VERO;

  http.setTimeout(8000);
  int code = http.GET();
  String body = "";
  if (code > 0) body = http.getString();
  http.end();

  if (code == 404 || code == 410 || code == -1) {
    return MORTO_VERO;
  }

  // --- NUOVO: soft-404 ---
  // Se il server dice 200 ma il testo dice "non esiste", e' morto.
  String low = body;
  low.toLowerCase();

  // Frasi di blog cancellato / non trovato - ITA + EN
  const char* frasiMorte[] = {
    "blog non trovato",
    "blog not found",
    "questo blog e stato rimosso",
    "questo blog e' stato rimosso",
    "this blog has been removed",
    "this blog is no longer available",
    "is no longer available",
    "il blog che stavi cercando non esiste",
    "il blog che stai cercando non esiste",
    "non esiste alcun blog",
    "blog does not exist",
    "does not exist",
    "there's nothing here",
    "there is nothing here",
    "couldn't find",
    "could not find",
    "pagina non trovata",
    "page not found",
    "pagina non esiste",
    "sito non trovato",
    "site not found",
    "this tumblr has been deleted",
    "this site has been archived",
    "blog rimosso",
    "blog cancellato",
    "blog deleted",
    "account suspended",
    "account sospeso",
    "this page is no longer available"
  };
  int nFrasi = sizeof(frasiMorte) / sizeof(frasiMorte[0]);
  for (int i = 0; i < nFrasi; i++) {
    if (low.indexOf(frasiMorte[i]) >= 0) {
      return MORTO_VERO;
    }
  }

  // Pagina troppo corta + parole di errore = morto
  // Una vera home di blog anni 2000 e' quasi sempre > 3000 caratteri
  if (body.length() < 1500) {
    if (low.indexOf("not found") >= 0 ||
        low.indexOf("non trovato") >= 0 ||
        low.indexOf("removed") >= 0 ||
        low.indexOf("rimosso") >= 0 ||
        low.indexOf("error 404") >= 0 ||
        low.indexOf("404") >= 0) {
      return MORTO_VERO;
    }
  }

  // Vecchio filtro parking - resta
  if (low.indexOf("dominio in vendita") >= 0 ||
      low.indexOf("domain for sale") >= 0 ||
      low.indexOf("buy this domain") >= 0 ||
      low.indexOf("parcheggiato") >= 0 ||
      low.indexOf("sedo.com") >= 0) {
    return PARCHEGGIATO;
  }

  if (code == 200) return FANTASMA_VIVO;
  return MORTO_VERO;
}


// ============================================================
// SOGNI - inventa nomi plausibili anni 2000
// ============================================================
String inventaDominio() {
  if (n_nomi == 0 || n_hosting == 0) {
    return "darkangel87.splinder.com";
  }

  auto pick = [&](String* arr, int n) -> String {
    if (n == 0) return "dark";
    return arr[random(n)];
  };

  String hosting = pick(dream_hosting, n_hosting);
  String numero  = pick(dream_numeri, n_numeri);
  int t = random(6);
  String base = "";

  if (t == 0)      base = pick(dream_nick, n_nick)
                        + pick(dream_nomi, n_nomi) + numero;
  else if (t == 1) base = pick(dream_nomi, n_nomi)
                        + pick(dream_emozioni, n_emozioni);
  else if (t == 2) base = pick(dream_anime, n_anime) + numero;
  else if (t == 3) base = "xX_" + pick(dream_nick, n_nick) + "_Xx";
  else if (t == 4) base = pick(dream_nomi, n_nomi)
                        + pick(dream_calcio, n_calcio) + numero;
  else             base = pick(dream_emozioni, n_emozioni)
                        + pick(dream_animali, n_animali);

  base.toLowerCase();
  base.replace(" ", "");
  base.replace("'", "");

  if (hosting.indexOf('/') >= 0) return hosting + "/" + base;
  return base + "." + hosting;
}

// ============================================================
// LITTLEFS - fantasmi vivi
// Formato: dominio,millis
// millis = ms dall'accensione quando l'ha trovato
// ============================================================
void salvaFantasma(String dominio) {
  // Non duplicare: se c'è già, non salvarlo di nuovo
  if (LittleFS.exists("/fantasmi.txt")) {
    File r = LittleFS.open("/fantasmi.txt", "r");
    while (r.available()) {
      String riga = r.readStringUntil('\n');
      if (riga.indexOf(dominio) >= 0) {
        r.close();
        return;
      }
    }
    r.close();
  }

  File f = LittleFS.open("/fantasmi.txt", "a");
  if (!f) return;
  f.println(dominio + "," + String(millis()));
  f.close();
  Serial.printf("Fantasma salvato: %s\n", dominio.c_str());
}

void leggiFantasmi() {
  if (!LittleFS.exists("/fantasmi.txt")) return;
  File f = LittleFS.open("/fantasmi.txt", "r");
  while (f.available()) {
    Serial.println(f.readStringUntil('\n'));
  }
  f.close();
}

// Task lampeggio, separato, non si ferma mai
void blinkTask(void* param) {
  for (;;) {
    aggiornaLampeggio();
    vTaskDelay(80 / portTICK_PERIOD_MS);
  }
}

// ============================================================
// SETUP
// ============================================================
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n--- STILL RESPONDING V10 ORIZZONTALE ---");

  pinMode(TFT_BL, OUTPUT);
  digitalWrite(TFT_BL, HIGH);

  SPI.begin(TFT_SCK, TFT_MISO, TFT_MOSI, TFT_CS);
  tft.initR(INITR_BLACKTAB);
  tft.setRotation(3); // ORIZZONTALE CAPOVOLTO: 160 larg x 128 alt
  tft.fillScreen(C_NERO);

  // [MODIFICA] Nome progetto all'avvio
  tft.setTextColor(C_TXT, C_NERO);
  tft.setTextSize(1);
  tft.setCursor(65, 45);
  tft.println("STILL");
  tft.setCursor(50, 57);
  tft.println("RESPONDING");
  delay(1200);

  prefs.begin("cimitero", false);
  ciclo_corrente = prefs.getInt("ciclo", 0);
  indice_corrente = prefs.getInt("indice", 0);

  if (!LittleFS.begin(true)) {
    Serial.println("LittleFS FAIL");
  } else {
    leggiFantasmi();
  }

  // Mazzo mescolato: random vero, niente file/diagonali
  for (int i = 0; i < TOTALE_TOMBE; i++) ordine[i] = i;
  randomSeed(42);
  for (int i = TOTALE_TOMBE - 1; i > 0; i--) {
    int j = random(i + 1);
    int tmp = ordine[i];
    ordine[i] = ordine[j];
    ordine[j] = tmp;
  }

  disegnaGrigliaVuota();

  // Lampeggio su task separato
  xTaskCreatePinnedToCore(
    blinkTask, "blink", 4096, NULL, 1, NULL, 0
  );

  // [MODIFICA] WiFi in basso al centro,
  // stesso colore e font della stringa dopo
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  pulisciBarra();
  tft.setTextColor(C_TXT, C_NERO);
  tft.setTextSize(1);
  tft.setCursor(58, BAR_Y0 + 5);
  tft.print("WiFi...");

  int tent = 0;
  while (WiFi.status() != WL_CONNECTED && tent < 30) {
    delay(500);
    tent++;
  }

  delay(1000);
  tft.fillScreen(C_NERO);
  disegnaGrigliaVuota();

  if (WiFi.status() == WL_CONNECTED) {
    caricaManifest();
    int chunkIniziale = indice_corrente / CHUNK_SIZE;
    caricaChunk(ciclo_corrente, chunkIniziale);
    caricaDreamWords();
  }

  randomSeed(esp_random() + millis());
  ultimo_check = millis() - CHECK_INTERVAL_MS;
}

// ============================================================
// LOOP
// ============================================================
void loop() {
  // Due parti indipendenti: lampeggio + scritta
  // Il lampeggio resta sempre attivo, anche in standby
  aggiornaLampeggio();
  aggiornaSito();

  // ============================================================
  // STANDBY WiFi - se cade, ferma scansione, tieni i pixel
  // Non aggiunge nessun pixel finché non torna la connessione
  // ============================================================
  if (WiFi.status() != WL_CONNECTED) {
    if (!inStandbyWiFi) {
      inStandbyWiFi = true;
      // Non cancellare i pixel, solo barra in basso
      pulisciBarra();
      tft.setTextColor(C_TXT, C_NERO);
      tft.setTextSize(1);
      tft.setCursor(4, BAR_Y0 + 5);
      tft.print("WiFi...");
      Serial.println("WiFi perso -> STANDBY, pixel congelati");
      ultimoTentativoWiFi = 0;
    }
    // Riprova ogni 5 sec senza bloccare il lampeggio
    if (millis() - ultimoTentativoWiFi > RETRY_WIFI_MS) {
      ultimoTentativoWiFi = millis();
      Serial.println("Riprovo WiFi...");
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
    }
    delay(20);
    return; // STOP: non fare check, non disegnare, non scrivere
  }

  // WiFi tornato: esci dallo standby e riprendi da dove eri
  if (inStandbyWiFi) {
    inStandbyWiFi = false;
    Serial.println("WiFi tornato -> riprendo da indice");
    pulisciBarra();
    ripristinaUltimeRighe();
    ultimo_check = millis(); // riparte dopo un intervallo, non subito
    delay(20);
    return;
  }

  unsigned long ora = millis();
  static int sogni_fatti = 0;

  bool ora_sogno = false;
  if ((indice_corrente % 20 == 0) &&
      indice_corrente != 0 &&
      sogni_fatti < 3) {
    ora_sogno = true;
  }

  // Non bloccare se sta ancora scrivendo
  if (sitoAttivo) { delay(20); return; }
  if (ora - ultimo_check < CHECK_INTERVAL_MS) {
    delay(20);
    return;
  }
  ultimo_check = ora;

  // --- Fine ciclo: 1280 ---
  if (indice_corrente >= TOTALE_TOMBE) {
    pulisciBarra();
    // [MODIFICA] Per togliere la frase, commenta la riga sotto
    mostraFrase("QUI C'ERA QUALCUNO");
    delay(3000);
    flashCambioCiclo();

    ciclo_corrente++;
    indice_corrente = 0;
    sogni_fatti = 0;
    prefs.putInt("ciclo", ciclo_corrente);
    prefs.putInt("indice", indice_corrente);

    if (WiFi.status() == WL_CONNECTED) {
      caricaManifest();
      if (ciclo_corrente > ultimo_ciclo_disponibile) {
        // Non c'è ancora il nuovo: torna al vecchio
        ciclo_corrente = ultimo_ciclo_disponibile;
        prefs.putInt("ciclo", ciclo_corrente);
        return;
      }
    }

    chunk_corrente_caricato = -1;
    disegnaGrigliaVuota();
    return;
  }

  // --- Carica chunk se serve ---
  int chunkNecessario = indice_corrente / CHUNK_SIZE;
  if (chunkNecessario != chunk_corrente_caricato) {
    if (WiFi.status() == WL_CONNECTED) {
      if (!caricaChunk(ciclo_corrente, chunkNecessario)) {
        delay(1000);
        return;
      }
    }
  }

  // --- Scegli pixel dal mazzo ---
  int posRandom = ordine[indice_corrente];
  int x = posRandom % GRID_W;
  int y = posRandom / GRID_W;

  // Se è un viola sognato, salta al prossimo libero
  if (griglia[y][x] == SOGNATO ||
      griglia[y][x] == SOGNATO_MORTO) {
    int t = 0;
    do {
      posRandom = (posRandom + 1) % TOTALE_TOMBE;
      x = posRandom % GRID_W;
      y = posRandom / GRID_W;
      t++;
    } while ((griglia[y][x] == SOGNATO ||
              griglia[y][x] == SOGNATO_MORTO) && t < 1280);
  }

  String dominio = "";
  Stato stato = MORTO_VERO;

  // --- Sogno ---
  if (ora_sogno) {
    dominio = inventaDominio();
    sogni_fatti++;
    avviaSito(dominio);

    if (WiFi.status() == WL_CONNECTED) {
      Stato v = verificaDominio(dominio);
      if (WiFi.status() != WL_CONNECTED) {
        Serial.println("WiFi caduto durante sogno -> scarto");
        sitoAttivo = false;
        return;
      }
      if (v == FANTASMA_VIVO) stato = FANTASMA_VIVO;
      else if (v == MORTO_VERO || v == PARCHEGGIATO)
        stato = SOGNATO_MORTO;
      else stato = SOGNATO;
    } else {
      stato = SOGNATO;
    }

    int tentativi = 0;
    do {
      x = random(GRID_W);
      y = random(GRID_H);
      tentativi++;
    } while (griglia[y][x] != NON_CONTROLLATO &&
             tentativi < 50);
  }
  // --- Reale ---
  else {
    int locale = indice_corrente % CHUNK_SIZE;
    dominio = lista_domains[locale];
    Serial.printf("REALE %d/%d: %s\n",
                  indice_corrente, TOTALE_TOMBE,
                  dominio.c_str());

    avviaSito(dominio);

    if (WiFi.status() == WL_CONNECTED)
      stato = verificaDominio(dominio);
    else
      stato = MORTO_VERO;

    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("WiFi caduto durante verifica -> scarto");
      sitoAttivo = false;
      return;
    }

    indice_corrente++;
    prefs.putInt("indice", indice_corrente);
  }

  // --- Se vivo, salva e ricorda per mostra random ---
  if (stato == FANTASMA_VIVO) {
    salvaFantasma(dominio);
    bool gia = false;
    for (int i = 0; i < nAlive; i++) {
      if (aliveDomains[i] == dominio) gia = true;
    }
    if (!gia && nAlive < 30) {
      aliveDomains[nAlive++] = dominio;
    }
  }

  // --- Ogni 10 min, mostra un vivo a caso ---
  if (millis() - ultimoMostraFantasma > INTERVALLO_FANTASMA_MS &&
      nAlive > 0 && !sitoAttivo) {
    ultimoMostraFantasma = millis();
    avviaSitoFantasma();
  }

  disegnaPixelVisibile(x, y, stato);
}
