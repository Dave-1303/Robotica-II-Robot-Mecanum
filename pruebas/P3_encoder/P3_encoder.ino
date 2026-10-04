// P3: lectura de un encoder (canales A y B) con interrupciones
// Conexion: azul -> 3v, negro -> G, amarillo -> pin 2, verde -> pin 3

// ---- Pines ----
const int PIN_ENC_A = 2;   // amarillo
const int PIN_ENC_B = 3;   // verde

// ---- Variables ----
volatile long cuentas = 0;      // la cambian las interrupciones
unsigned long tAnterior = 0;    // para imprimir cada 200 ms

// ---- Interrupciones (4X: cuenta cada cambio de A y de B) ----
void isrA() {
  if (digitalRead(PIN_ENC_A) == digitalRead(PIN_ENC_B)) cuentas++;
  else cuentas--;
}

void isrB() {
  if (digitalRead(PIN_ENC_A) != digitalRead(PIN_ENC_B)) cuentas++;
  else cuentas--;
}

void setup() {
  pinMode(PIN_ENC_A, INPUT);   // el encoder ya trae sus pull-up
  pinMode(PIN_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_A), isrA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_B), isrB, CHANGE);
  Serial.begin(115200);
}

void loop() {
  // mandar r por el serial para poner el conteo en cero
  if (Serial.available() > 0) {
    if (Serial.read() == 'r') {
      noInterrupts();
      cuentas = 0;
      interrupts();
    }
  }

  // imprimir cada 200 ms (sin delay)
  if (millis() - tAnterior >= 200) {
    tAnterior = millis();

    noInterrupts();      // copiar sin que cambie a medias
    long c = cuentas;
    interrupts();

    Serial.print("A=");
    Serial.print(digitalRead(PIN_ENC_A));
    Serial.print(" B=");
    Serial.print(digitalRead(PIN_ENC_B));
    Serial.print("  cuentas=");
    Serial.println(c);
  }
}
