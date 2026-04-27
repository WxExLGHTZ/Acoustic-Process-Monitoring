#include <I2S.h>

// Pin-Konfiguration
const int buttonPin = 4;    // Taster an Pin D4
const int ledPin = 5;       // LED an Pin D5

// Audio-Konfiguration
const int sampleRate = 44100;  // Abtastrate in Hz
const int baudRate = 1000000;  // Baudrate
const int bufferSize = 1024;   // Größe des Datenpuffers
const float gain = 2.0;        // Verstärkungsfaktor

// Einstellbare Verzögerungszeiten in Millisekunden
const unsigned long FADE_IN_DELAY = 500;      // 1 Sekunde Verzögerung vor LED-Anschalten
const unsigned long FADE_OUT_DELAY = 500;     // 1,5 Sekunden Gesamtzeit für das Stoppen der Aufnahme
const unsigned long LED_BLINK_INTERVAL = 100; // 300 ms Blink-Intervall

// Zustandsdefinition
enum State {
  IDLE,
  RECORDING,
  LED_ON_DELAY,
  STOPPING
};

State currentState = IDLE;

// Timer-Variablen
unsigned long stateStartTime = 0;
unsigned long lastBlinkTime = 0;
bool ledState = false; // Für das Blinken der LED

// Audio-Verarbeitungsvariablen
unsigned long sampleCount = 0;
int32_t sampleBuffer[bufferSize];
int16_t processedSamples[bufferSize];

bool recording = false;

void setup() {
  Serial.begin(baudRate);
  pinMode(buttonPin, INPUT_PULLUP);
  pinMode(ledPin, OUTPUT);
  digitalWrite(ledPin, LOW);

  while (!Serial) {
    ; // Warten, bis die serielle Verbindung hergestellt ist
  }

  if (!I2S.begin(I2S_PHILIPS_MODE, sampleRate, 32)) {
    Serial.println("Fehler beim Starten von I2S!");
    while (1);
  }

  Serial.println("Bereit.");
}

void loop() {
  // Tasterzustand prüfen
  if (digitalRead(buttonPin) == LOW) {
    delay(200); // Entprellen
    if (currentState == IDLE || currentState == RECORDING) {
      if (currentState == IDLE) {
        // Aufnahme starten
        startRecording();
      } else if (currentState == RECORDING) {
        // Aufnahme stoppen
        stopRecording();
      }
    }
    while (digitalRead(buttonPin) == LOW); // Warten, bis der Taster losgelassen wird
  }

  // Zustandsbasierte Logik
  switch (currentState) {
    case IDLE:
      // Nichts tun
      break;

    case RECORDING:
      // Aufnahme läuft und LED ist an
      handleRecording();
      break;

    case LED_ON_DELAY:
      // Aufnahme läuft, LED soll sich jetzt einschalten
      if (millis() - stateStartTime >= FADE_IN_DELAY) {
        digitalWrite(ledPin, HIGH);
        currentState = RECORDING;
      }
      break;

    case STOPPING:
      // Aufnahme wird gestoppt, LED blinkt
      handleStopping();
      break;
  }
}

void startRecording() {
  recording = true;
  currentState = LED_ON_DELAY;
  stateStartTime = millis();
  Serial.println("START");
  Serial.flush(); // Sicherstellen, dass die Nachricht gesendet wird
}

void stopRecording() {
  currentState = STOPPING;
  stateStartTime = millis();
  lastBlinkTime = millis();
  ledState = false; // Initialer LED-Zustand
  Serial.println("STOP");
  Serial.flush(); // Sicherstellen, dass die Nachricht gesendet wird
}

void handleRecording() {
  int bytesRead = I2S.read(sampleBuffer, bufferSize * sizeof(int32_t));
  int samplesRead = bytesRead / sizeof(int32_t);

  if (samplesRead > 0) {
    for (int i = 0; i < samplesRead; i++) {
      int32_t sample = sampleBuffer[i] >> 16;

      sample = sample * gain;
      if (sample > 32767) sample = 32767;
      if (sample < -32768) sample = -32768;
      processedSamples[i] = (int16_t)sample;
    }

    // Verarbeitete Samples über Serial senden
    Serial.write((byte*)processedSamples, samplesRead * sizeof(int16_t));

    sampleCount += samplesRead;
    if (sampleCount % sampleRate == 0) {
      Serial.println("1 Sekunde Daten gesendet.");
    }
  }
}

void handleStopping() {
  unsigned long currentMillis = millis();

  // Blinken der LED
  if (currentMillis - lastBlinkTime >= LED_BLINK_INTERVAL) {
    lastBlinkTime = currentMillis;
    ledState = !ledState;
    digitalWrite(ledPin, ledState ? HIGH : LOW);
  }

  // Prüfen, ob die Fade-Out-Zeit abgelaufen ist
  if (currentMillis - stateStartTime >= FADE_OUT_DELAY) {
    recording = false;
    digitalWrite(ledPin, LOW);
    currentState = IDLE;
  }

  // Fortsetzen der Aufnahme bis zur Beendigung
  handleRecording();
}
