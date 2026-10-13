// P2 y P4: barrido de PWM en una rueda y su velocidad con el encoder
// Saca el PWM minimo (P2) y la curva velocidad contra PWM (P4)
// Comandos: 1-4 barrer esa rueda | a barrer las 4, una por una
// Robot con las ruedas en el aire. Solo se mueve una rueda a la vez.

// ---- Pines (rueda 1, 2, 3, 4) ----
const int PIN_EN[4]  = {2, 3, 5, 4};       // PWM al ENA / ENB (trasero: MOTORA = rueda 4, MOTORB = rueda 3)
const int PIN_IN1[4] = {6, 8, 24, 10};
const int PIN_IN2[4] = {7, 9, 25, 11};
const int PIN_A[4]   = {28, 30, 36, 34};   // amarillo
const int PIN_B[4]   = {29, 31, 37, 35};   // verde

// ---- Datos ----
const float CUENTAS_VUELTA = 900.0;   // 4X, medido en la P3
const int PASOS[] = {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 160, 180, 200, 220, 240, 255};
const int N_PASOS = 19;
const float V_ARRANQUE = 0.5;   // rad/s: desde aqui se cuenta como "ya gira"

// ---- Variables ----
volatile long cuentas[4] = {0, 0, 0, 0};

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

long leerCuentas(int i) {
  noInterrupts();
  long c = cuentas[i];
  interrupts();
  return c;
}

// Barre una rueda en un sentido (signo = 1 o -1). Imprime: rueda,pwm,vel
void barrer(int i, int signo) {
  int pwmMin = -1;
  float velMax = 0;

  for (int k = 0; k < N_PASOS; k++) {
    int pwm = signo * PASOS[k];
    moverMotor(i, pwm);
    delay(1000);                      // esperar a que la velocidad se estabilice

    long c0 = leerCuentas(i);
    delay(1000);                      // medir durante 1 s
    long c1 = leerCuentas(i);
    float vel = (c1 - c0) * 2.0 * PI / CUENTAS_VUELTA;   // rad/s

    Serial.print(i + 1);
    Serial.print(",");
    Serial.print(pwm);
    Serial.print(",");
    Serial.println(vel, 2);

    if (pwmMin < 0 && fabs(vel) > V_ARRANQUE) pwmMin = PASOS[k];
    if (fabs(vel) > velMax) velMax = fabs(vel);
  }
  moverMotor(i, 0);

  Serial.print("# rueda ");
  Serial.print(i + 1);
  Serial.print(signo > 0 ? " adelante" : " atras");
  Serial.print(": PWM minimo ~");
  Serial.print(pwmMin);
  Serial.print(", vel maxima ");
  Serial.print(velMax, 2);
  Serial.println(" rad/s");
  delay(1000);
}

void barrerRueda(int i) {
  barrer(i, 1);
  barrer(i, -1);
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
  if (Serial.available() > 0) {
    char c = Serial.read();
    if (c >= '1' && c <= '4') {
      Serial.println("rueda,pwm,vel_rad_s");
      barrerRueda(c - '1');
    }
    if (c == 'a') {
      Serial.println("rueda,pwm,vel_rad_s");
      for (int i = 0; i < 4; i++) barrerRueda(i);
    }
  }
}
