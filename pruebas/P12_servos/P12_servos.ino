// P12: prueba de los servos en la IdeaBoard (ESP32)
// Servo 1 (SG92R, ToF) en IO25, servo 2 (MG90S, Sharp 1, esquina derecha del robot) en IO26
// y servo 3 (MG90S, Sharp 2, esquina izquierda del robot) en IO23 (filas GND, V+, IO del bloque izquierdo).
// Los numeros 0 a 180 son del servo, no angulos del robot (90 = centro).
// V+ = 5 V de la bornera (power bank) con la tapa puente SELECT en Vin.
// Serial Monitor a 115200 con "Nueva linea":
//   0 a 180    -> lleva el servo elegido a ese angulo (90 = centro)
//   s1, s2, s3 -> elige el servo
//   b          -> barrido del servo elegido de 45 a 135 grados (+-45 alrededor del centro) a 125 grados/s
//   c          -> barrido completo del servo elegido de 0 a 180 grados a 125 grados/s
//   t          -> los 3 servos barren juntos de 45 a 135 grados (prueba de corriente)
//   p          -> para el barrido
// Senal del servo con ledc del nucleo esp32 (sin libreria)

// ---- Pines ----
const int N_SERVOS = 3;
const int PIN_SERVO[N_SERVOS] = {25, 26, 23};

// ---- Servo (hoja MG90S de Tower Pro) ----
const int FREC_SERVO = 50;     // Hz: una posicion nueva cada 20 ms
const int RESOLUCION = 14;     // bits del PWM: 16384 pasos en 20 ms (1.2 us por paso)
const int PULSO_MIN = 500;     // us en 0 grados
const int PULSO_MAX = 2500;    // us en 180 grados
// 25 oct: era 1000-2000 us (hoja: "~1 ms = -90, ~2 ms = +90"), pero asi giraban solo +-45.
// Ajustar con el transportador (tarea A2-06); si el servo zumba en un extremo, llego a su tope.

// ---- Barrido ----
const unsigned long T_MS = 20;  // periodo del bucle = periodo de la senal del servo
const float PASO = 2.5;         // grados por ciclo: 2.5 / 0.020 s = 125 grados/s

int servo = 0;                  // servo elegido (0 = servo 1, 1 = servo 2, 2 = servo 3)
float angulo[N_SERVOS] = {90, 90, 90};   // ultimo angulo mandado a cada servo
bool barriendo = false;
bool todos = false;             // true: los 3 servos barren juntos
float limiteMin = 45;
float limiteMax = 135;
float sentido = 1;              // +1 sube, -1 baja
unsigned long tInicioPasada = 0;
unsigned long tAnterior = 0;

// serial
char linea[16];
int largo = 0;

void setup() {
  Serial.begin(115200);
  delay(500);
  for (int i = 0; i < N_SERVOS; i++) {
    if (!ledcAttach(PIN_SERVO[i], FREC_SERVO, RESOLUCION)) {
      Serial.print("Error: no se pudo configurar el PWM del pin ");
      Serial.println(PIN_SERVO[i]);
    }
    moverServo(i, 90);
  }
  Serial.println("P12 lista. Los 3 servos al centro. Servo elegido: 1 (IO25).");
  Serial.println("Comandos: 0-180, s1, s2, s3, b, c, t, p");
  tAnterior = millis();
}

void loop() {
  leerSerial();

  // ---- bucle temporizado de 20 ms ----
  unsigned long ahora = millis();
  if (ahora - tAnterior < T_MS) return;
  tAnterior += T_MS;
  if (barriendo) avanzarBarrido(ahora);
}

// angulo (grados) -> ancho de pulso (us) -> cuentas del PWM
void moverServo(int i, float grados) {
  grados = constrain(grados, 0, 180);
  angulo[i] = grados;
  float pulso = PULSO_MIN + (PULSO_MAX - PULSO_MIN) * grados / 180.0;
  uint32_t cuentas = pulso * (1 << RESOLUCION) / 20000.0;   // 20000 us = periodo de 50 Hz
  ledcWrite(PIN_SERVO[i], cuentas);
}

// mueve el servo un PASO; en cada extremo cambia de sentido e imprime cuanto duro la pasada
void avanzarBarrido(unsigned long ahora) {
  float a = angulo[servo] + sentido * PASO;
  bool extremo = false;
  if (a >= limiteMax) { a = limiteMax; extremo = true; }
  if (a <= limiteMin) { a = limiteMin; extremo = true; }
  if (todos) {
    for (int i = 0; i < N_SERVOS; i++) moverServo(i, a);
  } else {
    moverServo(servo, a);
  }

  // B,t_ms,angulo
  Serial.print("B,");
  Serial.print(ahora);
  Serial.print(",");
  Serial.println(a, 1);

  if (extremo) {
    // E,t_ms,angulo,duracion_pasada_ms
    Serial.print("E,");
    Serial.print(ahora);
    Serial.print(",");
    Serial.print(a, 1);
    Serial.print(",");
    Serial.println(ahora - tInicioPasada);
    sentido = -sentido;
    tInicioPasada = ahora;
  }
}

// lee lo que llego por el serial, sin esperar
void leerSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (largo > 0) {
        linea[largo] = '\0';
        procesarLinea();
        largo = 0;
      }
    } else if (largo < 15) {
      linea[largo] = c;
      largo++;
    }
  }
}

void procesarLinea() {
  char c = linea[0];

  if (c == 'b' || c == 'c' || c == 't') {
    // b y t: +-45 alrededor del centro; c: recorrido completo; t: los 3 servos a la vez
    limiteMin = (c == 'c') ? 0 : 45;
    limiteMax = (c == 'c') ? 180 : 135;
    todos = (c == 't');
    if (todos) {
      servo = 0;                        // el servo 1 lleva la cuenta del angulo
      for (int i = 0; i < N_SERVOS; i++) moverServo(i, limiteMin);
    } else {
      moverServo(servo, limiteMin);     // empieza en un extremo para medir una pasada completa
    }
    sentido = 1;
    barriendo = true;
    tInicioPasada = millis();
    Serial.print("Barrido de ");
    Serial.print(limiteMin, 0);
    Serial.print(" a ");
    Serial.print(limiteMax, 0);
    Serial.println(" grados a 125 grados/s");
    return;
  }

  if (c == 'p') {
    barriendo = false;
    todos = false;
    Serial.print("Barrido parado en ");
    Serial.println(angulo[servo], 1);
    return;
  }

  if (c == 's' && linea[1] >= '1' && linea[1] <= '3') {
    barriendo = false;
    todos = false;
    servo = linea[1] - '1';
    Serial.print("Servo ");
    Serial.print(servo + 1);
    Serial.print(" (IO");
    Serial.print(PIN_SERVO[servo]);
    Serial.println(")");
    return;
  }

  if (c >= '0' && c <= '9') {
    int grados = atoi(linea);
    if (grados > 180) {
      Serial.println("Error: el angulo va de 0 a 180");
      return;
    }
    barriendo = false;
    todos = false;
    moverServo(servo, grados);
    Serial.print("Servo ");
    Serial.print(servo + 1);
    Serial.print(" a ");
    Serial.print(grados);
    Serial.println(" grados");
    return;
  }

  Serial.println("Error: comandos 0-180, s1, s2, s3, b, c, t, p");
}
