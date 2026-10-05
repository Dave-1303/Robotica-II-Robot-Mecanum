// Teensy 4.1: identificacion PWM (respuesta al escalon de una rueda)
// Codigo de Desonu. Ajustes del 5 oct: pines de las ruedas 3 y 4, signos medidos,
// PWM de prueba dentro de la zona donde giran las ruedas, y la linea de omega.
// Ruedas levantadas. Monitor USB Serial: 1..4 iniciar rueda, s/S parar.
// CSV: rueda,t_s,dt_s,pwm,duty,omega_rad_s,rpm
// 0..1s reposo, 1..4s PWM_INICIAL, 4..8s PWM_FINAL, 8..9s apagado.
#include <Arduino.h>
#include <stdio.h>

const int PIN_EN[4]  = {2, 3, 5, 4};    // trasero: MOTORA = rueda 4, MOTORB = rueda 3
const int PIN_IN1[4] = {6, 8, 24, 10};
const int PIN_IN2[4] = {7, 9, 25, 11};
const int PIN_A[4]   = {28, 30, 36, 34};
const int PIN_B[4]   = {29, 31, 37, 35};

const int PWM_INICIAL = 210;   // las ruedas arrancan desde quietas con ~200-210
const int PWM_FINAL = 250;
const int SIGNO_MOTOR[4] = {1, -1, 1, -1};     // medidos el 5 oct
const int SIGNO_ENCODER[4] = {-1, 1, -1, 1};
const float CUENTAS_VUELTA = 900.0f;
const float DOS_PI = 6.28318530718f;
const unsigned long PERIODO_MS = 50;
const unsigned long REPOSO_MS = 1000;
const unsigned long TIEMPO_INICIAL_MS = 3000;
const unsigned long TIEMPO_FINAL_MS = 4000;
const unsigned long APAGADO_MS = 1000;
const unsigned long CAMBIO_MS = REPOSO_MS + TIEMPO_INICIAL_MS;
const unsigned long PARADA_MS = CAMBIO_MS + TIEMPO_FINAL_MS;
const unsigned long FIN_MS = PARADA_MS + APAGADO_MS;

volatile long cuentas[4] = {0, 0, 0, 0};
int rueda = 0;
int pwmAplicado = 0;
bool ensayoActivo = false;
long cuentasAnt = 0;
unsigned long inicioMs = 0, anteriorMs = 0;
unsigned long filasPerdidas = 0;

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

void moverMotor(int i, int valor) {
  int v = constrain(valor, -255, 255) * SIGNO_MOTOR[i];
  analogWrite(PIN_EN[i], 0);
  digitalWrite(PIN_IN1[i], v > 0 ? HIGH : LOW);
  digitalWrite(PIN_IN2[i], v < 0 ? HIGH : LOW);
  analogWrite(PIN_EN[i], abs(v));
}
void pararTodos() {
  for (int i=0; i<4; ++i) moverMotor(i, 0);
  pwmAplicado=0;
  ensayoActivo=false;
}
void imprimirFila(unsigned long ahora, float dt, float omega) {
  char fila[140];
  int n=snprintf(fila, sizeof(fila), "%d,%.3f,%.3f,%d,%.6f,%.5f,%.3f\n",
      rueda+1, (ahora-inicioMs)/1000.0f, dt, pwmAplicado,
      pwmAplicado/255.0f, omega, omega*60.0f/DOS_PI);
  if (n>0 && n<(int)sizeof(fila) && Serial.availableForWrite()>=n)
    Serial.write((const uint8_t*)fila,n);
  else ++filasPerdidas;
}
void iniciarEnsayo(int i) {
  pararTodos();
  rueda=i;
  noInterrupts();
  cuentasAnt=cuentas[rueda];
  inicioMs=millis();
  anteriorMs=inicioMs;
  interrupts();
  filasPerdidas=0;
  Serial.println("rueda,t_s,dt_s,pwm,duty,omega_rad_s,rpm");
  ensayoActivo=true;
  imprimirFila(inicioMs,0.0f,0.0f);
}

void setup() {
  analogWriteResolution(8);
  for(int i=0;i<4;++i) {
    digitalWrite(PIN_EN[i],LOW);
    pinMode(PIN_EN[i],OUTPUT);
    analogWrite(PIN_EN[i],0);
    digitalWrite(PIN_IN1[i],LOW); pinMode(PIN_IN1[i],OUTPUT);
    digitalWrite(PIN_IN2[i],LOW); pinMode(PIN_IN2[i],OUTPUT);
    pinMode(PIN_A[i],INPUT_PULLUP);
    pinMode(PIN_B[i],INPUT_PULLUP);
  }
  pararTodos();
  attachInterrupt(digitalPinToInterrupt(PIN_A[0]),isrA1,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[0]),isrB1,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[1]),isrA2,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[1]),isrB2,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[2]),isrA3,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[2]),isrB3,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_A[3]),isrA4,CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_B[3]),isrB4,CHANGE);
  Serial.begin(115200);
}

void loop() {
  for (int n=0;n<16 && Serial.available()>0;++n) {
    char c=Serial.read();
    if(c=='s' || c=='S') {
      pararTodos(); Serial.println("# Parada manual.");
    } else if(c>='1' && c<='4') {
      if(ensayoActivo) Serial.println("# Ensayo activo; enviar s y esperar reposo.");
      else iniciarEnsayo(c-'1');
    }
  }
  if(!ensayoActivo) return;
  if(!Serial) { pararTodos(); return; }

  unsigned long ahora=millis();
  if(ahora-anteriorMs < PERIODO_MS) return;
  noInterrupts();
  long actuales=cuentas[rueda];
  ahora=millis();
  interrupts();
  float dt=(ahora-anteriorMs)/1000.0f;
  float omega=SIGNO_ENCODER[rueda]*DOS_PI*(actuales-cuentasAnt)/(CUENTAS_VUELTA*dt);
  cuentasAnt=actuales;
  anteriorMs=ahora;

  unsigned long t=ahora-inicioMs;
  int siguiente=0;
  if(t>=REPOSO_MS && t<CAMBIO_MS) siguiente=PWM_INICIAL;
  else if(t>=CAMBIO_MS && t<PARADA_MS) siguiente=PWM_FINAL;
  if(siguiente!=pwmAplicado) {
    moverMotor(rueda,siguiente);
    pwmAplicado=siguiente;
  }
  imprimirFila(ahora,dt,omega);
  if(t>=FIN_MS) {
    pararTodos();
    Serial.print("# Fin. Filas perdidas="); Serial.println(filasPerdidas);
  }
}
