// ============================================================================
// MT9005 - 2S 2026 - Modulo de locomocion - Teensy 4.1
// Punto 4: bucle temporizado (cada 50 ms con millis):
//   1) velocidad angular de cada rueda (encoder 4X por pulsos, 900 cuentas/vuelta)
//   2) velocidad deseada de cada rueda (cinematica inversa mecanum)
//   3) PWM de salida: prealimentacion + PI por rueda con anti-windup
// Puntos 1-3 (boton, IR, serial) estan en LocomocionInterrupts.h.
//
// Arreglos [i] = RUEDA FISICA: 0 delantera izq (1), 1 delantera der (2),
//                              2 trasera izq (3),   3 trasera der (4).
// Comandos por USB: "vx,vy,omega" enteros en mm/s, mm/s y grados/s.
// 26 oct: los comandos, avisos y telemetria van por PUERTO (Serial1, pines 0 y 1, desde la IdeaBoard),
// definido en LocomocionInterrupts.h. Era Serial (USB).
// ============================================================================
#include <Arduino.h>
#include <math.h>
#include <stdio.h>
#include "LocomocionInterrupts.h"

// ------------------------------------------------------ Pines y mapeos ------
// Por CANAL ELECTRICO (como esta cableado).
constexpr int EN[4]  = {2, 3, 4, 5};
constexpr int IN1[4] = {6, 8, 10, 24};
constexpr int IN2[4] = {7, 9, 11, 25};
constexpr int A[4]   = {28, 30, 34, 36};
constexpr int B[4]   = {29, 31, 35, 37};
// Rueda fisica -> canal electrico y signos (las conexiones traseras van cruzadas).
constexpr int CANAL_MOTOR[4]   = {0, 1, 3, 2};
constexpr int GRUPO_ENCODER[4] = {0, 1, 3, 2};
constexpr int SIGNO_MOTOR[4]   = {1, -1, 1, -1};
constexpr int SIGNO_ENCODER[4] = {-1, 1, -1, 1};

// Comprobaciones en compilacion: ningun pin repetido entre modulos.
constexpr bool en4(const int (&a)[4], int p) { return a[0]==p || a[1]==p || a[2]==p || a[3]==p; }
constexpr bool ocupado(int p) { return en4(EN,p) || en4(IN1,p) || en4(IN2,p) || en4(A,p) || en4(B,p); }
static_assert(!ocupado(Locomocion::PIN_BOTON) && !ocupado(Locomocion::PIN_IR[0]) &&
              !ocupado(Locomocion::PIN_IR[1]) && !ocupado(Locomocion::PIN_LED),
              "Boton, IR o LED comparten pin con motores o encoders.");
constexpr bool driverCoincide(int c) {
  return Locomocion::PIN_MOTOR[c].in1 == IN1[c] && Locomocion::PIN_MOTOR[c].in2 == IN2[c] &&
         Locomocion::PIN_MOTOR[c].enable == EN[c];
}
static_assert(driverCoincide(0) && driverCoincide(1) && driverCoincide(2) && driverCoincide(3),
              "PIN_MOTOR del archivo de interrupciones no coincide con EN/IN1/IN2.");

// ---------------------------------------------------------- Parametros ------
constexpr float DOS_PI = 6.28318530718f;
constexpr float CPR = 900.0f;            // cuentas por vuelta de RUEDA en 4X (medido)
constexpr float RADIO = 0.030f;          // m
constexpr float K_GEOMETRICO = 0.180f;   // m, l + w
constexpr uint32_t TS_MS = 50;           // periodo del bucle
constexpr uint32_t DT_MAX_US = 75000;    // periodo maximo tolerado (1.5 T)
// 28 nov: bateria 2S (~8 V) en VMS en vez del PowerBoost (5.2 V). Las tablas y el PI se hicieron con ~5 V,
// asi que el control sigue en "PWM de 5 V" y al escribir al pin se multiplica por ESCALA_PWM.
// 28 nov: 0.6 salio al aire; en el piso andando usa lo que da la tabla con FF_PISO si es 0.7
constexpr float ESCALA_PWM = 0.7f;
constexpr float PWM_MAX = 255.0f / ESCALA_PWM;   // 364 "de 5 V" = 255 en el pin (era 255, 8 bits)
constexpr float W_MAX = 6.0f;            // rad/s, limite de referencia (peor caso: lateral en piso)
constexpr float ACEL_REF = 4.0f;         // rad/s^2, rampa de referencia
constexpr float W_OBJ_MIN = 0.001f;      // rad/s, debajo se considera referencia cero
constexpr float W_QUIETA = 0.5f;         // rad/s, rueda considerada detenida
constexpr float TASA_DESPEGUE = 200.0f;  // PWM/s, rampa de PWM mientras la rueda no despega
constexpr float FACTOR_TRASPASO = 0.3f;  // 1 = sin salto al pasar al PI; bajar (p. ej. 0.7) si sobrepasa en piso
                                         // 5 oct: era 1.0 (pidiendo 5 rad/s llegaba a 8-9 en el aire y ~7 en el piso)

// PI por rueda fisica (error en rad/s -> PWM). Metodo lambda, lambda = 0.30 s.
// 26 nov: KP x4 (antes {1.2668, 1.1710, 1.3438, 0.9834}, del aire con tau ~0.07 s).
// En el piso tau ~0.25 s y KP = tau/(K*lambda), KI = 1/(K*lambda) no cambia.
constexpr float KP[4]  = {5.06720916f, 4.68412904f, 5.37539332f, 3.93377112f};
constexpr float KI[4]  = {18.60252096f, 22.27672532f, 22.70939295f, 18.74861700f};
constexpr float KAW    = 3.33333333f;    // 1/s = 1/lambda, anti-windup por back-calculation

// Prealimentacion: PWM = U0 + M*|w_ref|, [rueda][0 adelante, 1 atras].
// Ajuste lineal de la Prueba 2 (ruedas levantadas, regimen a 3 y 6 rad/s).
constexpr float FF_U0[4][2] = {{116.6f, 131.4f}, {102.3f, 116.0f},
                               {104.8f, 105.2f}, {116.4f, 120.0f}};
constexpr float FF_M[4][2]  = {{9.80f, 8.43f}, {10.68f, 9.48f},
                               {10.18f, 10.96f}, {10.13f, 9.90f}};
// 26 nov: en el piso cada rueda pide mas PWM que en el aire (registro t=3 con 50,0,0 y 100,0,0).
// Promedio de dos puntos: PWM con que se para (~0 rad/s) y PWM medio a 3.33 rad/s, menos la tabla.
// Sin esto, a 50 mm/s el PI bajaba el PWM a ~150, la rueda se paraba y el robot iba a saltos.
constexpr float FF_PISO[4] = {43.0f, 57.0f, 46.0f, 48.0f};
// 30 nov: de lado giran todos los rodillos. En el piso las ruedas despegaban con 300-364 internos,
// al pasar al PI bajaban a ~220 y con ~250 se volvian a parar: iban a pulsos (prueba_lado.py, 0,80,0).
// Solo si el comando es de lado (|vy| >= 20 mm/s y >= |vx|); adelante y girando no cambia nada.
constexpr float FF_LADO = 100.0f;        // PWM extra de la prealimentacion de lado
// 30 nov: de lado, ya girando, el PWM no baja de esto (interno; ~190 en el pin). Se paran con ~250-265.
// Primero era el 85 % del PWM con que despego: si despegaba con 364 quedaba en 310 y se pasaba (5-8 rad/s
// pidiendo 4), y si despegaba con 286 quedaba en 243 y se paraba.
constexpr float PISO_LADO = 270.0f;

// Protecciones (heredadas de las pruebas).
constexpr int PWM_ALTO = (int)(0.9f * PWM_MAX), PERIODOS_SIN_PULSOS = 15;   // 0.75 s. 28 nov: era 180; con 2S cortaba el despegue a 108 en el pin
constexpr int PWM_SENTIDO = 80, PERIODOS_SENTIDO = 4;     // 0.20 s

// 5 oct: antes LOG_SERIAL = true (registro L,... siempre). Ahora se elige con el comando t:
// 0 nada, 1 ruedas (d = referencia, m = medida), 2 robot (pedido / estimado), 3 registro completo L,...

// ------------------------------------------------------------- Encoders -----
// 4X: interrupcion CHANGE en A y B. Misma logica con la que se midieron los signos.
volatile long cuentas[4] = {0, 0, 0, 0};   // por canal electrico
void contarA(int g) { if (digitalRead(A[g]) == digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
void contarB(int g) { if (digitalRead(A[g]) != digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
void a1() { contarA(0); } void b1() { contarB(0); }
void a2() { contarA(1); } void b2() { contarB(1); }
void a3() { contarA(2); } void b3() { contarB(2); }
void a4() { contarA(3); } void b4() { contarB(3); }
void (*const ISR_A[4])() = {a1, a2, a3, a4};
void (*const ISR_B[4])() = {b1, b2, b3, b4};

// --------------------------------------------------------------- Estado -----
long anteriores[4] = {0, 0, 0, 0};       // por canal electrico
float w[4] = {0, 0, 0, 0};               // rad/s medida
float objetivo[4] = {0, 0, 0, 0};        // rad/s cinematica (saturada)
float ref[4] = {0, 0, 0, 0};             // rad/s tras la rampa
float integral[4] = {0, 0, 0, 0};        // PWM
float uDesp[4] = {0, 0, 0, 0};           // PWM de despegue
int pwm[4] = {0, 0, 0, 0};               // PWM con signo aplicado
int dir[4] = {0, 0, 0, 0};               // +1, -1 o 0
int quietas[4] = {0, 0, 0, 0};           // periodos seguidos casi detenida
bool despegue[4] = {false, false, false, false};
bool deLado = false;                     // 30 nov: el comando es de lado
int sinPulsos[4] = {0, 0, 0, 0}, sentidoMal[4] = {0, 0, 0, 0};
float vxEst = 0, vyEst = 0, wzEst = 0;   // cinematica directa (depuracion)
uint32_t tAnteriorMs = 0, tAnteriorUs = 0, tEjecUs = 0;
bool estabaHabilitado = false;

// ------------------------------------------------------------- Salidas ------
// valor con signo en el sentido de la RUEDA FISICA. Antes de invertir o arrancar
// apaga EN, fija IN1/IN2 y luego aplica PWM. Valor 0 = motor libre.
void motor(int i, int valor) {
  valor = constrain(valor, -(int)PWM_MAX, (int)PWM_MAX);   // 28 nov: era +-255
  const int c = CANAL_MOTOR[i], electrico = valor * SIGNO_MOTOR[i];
  if (valor == 0) {
    analogWrite(EN[c], 0); digitalWrite(IN1[c], LOW); digitalWrite(IN2[c], LOW);
  } else {
    if (pwm[i] == 0 || (valor > 0) != (pwm[i] > 0)) {
      analogWrite(EN[c], 0);
      digitalWrite(IN1[c], electrico > 0 ? HIGH : LOW);
      digitalWrite(IN2[c], electrico < 0 ? HIGH : LOW);
    }
    analogWrite(EN[c], min(255, (int)lroundf(abs(valor) * ESCALA_PWM)));   // 28 nov: escala de la bateria 2S
  }
  pwm[i] = valor;
}

// Borra el estado del control. No escribe salidas: el freno lo aplica
// LocomocionInterrupts.h (boton, IR o falla).
void reiniciarControl() {
  for (int i = 0; i < 4; ++i) {
    integral[i] = ref[i] = uDesp[i] = 0;
    dir[i] = pwm[i] = sinPulsos[i] = sentidoMal[i] = 0;
    despegue[i] = false;
  }
}

void avisarFalla(const char* motivo, int rueda) {
  Locomocion::pararPorFalla();
  reiniciarControl();
  char buf[64];
  const int n = snprintf(buf, sizeof(buf), "FALLA,%s,%d\n", motivo, rueda + 1);
  if (n > 0 && PUERTO.availableForWrite() >= n) PUERTO.write((const uint8_t*)buf, n);   // 26 oct: era Serial
}

// ---------------------------------------- 1) Velocidad de cada rueda --------
void medirVelocidades(float dt, long dc[4]) {
  long actuales[4];
  noInterrupts();                                   // copia atomica
  for (int g = 0; g < 4; ++g) actuales[g] = cuentas[g];
  interrupts();
  for (int g = 0; g < 4; ++g) { dc[g] = actuales[g] - anteriores[g]; anteriores[g] = actuales[g]; }
  for (int i = 0; i < 4; ++i) {
    w[i] = SIGNO_ENCODER[i] * DOS_PI * dc[GRUPO_ENCODER[i]] / (CPR * dt);
    quietas[i] = fabsf(w[i]) < W_QUIETA ? min(quietas[i] + 1, 3) : 0;
  }
}

// ---------------------------------------- 2) Velocidad deseada --------------
void calcularObjetivos() {
  const Locomocion::Velocidades c = Locomocion::comando();  // ya en m/s y rad/s
  objetivo[0] = (c.vx_m_s - c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[1] = (c.vx_m_s + c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[2] = (c.vx_m_s + c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[3] = (c.vx_m_s - c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
  deLado = fabsf(c.vy_m_s) >= 0.020f && fabsf(c.vy_m_s) >= fabsf(c.vx_m_s);   // 30 nov
  // Saturacion proporcional: conserva la direccion del movimiento.
  float mayor = 0;
  for (int i = 0; i < 4; ++i) mayor = fmaxf(mayor, fabsf(objetivo[i]));
  if (mayor > W_MAX) for (int i = 0; i < 4; ++i) objetivo[i] *= W_MAX / mayor;
}

void cinematicaDirecta() {
  vxEst = RADIO / 4.0f * (w[0] + w[1] + w[2] + w[3]);
  vyEst = RADIO / 4.0f * (-w[0] + w[1] + w[2] - w[3]);
  wzEst = RADIO / (4.0f * K_GEOMETRICO) * (-w[0] + w[1] - w[2] + w[3]);
}

// ---------------------------------------- 3) PWM de cada rueda --------------
int controlar(int i, float dt) {
  if (fabsf(objetivo[i]) < W_OBJ_MIN) {                // paro: motor libre
    integral[i] = ref[i] = uDesp[i] = 0; dir[i] = 0; despegue[i] = false;
    return 0;
  }
  const int deseado = objetivo[i] > 0 ? 1 : -1;
  if (dir[i] != deseado) {                             // arranque o inversion
    integral[i] = ref[i] = uDesp[i] = 0;
    if (quietas[i] < 3) return 0;                      // esperar 3 periodos en reposo
    dir[i] = deseado; despegue[i] = true;
  }
  // 5 oct: si la rueda quedo quieta con referencia (falso despegue o se trabo), volver a despegue
  // (sigue desde el PWM que tenia, no desde la tabla)
  if (!despegue[i] && quietas[i] >= 3) { despegue[i] = true; uDesp[i] = abs(pwm[i]); }
  // Rampa de referencia.
  const float paso = ACEL_REF * dt;
  ref[i] += constrain(objetivo[i] - ref[i], -paso, paso);

  const int s = deseado > 0 ? 0 : 1;
  const float magRef = fmaxf(deseado * ref[i], 0.0f);
  const float uff = FF_U0[i][s] + FF_PISO[i] + FF_M[i][s] * magRef   // prealimentacion (26 nov: + piso)
                    + (deLado ? FF_LADO : 0.0f);                     // 30 nov: de lado
  const float e = deseado * (ref[i] - w[i]);           // error de magnitud
  float u;
  if (despegue[i]) {
    // Rueda aun detenida: el PWM sube desde uff a TASA_DESPEGUE, sin integrar.
    uDesp[i] = (uDesp[i] <= 0.0f) ? uff : fmaxf(uff, uDesp[i] + TASA_DESPEGUE * dt);
    u = fminf(uDesp[i], PWM_MAX);
    // 5 oct: era > W_QUIETA; una vibracion de 0.56 rad/s lo sacaba del despegue sin girar
    if (deseado * w[i] > 2 * W_QUIETA) {               // despego: pasa al PI sin salto
      despegue[i] = false;
      integral[i] = FACTOR_TRASPASO * (u - uff) - KP[i] * e;
    }
  } else {
    const float v = uff + KP[i] * e + integral[i];     // prealimentacion + PI
    u = constrain(v, 0.0f, PWM_MAX);                   // nunca invierte para frenar
    if (deLado) u = fmaxf(u, PISO_LADO);               // 30 nov: que no se pare (va con el anti-windup)
    integral[i] += dt * (KI[i] * e + KAW * (u - v));   // Euler + back-calculation
  }
  return deseado * (int)lroundf(u);
}

// Protecciones: PWM alto sin pulsos (motor o encoder desconectado) y
// encoder contando al reves del PWM (signos o cableado incorrectos).
bool revisarProtecciones(const long dc[4]) {
  for (int i = 0; i < 4; ++i) {
    const long d = dc[GRUPO_ENCODER[i]];
    sinPulsos[i] = (abs(pwm[i]) >= PWM_ALTO && labs(d) < 2) ? sinPulsos[i] + 1 : 0;
    if (sinPulsos[i] > PERIODOS_SIN_PULSOS) { avisarFalla("PWM_ALTO_SIN_ENCODER", i); return false; }
    sentidoMal[i] = (abs(pwm[i]) > PWM_SENTIDO && w[i] * (pwm[i] > 0 ? 1 : -1) < -W_QUIETA)
                    ? sentidoMal[i] + 1 : 0;
    if (sentidoMal[i] > PERIODOS_SENTIDO) { avisarFalla("SENTIDO_ENCODER", i); return false; }
  }
  return true;
}

void registrar(uint32_t tMs, uint32_t du) {
  // L,t_ms,dt_us,[ref,w,pwm] x4,vx_est,vy_est,wz_est,t_ejec_us
  char buf[200];
  const int n = snprintf(buf, sizeof(buf),
    "L,%lu,%lu,%.2f,%.2f,%d,%.2f,%.2f,%d,%.2f,%.2f,%d,%.2f,%.2f,%d,%.3f,%.3f,%.3f,%lu\n",
    (unsigned long)tMs, (unsigned long)du,
    ref[0], w[0], pwm[0], ref[1], w[1], pwm[1], ref[2], w[2], pwm[2], ref[3], w[3], pwm[3],
    vxEst, vyEst, wzEst, (unsigned long)tEjecUs);
  if (n > 0 && n < (int)sizeof(buf) && PUERTO.availableForWrite() >= n)   // 26 oct: era Serial
    PUERTO.write((const uint8_t*)buf, n);
}

// 5 oct: telemetria segun el modo elegido con t (formato del Serial Plotter en 1 y 2).
void imprimirTelemetria(uint32_t tMs, uint32_t du) {
  const uint8_t modo = Locomocion::telemetria();
  if (modo == 0) return;
  if (modo == 3) { registrar(tMs, du); return; }
  char buf[160];
  int n;
  if (modo == 1) {
    n = snprintf(buf, sizeof(buf), "d1:%.2f m1:%.2f d2:%.2f m2:%.2f d3:%.2f m3:%.2f d4:%.2f m4:%.2f\n",
                 ref[0], w[0], ref[1], w[1], ref[2], w[2], ref[3], w[3]);
  } else {
    const Locomocion::Velocidades c = Locomocion::comando();
    n = snprintf(buf, sizeof(buf), "vx:%ld vx_est:%.0f vy:%ld vy_est:%.0f w:%ld w_est:%.0f\n",
                 long(c.vx_mm_s), vxEst * 1000.0f, long(c.vy_mm_s), vyEst * 1000.0f,
                 long(c.omega_grados_s), wzEst * 180.0f / 3.14159265f);
  }
  if (n > 0 && n < (int)sizeof(buf) && PUERTO.availableForWrite() >= n)   // 26 oct: era Serial
    PUERTO.write((const uint8_t*)buf, n);
}

// ---------------------------------------------------- Bucle temporizado -----
void bucleTemporizado(uint32_t tMs) {
  const uint32_t t0 = micros();
  const uint32_t du = t0 - tAnteriorUs;                // tiempo real del periodo
  tAnteriorUs = t0;
  const float dt = du * 1e-6f;

  long dc[4];
  medirVelocidades(dt, dc);                            // 1)
  calcularObjetivos();                                 // 2)

  const bool hab = Locomocion::habilitado();
  if (hab && !estabaHabilitado) reiniciarControl();    // arranque limpio tras boton
  estabaHabilitado = hab;

  if (hab && du > DT_MAX_US) avisarFalla("PERIODO_MAYOR_75MS", -1);
  else if (!hab) reiniciarControl();                   // boton o IR: frenado por ISR
  else if (revisarProtecciones(dc)) {
    int u[4];
    for (int i = 0; i < 4; ++i) u[i] = controlar(i, dt);   // 3)
    // Comprobar permiso y escribir sin que una ISR del IR quede en medio.
    Locomocion::GuardiaIRQ guardia;
    if (Locomocion::habilitado()) for (int i = 0; i < 4; ++i) motor(i, u[i]);
  }

  cinematicaDirecta();
  tEjecUs = micros() - t0;
  imprimirTelemetria(tMs, du);
}

// ---------------------------------------------------------- Setup / loop ----
void setup() {
  analogWriteResolution(8);
  for (int c = 0; c < 4; ++c) {
    pinMode(A[c], INPUT_PULLUP);
    pinMode(B[c], INPUT_PULLUP);
  }
  Locomocion::iniciar();                               // motores en freno, boton, IR, LED
  for (int c = 0; c < 4; ++c) {
    attachInterrupt(digitalPinToInterrupt(A[c]), ISR_A[c], CHANGE);
    attachInterrupt(digitalPinToInterrupt(B[c]), ISR_B[c], CHANGE);
  }
  noInterrupts();
  for (int g = 0; g < 4; ++g) anteriores[g] = cuentas[g];
  interrupts();
  tAnteriorMs = millis();
  tAnteriorUs = micros();
}

void loop() {
  Locomocion::actualizarUSB();                         // punto 3: recepcion y avisos
  const uint32_t ahora = millis();
  if ((uint32_t)(ahora - tAnteriorMs) < TS_MS) return;
  tAnteriorMs += TS_MS;                                // sin acumular error de periodo
  if ((uint32_t)(ahora - tAnteriorMs) >= TS_MS) tAnteriorMs = ahora;  // resincroniza
  bucleTemporizado(ahora);
}
