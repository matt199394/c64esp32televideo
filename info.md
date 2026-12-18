Domanda rivolta a chatgpt: puoi contollare se é possibile ricavare un file json dal sito www.servizitelevideo.rai.it per essere poi utilizzato con esp32

Risposta:
Sì! Ho individuato una soluzione interessante: è possibile ottenere le pagine del Televideo RAI direttamente in formato JSON, senza dover necessariamente scaricare e interpretare il codice HTML del sito.

La cosa interessante è che possiamo utilizzare direttamente questa soluzione con un ESP32, tramite Wi-Fi e richieste HTTP/HTTPS.
1. L'API JSON del Televideo RAI
Ho individuato un endpoint che utilizza il servizio Televideo di RaiNews:

(Endpoint JSON individuato)

Pagina nazionale
https://www.rainews.it/atomatic/televideo-service/api/televideo/nazionale/101/0

Elenco delle edizioni
https://www.rainews.it/atomatic/televideo-service/api/televideo/list

Endpoint individuati attraverso l'analisi del servizio web; non ho trovato una documentazione ufficiale pubblica dell'API.

La struttura dell'indirizzo è:

.../nazionale/{pagina}/{sottopagina}

Per esempio:
- 101/0: pagina Ultim'ora, prima sottopagina.
- 100/0: indice.
- 200/0: sport.
- 130/0: economia.
La risposta JSON documentata da un test indipendente ha questa struttura:
{
  "status": "OK",
  "code": 200,
  "subPage": {
    "instance": "nazionale",
    "pageNumber": 101,
    "subPage": 0,
    "imagePath": "/tlvd/images/nazionale/16_9_page-101.png",
    "title": "Titolo della notizia",
    "body": "Testo completo della notizia..."
  }
}

Attenzione: alcune sottopagine contengono soltanto immagini e quindi potrebbero non avere i campi title e body. reddit.comservizitelevideo.rai.it
2. Collegamento con ESP32
Possiamo utilizzare le librerie:
- WiFi.h per la connessione.
- WiFiClientSecure.h per HTTPS.
- HTTPClient.h per scaricare i dati.
- ArduinoJson per interpretare il JSON.
Ecco un primo programma di prova, compatibile con ESP32 e Arduino IDE.

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

const char* ssid = "NOME_WIFI";
const char* password = "PASSWORD_WIFI";

const char* url =
  "https://www.rainews.it/atomatic/televideo-service/api/televideo/nazionale/101/0";

void setup() {
  Serial.begin(115200);

  WiFi.begin(ssid, password);
  Serial.print("Connessione WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println("\nWiFi connesso!");

  WiFiClientSecure client;

  // Solo per il primo test.
  // In produzione utilizzare il certificato CA.
  client.setInsecure();

  HTTPClient http;

  http.begin(client, url);
  http.setTimeout(15000);

  int httpCode = http.GET();

  if (httpCode == HTTP_CODE_OK) {

    String payload = http.getString();

    Serial.println("\nJSON ricevuto:");
    Serial.println(payload);

    DynamicJsonDocument doc(8192);

    DeserializationError error =
      deserializeJson(doc, payload);

    if (!error) {

      JsonObject page = doc["subPage"];

      Serial.println("\n----------------------");
      Serial.print("Pagina: ");
      Serial.println(page["pageNumber"] | 0);

      Serial.print("Titolo: ");
      Serial.println(page["title"] | "Nessun titolo");

      Serial.println("\nTesto:");

      Serial.println(page["body"] | "Nessun testo");

    } else {
      Serial.print("Errore JSON: ");
      Serial.println(error.c_str());
    }

  } else {
    Serial.printf("Errore HTTP: %d\n", httpCode);
  }

  http.end();
}

void loop() {
}


Il programma stampa sul monitor seriale il titolo e il testo della pagina 101.
3. Cosa possiamo realizzare
Con questa API possiamo costruire un piccolo ricevitore Televideo autonomo.

Indice Televideo

Navigazione tra le pagine numeriche (100, 101, 102, 103 ecc.).
Ultim'ora

Visualizzazione automatica delle notizie aggiornate.
Televideo regionale

Possibilità di selezionare la regione, ad esempio Toscana.
4. Alcune considerazioni tecniche
Prima di realizzare il progetto definitivo, verificherei tre aspetti:
1. Aggiornamento: ogni quanto cambiano le notizie e se l'API restituisce sempre i dati più recenti.
2. Paginazione: come individuare tutte le sottopagine di una notizia.
3. Edizioni regionali: come richiedere il Televideo Toscana anziché quello nazionale.
L'API sembra una soluzione molto più semplice rispetto allo scraping HTML, ma non essendo documentata ufficialmente potrebbe cambiare indirizzo o formato. Inoltre, il codice sopra usa setInsecure() solo per facilitare il primo test: nella versione definitiva conviene verificare il certificato HTTPS.
5. Come procederei
Ti proporrei di realizzare un progetto in due fasi:
- Prima un programma ESP32 che scarica e visualizza le pagine Televideo sul monitor seriale.
- Successivamente una vera interfaccia grafica che riproduce lo stile del Televideo originale, con numeri di pagina, colori e navigazione.
Una domanda: quale display vorresti utilizzare con l'ESP32? Un TFT a colori (ad esempio ILI9341 da 2,8"), un OLED oppure un display LCD caratteri?

Così possiamo progettare direttamente un piccolo Televideo RAI autonomo.
