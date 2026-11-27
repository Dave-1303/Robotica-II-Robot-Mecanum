// Percepcion: matriz de angulos y distancias del robot mecanum (Avance 2; 7 nov: corregido segun la revision)
// IdeaBoard (ESP32). Placa en el IDE: "ESP32 Dev Module". Serial Monitor a 115200 con "Nueva linea".
// Los 3 servos barren juntos +-45 grados; cada 40 ms se leen los 2 Sharp y el ToF.
// Cada lectura se pasa al centro del robot y cae en un angulo de la matriz, cada 5 grados,
// como la tabla de la Tarea 3: 0 = derecha, 90 = frente, 180 = izquierda.
// Donde dos sensores ven el mismo angulo se unifica con un promedio con pesos (w = 1/sigma^2, sigma de la Tarea 6).
// La matriz se renueva al final de cada pasada (cada 0.72 s); se envia si se pide (USB y Bluetooth "Robot-Mecanum"):
//   MATRIZ,t_ms,0:dist,5:dist,...,180:dist   (dist en cm desde el centro del robot, 999 = libre)
// Lineas que empiezan con # son para esta placa (mayusculas o minusculas):
//   #matriz -> prende o apaga la matriz al final de cada pasada
//   #tabla  -> la ultima matriz una sola vez, en dos columnas (angulo, distancia)
//   #crudo  -> prende o apaga cada lectura: L,t_ms,s,sharp1_mV,sharp2_mV,tof_mm,estado_tof
//   #centro -> prende o apaga los servos quietos en el centro (ToF al frente, Sharp 1 a -45, Sharp 2 a +45)
//   #auto   -> 9 nov: prende o apaga la maquina de estados (pestana Comportamiento). Un comando vx,vy,w la apaga.
// Las demas lineas (vx,vy,w  t  ESTADO?  IR?) se pasan a la Teensy por el UART (IO32 TX, IO33 RX).
// Si se corta el Bluetooth, se manda 0,0,0 a la Teensy.
// Librerias: VL53L1X de Pololu; BluetoothSerial viene con el nucleo esp32.

#include <Wire.h>
#include <VL53L1X.h>
#include "BluetoothSerial.h"

// ================= PINES =================
// servo 0 = ToF (SG92R), servo 1 = Sharp 1 (esquina derecha), servo 2 = Sharp 2 (esquina izquierda)
const int PIN_SERVO[3] = {25, 26, 23};
const int PIN_SHARP[2] = {35, 34};     // Sharp 1 (derecha) y Sharp 2 (izquierda), ADC1. 9 nov: era {34, 35}, cruzados (prueba de la mano)
const int PIN_SDA = 21;
const int PIN_SCL = 22;
const int PIN_TX_TEENSY = 32;          // al pin 0 (RX1) de la Teensy
const int PIN_RX_TEENSY = 33;          // del pin 1 (TX1) de la Teensy

// ================= SERVOS =================
const int PULSO_MIN = 500;             // us en 0 grados (P12)
const int PULSO_MAX = 2500;            // us en 180 grados
const int RESOLUCION = 14;
// angulo del sensor en el robot = PHI_CENTRO + SIGNO * (comando - 90)
// (confirmar con el transportador, tarea A2-06)
const float PHI_CENTRO[3] = {0, -45, 45};
const int SIGNO[3] = {1, -1, 1};

// ================= GEOMETRIA (mm, desde el centro del chasis) =================
// eje de cada servo y distancia del eje a la cara del sensor (27 oct: medidas con regla en el robot)
const float EJE_X[3] = {90, 80, 80};
const float EJE_Y[3] = {0, -95, 95};
const float R_SENSOR[3] = {20, 30, 30};

// ================= BARRIDO Y BUCLE =================
// 26 oct: con 20 ms el ciclo real medido era de 40 ms (lineas L cada 80 ms), asi que se usa 40 ms
const unsigned long T_MS = 40;         // 2 periodos de la senal del servo (50 Hz = 20 ms, hoja MG90S)
const float PASO = 5;                  // grados por ciclo: 5 / 0.040 s = 125 grados/s, pasada de 0.72 s
const float BARRIDO = 45;              // +-45 alrededor del centro
const int CICLOS_LECTURA = 1;          // leer cada ciclo = 40 ms (Sharp: una medicion cada 38.3 ms), una por sector de 5
const float RETRASO_GRADOS = 4;        // 8 nov: medido comparando los dos sentidos del barrido (~31 ms a 125 grados/s)

// ================= SENSORES =================
// Sharp: L[cm] = A / (V[V] - B) - K
// Sharp 1: curva de la Tarea 6 (10 a 80 cm). Sharp 2: medida el 9 nov (estereofon, 10 a 70 cm, error de 1 cm o menos)
const float SHARP_A[2] = {23.99, 25.75};
const float SHARP_B[2] = {0.116, 0.040};
const float SHARP_K[2] = {0, 5.4};         // corrimiento: el Sharp no mide exactamente desde su cara
const float SHARP_MIN_CM = 10;
// 8 nov: era 80; arriba de 50 cm la sigma pasa de 5 cm (Tarea 6) y salian lecturas falsas
// 9 nov: Sharp 1 hasta 35 cm; barriendo da lecturas falsas de 41-49 cm (ruido de los servos), de lejos manda el ToF
// 10 nov: Sharp 2 era 50; los dos hasta 35 cm, asi miden igual a los dos lados (lejos manda el ToF)
const float SHARP_MAX_CM[2] = {35, 35};   // Sharp 1 (derecha), Sharp 2 (izquierda)
const int TOF_MIN_MM = 40;             // 4 cm minimo (hoja, 3.3)
const int TOF_MAX_MM = 3000;           // tope de la matriz (300 cm)
const unsigned long TOF_BUDGET_US = 33000;   // minimo en modo largo (hoja, 2.5.2)
const unsigned long TOF_PERIODO_MS = 40;     // una medicion cada 40 ms, igual que los Sharp
const unsigned long TOF_SIN_DATOS_MS = 1000; // sin datos por 1 s -> se da por caido
const unsigned long TOF_REINTENTO_MS = 3000; // intentar iniciarlo otra vez cada 3 s

// ================= MATRIZ =================
// 7 nov: angulos de 0 a 180 (0 = derecha, 90 = frente, 180 = izquierda), como la Tarea 3
const int N_ANGULOS = 37;              // de 0 a 180 grados, cada 5
const float PASO_MATRIZ = 5;
const int LIBRE_CM = 999;              // ningun sensor vio algo en ese angulo
// unificar: promedio con pesos w = 1/sigma^2 (sigma de la Tarea 6, entre 20 y 70 cm)
const float SIGMA_CM[3] = {0.5, 5, 5};   // ToF, Sharp 1, Sharp 2
const float DIFERENCIA_MAX_CM = 15;      // si dos lecturas difieren mas que esto, gana la mas cercana
// 10 nov: el frente es solo del ToF. Los Sharp quedan para los costados (0-45 y 135-180).
//   El Sharp derecho, cuando apunta casi al frente, daba obstaculos falsos a ~42 cm en 75-85 grados,
//   y como gana la lectura mas cercana, tapaba al ToF (el robot giraba o frenaba sin nada adelante).
const float ANG_SOLO_TOF_MIN = 45;
const float ANG_SOLO_TOF_MAX = 135;

// ================= VARIABLES =================
BluetoothSerial SerialBT;
VL53L1X tof;

float sumaWD[N_ANGULOS];               // pasada actual: suma de peso * distancia de cada angulo
float sumaW[N_ANGULOS];                // pasada actual: suma de pesos (0 = sin datos)
int matriz[N_ANGULOS];                 // ultima matriz completa, en cm (la que se envia)
unsigned long tMatriz = 0;             // cuando se termino esa matriz (ms)
float s = -BARRIDO;                    // posicion de los servos respecto al centro (grados)
float sentido = 1;
unsigned long tAnterior = 0;
int ciclo = 0;
bool verMatriz = false;                // al encender no se imprime nada (#matriz la prende)
int mvAnterior[2] = {0, 0};            // 8 nov: lectura anterior de cada Sharp (filtro de picos)
bool modoCrudo = false;
bool modoCentro = false;               // 26 oct: servos quietos en el centro para revisar la alineacion
bool btConectado = false;
volatile int emparejamiento = 0;       // 1 = salio bien, -1 = fallo (lo marca el Bluetooth, lo avisa el loop)

bool tofOk = false;
bool tofAvisado = false;               // el aviso de ToF caido sale una sola vez, no cada reintento
bool tofNuevo = false;
int tofMm = -1;
int tofEstado = -1;
unsigned long tofUltimoMs = 0;
unsigned long tofReintentoMs = 0;

// una linea de texto por cada entrada: USB, Bluetooth y Teensy (la telemetria de la Teensy llega a ~150 caracteres)
struct Linea { char txt[200]; int largo; };
Linea lineaUSB = {"", 0};
Linea lineaBT = {"", 0};
Linea lineaTeensy = {"", 0};

// ================= SETUP Y LOOP =================
void setup() {
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_RX_TEENSY, PIN_TX_TEENSY);
  // 26 oct: Windows 11 no terminaba de emparejar. La libreria rechaza el emparejamiento si nadie confirma el numero;
  // asi la placa dice que no tiene pantalla ni teclado y acepta sola (como AUTO_PAIR del ejemplo SerialToSerialBT_SSP)
  SerialBT.enableSSP(false, false);
  SerialBT.onConfirmRequest(aceptarEmparejamiento);
  SerialBT.onAuthComplete(avisarEmparejamiento);
  SerialBT.begin("Robot-Mecanum");
  delay(300);

  for (int i = 0; i < 2; i++) analogSetPinAttenuation(PIN_SHARP[i], ADC_11db);   // hasta ~3.1 V
  for (int i = 0; i < 3; i++) ledcAttach(PIN_SERVO[i], 50, RESOLUCION);
  moverServos(s);

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  iniciarToF();

  limpiarPasada();
  for (int k = 0; k < N_ANGULOS; k++) matriz[k] = LIBRE_CM;
  enviar("INFO,PERCEPCION_LISTA,#matriz_PARA_VER_LA_MATRIZ");
  tAnterior = millis();
}

void loop() {
  leerEntrada(Serial, lineaUSB, false);
  leerEntrada(SerialBT, lineaBT, false);
  leerEntrada(Serial2, lineaTeensy, true);
  revisarBluetooth();
  revisarToF();

  // ---- bucle temporizado de 40 ms ----
  unsigned long ahora = millis();
  if (ahora - tAnterior < T_MS) return;
  tAnterior += T_MS;

  ciclo++;
  if (ciclo % CICLOS_LECTURA == 0) tomarLecturas(ahora);
  if (modoCentro) return;              // servos quietos: se lee, pero no se barre ni se renueva la matriz

  bool extremo = (sentido > 0 && s >= BARRIDO) || (sentido < 0 && s <= -BARRIDO);
  if (extremo) {
    cerrarPasada(ahora);               // termino la pasada: queda lista la matriz nueva
    if (verMatriz) enviarMatriz();
    actualizarComportamiento();        // 9 nov: Tarea 8, decide y manda vx,0,w a la Teensy (si #auto esta prendido)
    sentido = -sentido;
  }
  s += sentido * PASO;
  moverServos(s);
}

// ================= SERVOS =================
// los 3 servos reciben el mismo comando: 90 + s
void moverServos(float offset) {
  float comando = 90 + offset;
  float pulso = PULSO_MIN + (PULSO_MAX - PULSO_MIN) * comando / 180.0;
  uint32_t cuentas = pulso * (1 << RESOLUCION) / 20000.0;    // 20000 us = periodo de 50 Hz
  for (int i = 0; i < 3; i++) ledcWrite(PIN_SERVO[i], cuentas);
}

// angulo del sensor i en el sistema del robot (grados), con los servos en la posicion pos
float anguloSensor(int i, float pos) {
  return PHI_CENTRO[i] + SIGNO[i] * pos;
}

// ================= LECTURAS =================
void tomarLecturas(unsigned long t) {
  // 8 nov: la medicion llega con retraso, asi que se guarda con el angulo donde se midio de verdad
  // (sin esto la matriz alternaba ~8 cm entre pasadas, segun el sentido del barrido)
  float sLectura = modoCentro ? s : s - sentido * RETRASO_GRADOS;

  int mv[2];
  for (int k = 0; k < 2; k++) {
    mv[k] = leerSharp(PIN_SHARP[k]);
    // 8 nov: los picos del Sharp suben el voltaje y duran una sola lectura (13-15 % de las lecturas):
    // se usa la menor de dos lecturas seguidas
    int mvFiltrado = min(mv[k], mvAnterior[k]);
    mvAnterior[k] = mv[k];
    float v = mvFiltrado / 1000.0;
    if (v > SHARP_B[k]) {
      float cm = SHARP_A[k] / (v - SHARP_B[k]) - SHARP_K[k];
      if (cm >= SHARP_MIN_CM && cm <= SHARP_MAX_CM[k]) agregarPunto(k + 1, anguloSensor(k + 1, sLectura), cm * 10);
    }
  }

  // el ToF mide solo; se usa el dato si llego uno nuevo desde la lectura anterior
  int mm = -1, est = -1;
  if (tofNuevo) {
    mm = tofMm;
    est = tofEstado;
    tofNuevo = false;
    if (est == 0 && mm >= TOF_MIN_MM && mm <= TOF_MAX_MM) agregarPunto(0, anguloSensor(0, sLectura), mm);
  }

  if (modoCrudo) {
    // L,t_ms,s,sharp1_mV,sharp2_mV,tof_mm,estado_tof   (s = posicion con la que se guardo la lectura)
    char buf[80];
    snprintf(buf, sizeof(buf), "L,%lu,%.1f,%d,%d,%d,%d", t, sLectura, mv[0], mv[1], mm, est);
    enviar(buf);
  }
}

// promedio de 4 lecturas seguidas del ADC (ruido del ESP32, no del Sharp)
int leerSharp(int pin) {
  int suma = 0;
  for (int i = 0; i < 4; i++) suma += analogReadMilliVolts(pin);
  return suma / 4;
}

// ================= MATRIZ =================
// lectura d (mm) del sensor i con angulo phi -> punto en el centro del robot -> angulo de la matriz
void agregarPunto(int i, float phi, float d) {
  float r = R_SENSOR[i] + d;                    // del eje del servo al obstaculo
  float x = EJE_X[i] + r * cos(radians(phi));
  float y = EJE_Y[i] + r * sin(radians(phi));
  float rho = sqrt(x * x + y * y) / 10;         // distancia desde el centro del robot, en cm
  float theta = degrees(atan2(y, x)) + 90;      // 7 nov: angulo de 0 a 180 (90 = frente)
  if (i > 0 && theta > ANG_SOLO_TOF_MIN && theta < ANG_SOLO_TOF_MAX) return;   // 10 nov: Sharp al frente no cuenta
  int k = lround(theta / PASO_MATRIZ);
  if (k < 0 || k >= N_ANGULOS) return;
  unificar(k, rho, 1 / (SIGMA_CM[i] * SIGMA_CM[i]));
}

// 7 nov: promedio con pesos (mas caso al sensor que varia menos).
// Si la lectura nueva no se parece a lo que ya hay en ese angulo, gana la mas cercana (para no chocar).
void unificar(int k, float d, float w) {
  if (sumaW[k] > 0) {
    float actual = sumaWD[k] / sumaW[k];
    if (d > actual + DIFERENCIA_MAX_CM) return;   // mucho mas lejos: no cuenta
    if (d < actual - DIFERENCIA_MAX_CM) {         // mucho mas cerca: se empieza con la nueva
      sumaWD[k] = 0;
      sumaW[k] = 0;
    }
  }
  sumaWD[k] += w * d;
  sumaW[k] += w;
}

// al final de cada pasada: el promedio de cada angulo pasa a la matriz y se limpia para la pasada siguiente
void cerrarPasada(unsigned long t) {
  for (int k = 0; k < N_ANGULOS; k++) {
    if (sumaW[k] > 0) matriz[k] = lround(sumaWD[k] / sumaW[k]);
    else matriz[k] = LIBRE_CM;
  }
  tMatriz = t;
  limpiarPasada();
}

void limpiarPasada() {
  for (int k = 0; k < N_ANGULOS; k++) {
    sumaWD[k] = 0;
    sumaW[k] = 0;
  }
}

// MATRIZ,t_ms,0:dist,5:dist,...,180:dist
void enviarMatriz() {
  char buf[400];
  int n = snprintf(buf, sizeof(buf), "MATRIZ,%lu", tMatriz);
  for (int k = 0; k < N_ANGULOS && n < (int)sizeof(buf) - 10; k++)
    n += snprintf(buf + n, sizeof(buf) - n, ",%d:%d", k * (int)PASO_MATRIZ, matriz[k]);
  enviar(buf);
}

// #tabla: la ultima matriz una sola vez, en dos columnas (como la tabla de la Tarea 3)
void enviarTabla() {
  char buf[40];
  snprintf(buf, sizeof(buf), "TABLA,%lu", tMatriz);
  enviar(buf);
  enviar("angulo_grados,distancia_cm");
  for (int k = 0; k < N_ANGULOS; k++) {
    snprintf(buf, sizeof(buf), "%d,%d", k * (int)PASO_MATRIZ, matriz[k]);
    enviar(buf);
  }
  enviar("FIN_TABLA");
}

// ================= ToF =================
void iniciarToF() {
  tof.setTimeout(100);
  tofOk = tof.init();
  if (tofOk) {
    tof.setDistanceMode(VL53L1X::Long);
    tof.setMeasurementTimingBudget(TOF_BUDGET_US);
    tof.startContinuous(TOF_PERIODO_MS);
    tofUltimoMs = millis();
    tofAvisado = false;
    enviar("INFO,TOF_LISTO");
  } else if (!tofAvisado) {
    tofAvisado = true;
    enviar("AVISO,TOF_NO_RESPONDE,SIGO_CON_LOS_SHARP");
  }
  tofReintentoMs = millis();
}

// revisa si hay un dato nuevo, sin esperar; si se cae, lo vuelve a iniciar cada 3 s
void revisarToF() {
  unsigned long ahora = millis();
  if (tofOk) {
    bool listo = tof.dataReady();
    if (tof.last_status != 0) {
      // error de I2C: el ToF no contesta (cable suelto); sin esto se leerian ceros
      tofOk = false;
      tofAvisado = true;
      tofReintentoMs = ahora;
      enviar("AVISO,TOF_I2C");
      return;
    }
    if (listo) {
      tofMm = tof.read(false);
      tofEstado = tof.ranging_data.range_status;
      tofNuevo = (tof.last_status == 0);
      tofUltimoMs = ahora;
    } else if (ahora - tofUltimoMs > TOF_SIN_DATOS_MS) {
      tofOk = false;
      tofAvisado = true;
      tofReintentoMs = ahora;
      enviar("AVISO,TOF_SIN_DATOS");
    }
  } else if (ahora - tofReintentoMs > TOF_REINTENTO_MS) {
    iniciarToF();
  }
}

// ================= COMUNICACION =================
// envia una linea por USB y, si hay alguien conectado, por Bluetooth
void enviar(const char* txt) {
  Serial.println(txt);
  if (SerialBT.hasClient()) SerialBT.println(txt);
}

// junta los caracteres de una entrada hasta el fin de linea
void leerEntrada(Stream& entrada, Linea& l, bool esTeensy) {
  while (entrada.available() > 0) {
    char c = entrada.read();
    if (c == '\r') continue;
    if (c == '\n') {
      if (l.largo > 0) {
        l.txt[l.largo] = '\0';
        if (esTeensy) enviar(l.txt);     // respuesta de la Teensy (ACK, ESTADO, FALLA...) a la PC
        else procesarLinea(l.txt);
        l.largo = 0;
      }
    } else if (l.largo < (int)sizeof(l.txt) - 1) {
      l.txt[l.largo] = c;
      l.largo++;
    }
  }
}

void procesarLinea(const char* txt) {
  if (txt[0] == '#') {
    if (strcasecmp(txt, "#matriz") == 0) {
      verMatriz = !verMatriz;
      enviar(verMatriz ? "INFO,MATRIZ,SI" : "INFO,MATRIZ,NO");
    } else if (strcasecmp(txt, "#tabla") == 0) {
      enviarTabla();
    } else if (strcasecmp(txt, "#crudo") == 0) {
      modoCrudo = !modoCrudo;
      enviar(modoCrudo ? "INFO,CRUDO,SI" : "INFO,CRUDO,NO");
    } else if (strcasecmp(txt, "#centro") == 0) {
      modoCentro = !modoCentro;
      if (modoCentro) {
        s = 0;                         // comando 90 en los 3 servos
        moverServos(s);
      }
      limpiarPasada();                 // al seguir, la primera matriz sale a medias (arranca en el centro)
      enviar(modoCentro ? "INFO,CENTRO,SI" : "INFO,CENTRO,NO");
    } else if (strcasecmp(txt, "#auto") == 0) {     // 9 nov: Tarea 8
      if (autonomiaActiva()) apagarAutonomia();
      else prenderAutonomia();
    } else enviar("ERR,COMANDO (#matriz, #tabla, #crudo, #centro o #auto)");
    return;
  }
  // todo lo demas es para la Teensy (vx,vy,w  t  ESTADO?  IR?)
  // 9 nov: un comando de velocidad manual le quita el control a la autonomia
  if (autonomiaActiva() && strchr(txt, ',') != NULL) apagarAutonomia();
  Serial2.print(txt);
  Serial2.print('\n');
}

// emparejamiento: se acepta siempre y el resultado se avisa desde el loop
void aceptarEmparejamiento(uint32_t numero) {
  SerialBT.confirmReply(true);
}

void avisarEmparejamiento(boolean ok) {
  emparejamiento = ok ? 1 : -1;
}

// seguridad: si se corta el Bluetooth, el robot se detiene
void revisarBluetooth() {
  if (emparejamiento != 0) {
    enviar(emparejamiento > 0 ? "INFO,BT_EMPAREJADO" : "AVISO,BT_EMPAREJAMIENTO_FALLO");
    emparejamiento = 0;
  }
  bool ahora = SerialBT.hasClient();
  if (btConectado && !ahora) {
    Serial2.print("0,0,0\n");
    enviar("AVISO,BT_DESCONECTADO,0,0,0");
  }
  if (!btConectado && ahora) enviar("INFO,BT_CONECTADO");
  btConectado = ahora;
}
