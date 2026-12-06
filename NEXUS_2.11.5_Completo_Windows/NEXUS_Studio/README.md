# NEXUS 2.10.0 — audio migliorato e applicazione desktop

**Versione programma:** 2.10.0 Windows x64. La 2.10.0 migliora il timing dell'audio senza cambiare il protocollo di rete; solo la nuova uscita ESP-MOBILE CH2 cambia da **GPIO16 a GPIO22**.

## Quale firmware caricare

- **ESP-CUCINA:** se hai già caricato la **2.9.0 / v5**, non occorre aggiornarlo.
- **ESP-MOBILE:** aggiorna a **v6** con `firmware/esp_mobile/esp_mobile.ino` perché CH2 usa ora GPIO22.
- Lascia **Erase All Flash Before Sketch Upload = Disabled** per mantenere le reti Wi-Fi memorizzate.
- Il gruppo delle quattro luci resta **GPIO23**; l'uscita extra indipendente è ora **GPIO22**.

## App desktop

**Opzione 1:** estrai lo ZIP completo e avvia `NEXUS_Studio/NEXUS_Light_Controller.exe`. Il launcher porta l'icona NEXUS. Puoi creare un collegamento desktop con `Crea_collegamento_desktop.ps1`.

**Opzione 2:** scarica `NEXUS_2.10.0_Solo_App.exe`, mettilo direttamente sul desktop e avvialo. Questo eseguibile Windows x64 include il runtime e le librerie, e alla prima esecuzione le estrae nella cartella locale dell'utente. Non serve avere sul desktop una cartella runtime. Il primo avvio può richiedere più tempo per l'estrazione. Per aggiornare il firmware, utilizza lo ZIP completo.

**Privacy:** entrambi i pacchetti contengono le chiavi private di abbinamento già presenti negli ZIP precedenti; non condividerli pubblicamente.

## Audio automatico

- Sorgenti: microfono PC (predefinito), audio digitale PC via WASAPI e microfoni ESP.
- In AUTO il motore usa battiti, bande, energia, accenti e variazioni dinamiche; la sensibilità rimane regolabile.
- La logica di silenzio richiede un abbassamento reale e persistente, non i brevi vuoti tra i colpi di cassa.
- Preparazione del drop con blackout breve e ritorno al ritmo; fase dello strobo fissata all'inizio del drop.
- L'opzione fumo musicale, se attiva, valuta drop e accenti forti senza usare la durata del ciclo automatico.

**Limiti:** non è riconoscimento del testo della canzone, separazione delle tracce o beatmatching garantito; la latenza va provata sull'impianto reale. I lampeggi rimangono vincolati alle caratteristiche fisiche dei relè. Le protezioni del fumo non sono state aggirate.

Leggi `NOVITA_2.10.0.txt` per il riepilogo delle modifiche e `LEGGIMI_PRIMA.txt` per la procedura breve.

---



# Documentazione tecnica precedente (storica)

# NEXUS Light Controller 2.2 — Wi-Fi diretto · Filippo Grosso

## Avvio sul tuo impianto

Estrai tutto e apri **NEXUS_Light_Controller.exe** su Windows 10/11 x64. La cartella runtime contiene Python e le dipendenze. Per lavorare sui sorgenti con una tua installazione Python 3.11 o 3.12 usa invece Avvia_sorgenti.bat; questo crea anche la cartella .venv usata negli esempi di flash da terminale. Si apre direttamente in LIVE, cerca entrambe le schede e mostra Offline finché non riceve risposte reali. Con un profilo nuovo la sorgente è il microfono predefinito di Windows. Per riportare un profilo già esistente a questa scelta usa **Audio / Musica → Microfono PC**.

Carica il firmware ESP-CUCINA sui cassoni e quello ESP-MOBILE sul mobile. Aggiorna entrambe le schede per applicare tutti i nomi. Al primo collegamento segui la sezione Wi-Fi sotto. Quando risultano online premi **Abilita uscite**. Le quattro lampade del mobile condividono un relè e sono rappresentate e comandate insieme nella Dashboard. Il mobile può anche inviare l’audio del suo microfono al PC.

**Fumo** offre un impulso singolo a timer e un comando continuo fino a **Spegni fumo**. In continuo la richiesta resta attiva durante le pause, poi riprende da sola. Spegni, TUTTO OFF e perdita del collegamento annullano la richiesta. I limiti locali di durata e pausa proteggono la macchina in entrambe le modalità.

**Tastiera** pubblica la maschera assoluta al cambio di stato e sveglia subito il thread UDP; non impone un tempo minimo ON. Il tasto acquisisce il controllo delle luci interessate e le spegne al rilascio, salvo altre pressioni sovrapposte. Un nuovo ON troppo ravvicinato resta limitato dal firmware. F11 attiva lo schermo intero.

**Effetti** comprende le 24 sequenze originali oltre alle nuove. **Crea effetto personale** apre l’editor a nove tracce con controlli per le sei luci, il mobile e CH8. Le spunte in Luci decidono se mobile ed extra partecipano agli effetti. Pattern rapido dispone di Applica, Random e Reset. Per le sei bande del controller originale seleziona **Sei bande classico**.

## Schede e assegnazioni

Il riferimento è **ESP32 classico con modulo WROOM-32, 4 MB di flash e senza PSRAM**, ambiente PlatformIO `esp32dev`. GPIO22 è un GPIO utilizzabile come uscita sul tuo ESP32-WROOM-32. Verifica la piedinatura serigrafata sulla scheda. [Piedinatura Espressif](https://docs.espressif.com/projects/esp-idf/en/v5.2/esp32/hw-reference/esp32/get-started-devkitc.html)

| ESP-CUCINA | GPIO | Impiego iniziale |
|---|---:|---|
| IN1 | 13 | Luce 1, cassone 1 |
| IN2 | 14 | Luce 2, cassone 1 |
| IN3 | 25 | Luce 3, cassone 2 |
| IN4 | 26 | Luce 4, cassone 2 |
| IN5 | 27 | Luce 5, cassone 3 |
| IN6 | 32 | Luce 6, cassone 3 |
| IN7 | 33 | Impulso remoto macchina del fumo |
| IN8 | 23 | Uscita extra rinominabile |

Le sei luci hanno comandi indipendenti. La schermata **Luci → Mappatura e ordine** permette anche sei cassoni distinti assegnando i numeri da 1 a 6. Il Gruppo da 4 del progetto precedente può usare IN1 di un secondo modulo su **GPIO23 di ESP-MOBILE**. È abilitato di fabbrica; puoi disabilitarlo in **Schede e OTA**. Il secondo ingresso del modulo 2 CH è indipendente su GPIO22 di ESP-MOBILE; puoi rinominarlo e includerlo/escluderlo da effetti e comandi globali. L’app accende insieme le quattro luci che condividono quella singola uscita.

| Segnale del microfono | ESP-MOBILE vicino alla cassa | Secondo mic facoltativo su ESP-CUCINA |
|---|---:|---:|
| INMP441 SCK / BCLK | GPIO26 | GPIO18 |
| INMP441 WS / LRCLK | GPIO25 | GPIO19 |
| INMP441 SD, dati dal microfono alla scheda | GPIO33 | GPIO35 |
| INMP441 L/R | GND, slot sinistro | GND, slot sinistro |
| INMP441 VDD e GND | 3V3 e GND | 3V3 e GND |
| MAX9814 OUT, in alternativa a I²S | GPIO34, ADC1_CH6 | GPIO34, ADC1_CH6 |
| MAX9814 breakout compatibile a 3,3 V | VIN a 3V3, GND a GND | VIN a 3V3, GND a GND |

Scegli dall’app l’ingresso fisicamente collegato. Per I²S il firmware usa due slot da 32 bit e legge quello sinistro. Per l’analogico usa ADC1 con campionamento hardware, rimozione dell’offset continuo e trasferimento DMA. Verifica la piedinatura stampata sul tuo breakout. [INMP441, datasheet](https://product.tdk.com/system/files/dam/doc/product/sw_piezo/mic/mems-mic/data_sheet/inmp441.pdf) · [MAX9814, caratteristiche del breakout](https://learn.adafruit.com/adafruit-agc-electret-microphone-amplifier-max9814/overview)

### Collegamento dei relè e comando del fumo

Lo schema sopra copre **il lato logico a bassa tensione**. Ogni GPIO pilota l’ingresso compatibile a 3,3 V di un modulo con driver, oppure un’interfaccia di adattamento appropriata. Alimenta la scheda relè secondo il suo schema; collega il riferimento di massa sul lato logico secondo la configurazione del produttore, in particolare sui moduli optoisolati con JD-VCC. Le bobine richiedono un’alimentazione dimensionata per il loro assorbimento. Un ingresso che presenta 5 V al GPIO richiede adattamento.

I sorgenti assumono ingressi **attivi bassi**. Con alimentazione dei carichi scollegata, verifica il riposo di tutti i canali anche durante reset, accensione e perdita di alimentazione dell’ESP. Durante il reset i GPIO possono essere ad alta impedenza. L’interfaccia fisica deve mantenere gli ingressi al livello inattivo, ad esempio mediante polarizzazione compatibile o enable del driver. Se il modulo è attivo alto puoi impostare la polarità con i carichi scollegati, oppure compilare il valore iniziale corretto prima della prima accensione. Lo stato di riposo del contatto va scelto in modo che la diseccitazione spenga il carico.

CH7 genera un **impulso di richiesta fumo**. Usalo esclusivamente sull’ingresso remoto che il costruttore dichiara compatibile con un contatto isolato. Alcuni connettori di telecomando portano tensione di rete o usano protocolli proprietari. Se manca lo schema del modello, lascia CH7 scollegato dalla macchina. Il riscaldatore, il termostato e le protezioni restano sotto il controllo originale. Sul lato 230 V occorre dimensionare protezioni, isolamento, involucro e commutazione per il carico reale e affidare il cablaggio a una persona qualificata. Le quattro lampade in parallelo possono avere una corrente di spunto complessiva elevata. [Precauzioni relè OMRON](https://components.omron.com/eu-en/ds_related_pdf/K337-E1.pdf)

## Primo caricamento delle due schede

Questo archivio contiene i sorgenti corretti e l’app Windows originale. I binari precedenti sono stati rimossi perché usavano i GPIO precedenti. Compila e carica entrambi gli sketch via USB, con i carichi scollegati. Le chiavi esistenti in `privato/abbinamento.json` e nei due `nexus_keys.h` sono state conservate: non rigenerarle.

### Arduino IDE (Windows)

1. Installa il core ESP32 di Espressif dal Gestore schede. Non servono librerie Bluetooth.
2. Scheda **ESP32 Dev Module**, flash **4 MB**, CPU **240 MHz**, velocità upload **460800** (riduci a 115200 se necessario). Core consigliato **2.0.17**, oppure il core 3.x già installato (il watchdog è stato adattato all'API IDF 5; build 3.x non verificata qui).
3. Seleziona **Minimal SPIFFS (1.9MB APP with OTA/190KB SPIFFS)** se presente: ogni sketch contiene il proprio `partitions.csv` identico a quello originale (due slot OTA). Non usare Huge APP / No OTA.
4. Apri `firmware/esp_cucina/esp_cucina.ino` dall'archivio estratto, seleziona la porta della prima scheda, verifica e carica. Apri poi `firmware/esp_mobile/esp_mobile.ino` e ripeti sulla seconda scheda. I wrapper PlatformIO sono ora fuori dalle cartelle degli sketch, quindi Arduino IDE non compila due volte setup e loop.
5. Se vuoi un file per OTA dopo una compilazione riuscita, usa Sketch > Esporta binario compilato e seleziona il file applicativo `.ino.bin` (non bootloader, partitions o merged). Per passare dalla vecchia mappatura alla nuova è preferibile il caricamento USB con i carichi scollegati.

### Compilazione dai sorgenti con PlatformIO

```powershell
.\.venv\Scripts\python.exe -m pip install platformio==6.1.18
.\.venv\Scripts\pio.exe run -e esp_cucina -e esp_mobile
```

PlatformIO installa `espressif32@6.10.0`, il core Arduino-ESP32 2.0.17. WiFi, WebServer, Preferences, ESPmDNS, ArduinoOTA, mbedTLS, ADC, I²S e watchdog fanno parte del framework. I file `firmware/pio_cucina.cpp` e `firmware/pio_mobile.cpp` includono gli sketch del rispettivo ambiente. Apri **la cartella del progetto** in PlatformIO. Per il primo upload dai sorgenti puoi usare `pio run -e esp_cucina -t upload --upload-port COM5` e poi `pio run -e esp_mobile -t upload --upload-port COM6`. Le nuove immagini applicative per OTA sono `.pio/build/esp_cucina/firmware.bin` e `.pio/build/esp_mobile/firmware.bin`.

Le build riutilizzano automaticamente le chiavi locali. Per una **nuova coppia indipendente**, usa una copia del progetto sorgente in una nuova cartella, ometti `privato/`, `binari/`, `.pio/` e i due `nexus_keys.h` generati. Esegui `python tools/prepara_schede.py` e ricompila entrambi gli ambienti. La configurazione dell’app importa il nuovo `abbinamento.json`. Il parametro di build `-DNEXUS_DEFAULT_ACTIVE_LOW=0` imposta la polarità iniziale attiva alta sulle schede senza impostazioni salvate.

## Configurazione Wi-Fi

Negli sketch `esp_cucina.ino` e `esp_mobile.ino` puoi impostare `NX_WIFI_SSID` e `NX_WIFI_PASSWORD` per la rete iniziale. Lascia vuoti per configurare da PC. Una rete salvata dall’app ha precedenza su quella iniziale; per ripartire dalla rete compilata cancella la flash al caricamento (perderai anche le impostazioni della scheda).

1. Apri **Dispositivi e rete → Rete** in LIVE. Se necessario importa `privato/abbinamento.json` da questo archivio.
2. In **Wi-Fi setup**, scegli ESP-CUCINA oppure ESP-MOBILE. Se la scheda è già online, premi **Forza configurazione**. Altrimenti, tieni BOOT premuto per 5 secondi mentre è accesa e poi rilascia. Se non riesce a collegarsi alla rete salvata, l’AP parte dopo circa 20 secondi.
3. Premi **Mostra password AP** e connetti Windows alla rete `NEXUS-esp-cucina` oppure `NEXUS-esp-mobile`. Windows può indicare Nessun Internet: resta connesso. Non usare Ethernet sulla stessa sottorete 192.168.4.0/24 contemporaneamente.
4. Digita nome e password della rete a 2,4 GHz o premi **Leggi reti disponibili**. Premi **Salva rete sulla scheda**. L’app invia le credenziali cifrate AES-256-GCM. Il firmware verifica la connessione prima di salvarle in NVS e riavviarsi. La connessione AP può interrompersi durante il cambio di canale: se manca la conferma, verifica la presenza della scheda sulla nuova rete.
5. Ripeti per l’altra scheda usando i suoi AP e password AP. Puoi riutilizzare i campi SSID/password. Poi ricollega il PC alla rete comune, torna a **Rete** e premi **Rileva automaticamente** (azzera gli IP manuali e riavvia la ricerca). Se necessario inserisci gli IPv4 riportati dal monitor seriale, 115200 baud. La rete deve permettere traffico tra client.
6. In alternativa usa la pagina `http://192.168.4.1/` dopo esserti connesso all’AP della scheda. Il browser invia i dati tramite la rete AP protetta WPA2; l’app desktop offre inoltre cifratura applicativa.

La configurazione da PC non richiede modifiche ai sorgenti né nuovi upload. La modalità forzata conserva le vecchie credenziali finché non ne vengono salvate di nuove; conserva sempre polarità, limiti e identità. Il firmware tiene le uscite disarmate durante la configurazione.

Per l’OTA scegli il ruolo in **Schede e OTA**, premi **Aggiorna firmware OTA** e seleziona il suo `firmware.bin`. L’app disarma, apre una finestra di tre minuti e carica il file direttamente, anche sul PC senza PlatformIO. Verifica ruolo e chiave incorporata prima del trasferimento. La flash ha due slot applicativi. Al termine la scheda si riavvia disarmata. Per recuperare una scheda che non avvia il firmware usa la procedura di primo caricamento. [Partizioni OTA Espressif](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32/api-reference/system/ota.html)

## Controlli e audio

- **Luci** gestisce ogni lampada, i cassoni, CH8 e il gruppo opzionale. L’ordine visivo, la corrispondenza con i relè fisici e i nomi si cambiano nella seconda scheda della pagina. Il pannello mostra la maschera applicata dal firmware. Una verifica dell’effettiva accensione della lampada richiederebbe un sensore fisico.
- **Tastiera** usa 1–3 per i cassoni e 4–9 per le sei luci logiche. I tasti sono momentanei e si possono sovrapporre. Spazio applica lo strobo mentre è premuto. Al rilascio o alla perdita del focus vengono rimosse le pressioni attive. I campi di testo accettano le cifre normalmente.
- **Audio / Musica** elenca i microfoni PC e, su Windows, le uscite indicate con **Loopback**. Se ascolti Pulse Music o un altro player scegli il loopback delle cuffie o degli altoparlanti effettivamente in uso. L’app usa PyAudioWPatch/WASAPI in Windows, sounddevice per gli ingressi sugli altri sistemi. Su Linux serve PortAudio e un ingresso monitor del server audio per acquisire la riproduzione. [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch)
- Per il **microfono principale**, disarma ESP-MOBILE, scegli I²S o analogico in **Schede e OTA** e scrivi la configurazione. Il pulsante di calibrazione misura circa due secondi di rumore a musica ferma e salva il fondo per quel tipo di microfono. In **Audio / Musica** seleziona ESP-MOBILE. Se installi due microfoni puoi scegliere **ESP-MOBILE con riserva ESP-CUCINA**. Il secondo subentra quando il flusso principale manca per circa 320 ms. Riutilizzando una sola sorgente attiva per il ritmo, le due schede seguono lo stesso evento.
- I microfoni ESP inviano PCM mono a 16 kHz, 16 bit, 128 campioni per pacchetto. Il PC applica FFT sovrapposte, flusso spettrale positivo, soglia adattiva, AGC, soglie di banda, cooldown e stima del BPM su gruppi di intervalli simili. Bassi 35–240 Hz, medi 240–2300 Hz, alti da 2300 Hz fino al limite del campionamento. Il rilevatore di drop cerca il ritorno energico dei bassi dopo una pausa musicale.
- Per regolare l’analisi osserva **onda, spettro, VU, curva di flux, soglia e battito**. Se scatta anche sugli hi-hat aumenta soglia o cooldown. Se perde i colpi deboli aumenta la sensibilità. **Rilascio** determina la durata richiesta agli effetti a impulso. La frequenza consentita dal relè ha sempre priorità.
- **Effetti** contiene sequenze classiche e nuove e il controllo della durata del passo. Il respiro viene simulato cambiando il numero di lampade accese. **Automatico** alterna sequenze e velocità secondo energia e BPM. In **Audio / Musica** ci sono sei reazioni, comprese separazione delle bande e build-up/drop.
- **Scene** cattura con un click le uscite applicate, inclusi CH8 e Gruppo da 4. Il fumo ha sempre un comando dedicato. In AUTO musicale usa impulsi brevi proporzionati ai drop e agli accenti forti, separati dal timer della modalità automatica fumo. L’editor timeline ha nove tracce, una durata per passo, riordino, ripetizione, salvataggio e caricamento degli show. **Impostazioni** offre tre palette e import/export del profilo.
- Su Windows l’autosalvataggio scrive `%APPDATA%\NexusLight\profilo.json` con sostituzione atomica. Il file di abbinamento importato è separato dai profili esportabili. La variabile `NEXUS_HOME` permette di scegliere un’altra cartella.

## Temporizzazioni, rete e spegnimento

| Parametro | Valore iniziale | Esecuzione |
|---|---|---|
| Limite di una luce | 1 transizione/s per relè | Modificabile da 0,10 a 10. Ogni ON e ogni OFF è una transizione. |
| Massimo impulso fumo | 2 s | Configurabile tra 0,2 e 5 s; timer dedicato su ESP-CUCINA. |
| Pausa fumo | 30 s | Configurabile da 5 a 180 s. Si applica anche dall’avvio e dopo lo stop anticipato. |
| Conferma fumo | Oltre 1 s | Per ciascun impulso manuale. Gli automatismi a intervallo o al drop sono limitati a 1 s e abilitati per sessione. |
| Heartbeat | Ogni 200 ms | Allo scadere di 1,5 s senza heartbeat valido, uscite disarmate; soglia da 0,8 a 5 s. |
| Watchdog | 6 s | Task watchdog hardware, con reset in caso di blocco del ciclo. |
| Analisi e visualizzazione | Blocchi ESP da 8 ms; grafica fino a 30 Hz | Latenza visualizzata = RTT del heartbeat. La latenza audio-luce va misurata sul banco. |

Usa il limite di frequenza ammesso dal costruttore **sotto il carico effettivo**. Il massimo impostabile nell’app è un limite software. Accensioni molto ravvicinate possono venire accorpate dalla scheda. TUTTO OFF e il failsafe diseccitano subito, anche durante l’intervallo minimo. Un arresto fisico indipendente è necessario quando è richiesto un arresto di sicurezza.

**UDP** trasporta le maschere di stato assolute, l’audio e la telemetria. Ogni pacchetto ha ruolo, sessione, contatore e HMAC-SHA256 troncato a 128 bit. I comandi sensibili usano conferma, ritrasmissione e deduplicazione: perdere una conferma non prolunga il fumo. L’app aggiorna la maschera anche se un pacchetto luce è andato perso. Il firmware scarta le sequenze vecchie e rinnova il proprio identificativo alla scadenza della sessione. Dopo riconnessione serve riabilitare le uscite. Un blocco prolungato dell’interfaccia interrompe il rinnovo del consenso del PC.

**PySide6** mantiene widget, animazioni e disegno vettoriale nel thread grafico. Caricamento reale, cattura/FFT, configurazione e trasporto Wi-Fi hanno attività separate. La visualizzazione legge l’ultimo stato disponibile. L’analisi centralizzata sul PC offre gli stessi controlli per entrambe le schede, per il microfono PC e per il loopback. Il percorso del microfono ESP comprende ESP → PC → uscite. Per una misura completa conta anche la commutazione del contatto. [Threading in Qt](https://doc.qt.io/qtforpython-6.8/overviews/qtdoc-thread-basics.html)

Usa una LAN privata fidata. Il protocollo operativo autentica i pacchetti; il PCM e il trasferimento ArduinoOTA viaggiano in chiaro nella LAN. Il firewall deve permettere all’app il traffico della rete privata, il servizio UDP 42170 sulle schede e mDNS UDP 5353. Durante l’OTA servono UDP 3232 verso la scheda e una connessione TCP di ritorno verso l’app. Nessun servizio cloud o inoltro di porte sul router è necessario.

## Cartelle

| Percorso | Contenuto |
|---|---|
| `main.py`, `Avvia_NEXUS.bat`, `requirements.txt` | Avvio e dipendenze |
| `nexus/ui.py`, `pages.py`, `widgets.py`, `device_ui.py` | Finestra, otto pagine, controlli, rete e manutenzione |
| `nexus/audio.py`, `effects.py`, `desk.py` | DSP, effetti, scene, motore e simulazione |
| `nexus/protocol.py`, `network.py`, `provision.py`, `config.py` | Protocollo, connessioni, Wi-Fi setup/OTA, persistenza |
| `firmware/esp_cucina/`, `firmware/esp_mobile/` | I due sketch completi e i punti di ingresso per PlatformIO |
| `firmware/common/` | Uscite sicure, Wi-Fi, audio DMA, pacchetti e gestione nodo |
| `platformio.ini`, `firmware/partitions.csv`, `tools/` | Build e generazione delle chiavi |
| `privato/` | Abbinamento originale dei due ruoli |
| `tests/` | Test ripetibili di DSP, GUI, sicurezza, provisioning e rete |

## Verifiche

Questa revisione modifica esclusivamente i nomi pubblici e i percorsi degli sketch; pin, protezioni, chiavi e dati NVS restano invariati. La compilazione effettiva ESP32 e il collaudo Windows/hardware di questa revisione non sono stati eseguiti nel presente ambiente. Si possono eseguire le prove software dalla radice:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Con un compilatore C++ disponibile, `g++ -std=c++14 tests/safety.cpp -o test_safety` compila il test della **stessa classe di protezione** usata nel firmware. Esegui poi il binario ottenuto.

Le prove includono socket UDP locali con due interlocutori simulati, perdita di ACK, scadenza e riconnessione indipendente, cifratura delle credenziali, protocollo OTA su socket locali, segnale audio sintetico, tastiera e richiamo scene. Il collaudo fisico da completare riguarda avvio a freddo e polarità dei moduli, acquisizione dei microfoni, WASAPI sul PC Windows, OTA su scheda e ritardo effettivo fino alla lampada. La lettura «online» e la maschera GPIO non misurano il movimento del contatto del relè.
