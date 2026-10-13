// P1: mover una rueda a la vez desde el Serial Monitor y leer su encoder
// Sirve para: ver que cada motor gira, sacar los signos y medir la corriente
// Comandos: 1-4 elegir rueda | f adelante | r atras | s parar | + / - PWM de 10 en 10 | z conteo a cero

// ---- Pines (rueda 1, 2, 3, 4) ----
const int PIN_EN[4]  = {2, 3, 5, 4};       // PWM al ENA / ENB (trasero: MOTORA = rueda 4, MOTORB = rueda 3)
const int PIN_IN1[4] = {6, 8, 24, 10};
const int PIN_IN2[4] = {7, 9, 25, 11};
const int PIN_A[4]   = {28, 30, 36, 34};   // amarillo
const int PIN_B[4]   = {29, 31, 37, 35};   // verde

// ---- Datos ----
const float CUENTAS_VUELTA = 900.0;   // 4X, medido en la P3

// ---- Variables ----
volatile long cuentas[4] = {0, 0, 0, 0};
int rueda = 0;       // 0 a 3 (rueda 1 a 4)
int pwm = 100;       // 0 a 255
int sentido = 0;     // 1 adelante, -1 atras, 0 parado
long cuentasAnt = 0;
unsigned long tAnterior = 0;

// ---- Encoders (4X) ----
void contarA(int i) {
  if (digitalRead(PIN_A[i]) == digitalRead(PIN_B[i])) cuentas[i]++;
  else cuentas[i]--;
}

void contarB(int i) {
  if (digitalRead(PIN_A[i]) != digitalRead(PIN_B[i])) cuentas[i]++;
  else cuentas[i]--;
}

void isrA1() { contarA(0); }
void isrB1() { contarB(0); }
void isrA2() { contarA(1); }
void isrB2() { contarB(1); }
void isrA3() { contarA(2); }
void isrB3() { contarB(2); }
void isrA4() { contarA(3); }
void isrB4() { contarB(3); }

// ---- Motores ----
void moverMotor(int i, int valor) {   // valor de -255 a 255
  if (valor > 0) {
    digitalWrite(PIN_IN1[i], HIGH);
    digitalWrite(PIN_IN2[i], LOW);
  } else if (valor < 0) {
    digitalWrite(PIN_IN1[i], LOW);
    digitalWrite(PIN_IN2[i], HIGH);
  } else {
    digitalWrite(PIN_IN1[i], LOW);
    digitalWrite(PIN_IN2[i], LOW);
  }
  analogWrite(PIN_EN[i], abs(valor));
}

void setup() {
  // primero: todos los pines de motor en LOW
  for (int i = 0; i < 4; i++) {
    pinMode(PIN_IN1[i], OUTPUT);
    pinMode(PIN_IN2[i], OUTPUT);
    pinMode(PIN_EN[i], OUTPUT);
    moverMotor(i, 0);
  }

  for (int i = 0; i < 4; i++) {
    pinMode(PIN_A[i], INPUT_PULLUP);
    pinMode(PIN_B[i], INPUT_PULLUP);
  }
  attachInterrupt(digitalPinToInterrupt(PIN_A[0]), isrA1, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[0]), isrB1, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[1]), isrA2, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[1]), isrB2, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[2]), isrA3, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[2]), isrB3, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[3]), isrA4, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[3]), isrB4, CHANGE);

  Serial.begin(115200);
}

void loop() {
  // ---- comandos ----
  if (Serial.available() > 0) {
    char c = Serial.read();
    if (c >= '1' && c <= '4') {
      moverMotor(rueda, 0);      // parar la rueda anterior
      sentido = 0;
      rueda = c - '1';
      noInterrupts();
      cuentasAnt = cuentas[rueda];
      interrupts();
    }
    if (c == 'f') sentido = 1;
    if (c == 'r') sentido = -1;
    if (c == 's') sentido = 0;
    if (c == '+') pwm = min(pwm + 10, 255);
    if (c == '-') pwm = max(pwm - 10, 0);
    if (c == 'z') {
      noInterrupts();
      cuentas[rueda] = 0;
      interrupts();
      cuentasAnt = 0;
    }
    moverMotor(rueda, sentido * pwm);
  }

  // ---- imprimir cada 200 ms ----
  if (millis() - tAnterior >= 200) {
    tAnterior = millis();

    noInterrupts();
    long c = cuentas[rueda];
    interrupts();

    float vel = (c - cuentasAnt) * 2.0 * PI / (CUENTAS_VUELTA * 0.2);   // rad/s
    cuentasAnt = c;

    Serial.print("rueda=");
    Serial.print(rueda + 1);
    Serial.print("  pwm=");
    Serial.print(pwm);           // el PWM guardado, aunque este parada
    if (sentido > 0) Serial.print(" adelante");
    else if (sentido < 0) Serial.print(" atras");
    else Serial.print(" parada");
    Serial.print("  cuentas=");
    Serial.print(c);
    Serial.print("  vel=");
    Serial.print(vel, 2);
    Serial.println(" rad/s");
  }
}
