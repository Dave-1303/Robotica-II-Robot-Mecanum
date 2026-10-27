// Percepcion: falda de deteccion del robot mecanum (Avance 2)
// IdeaBoard (ESP32). Placa en el IDE: "ESP32 Dev Module". Serial Monitor a 115200 con "Nueva linea".
// Los 3 servos barren juntos +-45 grados; cada 40 ms se leen los 2 Sharp y el ToF.
// Cada lectura se pasa al sistema del robot (x adelante, y izquierda, angulo positivo a la izquierda)
// y se guarda en su sector de 5 grados: en cada sector gana la distancia mas corta.
// La falda se arma siempre, pero solo se envia si se pide (USB y Bluetooth "Robot-Mecanum"):
//   FALDA,t_ms,n,ang:dist,ang:dist,...   (ang en grados, dist en mm desde el centro del robot, 9999 = libre)
// Lineas que empiezan con # son para esta placa (mayusculas o minusculas); cada una prende o apaga, como la v de P11:
//   #falda -> la falda al final de cada pasada
//   #crudo -> cada lectura: L,t_ms,s,sharp1_mV,sharp2_mV,tof_mm,estado_tof
//   #centro -> los 3 servos quietos en el centro (ToF al frente, Sharp 1 a -45, Sharp 2 a +45); se sigue leyendo
//   #zonas -> resumen de cada pasada en 5 zonas, en cm (lo mas cercano de cada zona):
//             ZONAS_CM,t_ms,DER:..,DIAG_DER:..,FRENTE:..,DIAG_IZQ:..,IZQ:..,MAS_CERCA:angulo:cm
// Las demas lineas (vx,vy,w  t  ESTADO?  IR?) se pasan a la Teensy por el UART (IO32 TX, IO33 RX).
// Si se corta el Bluetooth, se manda 0,0,0 a la Teensy.
// Librerias: VL53L1X de Pololu; BluetoothSerial viene con el nucleo esp32.

#include <Wire.h>
#include <VL53L1X.h>
#include "BluetoothSerial.h"

// ================= PINES =================
// servo 0 = ToF (SG92R), servo 1 = Sharp 1 (esquina derecha), servo 2 = Sharp 2 (esquina izquierda)
const int PIN_SERVO[3] = {25, 26, 23};
const int PIN_SHARP[2] = {34, 35};     // Sharp 1 y Sharp 2 (ADC1)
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

// ================= SENSORES =================
// Sharp: L[cm] = A / (V[V] - B), valida de 10 a 80 cm (Tarea 6)
const float SHARP_A[2] = {23.99, 23.99};   // Sharp 2: falta su curva (A2-05), por ahora la del Sharp 1
const float SHARP_B[2] = {0.116, 0.116};
const float SHARP_MIN_CM = 10;
const float SHARP_MAX_CM = 80;
const int TOF_MIN_MM = 40;             // 4 cm minimo (hoja, 3.3)
const int TOF_MAX_MM = 3000;           // tope de la falda
const unsigned long TOF_BUDGET_US = 33000;   // minimo en modo largo (hoja, 2.5.2)
const unsigned long TOF_PERIODO_MS = 40;     // una medicion cada 40 ms, igual que los Sharp
const unsigned long TOF_SIN_DATOS_MS = 1000; // sin datos por 1 s -> se da por caido
const unsigned long TOF_REINTENTO_MS = 3000; // intentar iniciarlo otra vez cada 3 s

// ================= FALDA =================
const int N_SECTORES = 37;             // de -90 a +90 grados, cada 5
const float ANCHO_SECTOR = 5;
const int LIBRE = 9999;
// 27 oct: zonas de #zonas (sectores: der -90..-55, diag der -50..-20, frente -15..+15, diag izq +20..+50, izq +55..+90)
const int N_ZONAS = 5;
const char* NOMBRE_ZONA[N_ZONAS] = {"DER", "DIAG_DER", "FRENTE", "DIAG_IZQ", "IZQ"};
const int PRIMER_SECTOR[N_ZONAS + 1] = {0, 8, 15, 22, 29, N_SECTORES};

// ================= VARIABLES =================
BluetoothSerial SerialBT;
VL53L1X tof;

int falda[N_SECTORES];
float s = -BARRIDO;                    // posicion de los servos respecto al centro (grados)
float sentido = 1;
unsigned long tAnterior = 0;
int ciclo = 0;
bool verFalda = false;                 // al encender no se imprime nada (#falda la prende)
bool verZonas = false;                 // 27 oct: resumen corto de cada pasada (#zonas)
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

  limpiarFalda();
  enviar("INFO,PERCEPCION_LISTA,#falda_PARA_VER_LA_FALDA");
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
  if (modoCentro) return;              // servos quietos: se lee, pero no se barre ni se envia la falda

  bool extremo = (sentido > 0 && s >= BARRIDO) || (sentido < 0 && s <= -BARRIDO);
  if (extremo) {
    if (verFalda) enviarFalda(ahora);
    if (verZonas) enviarZonas(ahora);
    limpiarFalda();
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

// angulo del sensor i en el sistema del robot (grados)
float anguloSensor(int i) {
  return PHI_CENTRO[i] + SIGNO[i] * s;
}

// ================= LECTURAS =================
void tomarLecturas(unsigned long t) {
  int mv[2];
  for (int k = 0; k < 2; k++) {
    mv[k] = leerSharp(PIN_SHARP[k]);
    float v = mv[k] / 1000.0;
    if (v > SHARP_B[k]) {
      float cm = SHARP_A[k] / (v - SHARP_B[k]);
      if (cm >= SHARP_MIN_CM && cm <= SHARP_MAX_CM) agregarPunto(k + 1, anguloSensor(k + 1), cm * 10);
    }
  }

  // el ToF mide solo; se usa el dato si llego uno nuevo desde la lectura anterior
  int mm = -1, est = -1;
  if (tofNuevo) {
    mm = tofMm;
    est = tofEstado;
    tofNuevo = false;
    if (est == 0 && mm >= TOF_MIN_MM && mm <= TOF_MAX_MM) agregarPunto(0, anguloSensor(0), mm);
  }

  if (modoCrudo) {
    // L,t_ms,s,sharp1_mV,sharp2_mV,tof_mm,estado_tof
    char buf[80];
    snprintf(buf, sizeof(buf), "L,%lu,%.1f,%d,%d,%d,%d", t, s, mv[0], mv[1], mm, est);
    enviar(buf);
  }
}

// promedio de 4 lecturas seguidas del ADC (ruido del ESP32, no del Sharp)
int leerSharp(int pin) {
  int suma = 0;
  for (int i = 0; i < 4; i++) suma += analogReadMilliVolts(pin);
  return suma / 4;
}

// ================= FALDA =================
// lectura d (mm) del sensor i con angulo phi -> punto en el sistema del robot -> sector
void agregarPunto(int i, float phi, float d) {
  float r = R_SENSOR[i] + d;                    // del eje del servo al obstaculo
  float x = EJE_X[i] + r * cos(radians(phi));
  float y = EJE_Y[i] + r * sin(radians(phi));
  float rho = sqrt(x * x + y * y);              // distancia desde el centro del robot
  float alfa = degrees(atan2(y, x));            // angulo en el robot
  int k = lround((alfa + 90) / ANCHO_SECTOR);
  if (k < 0 || k >= N_SECTORES) return;
  if (rho < falda[k]) falda[k] = rho;           // gana el obstaculo mas cercano
}

void limpiarFalda() {
  for (int k = 0; k < N_SECTORES; k++) falda[k] = LIBRE;
}

void enviarFalda(unsigned long t) {
  char buf[500];
  int n = snprintf(buf, sizeof(buf), "FALDA,%lu,%d", t, N_SECTORES);
  for (int k = 0; k < N_SECTORES && n < (int)sizeof(buf) - 12; k++) {
    int ang = -90 + k * (int)ANCHO_SECTOR;
    n += snprintf(buf + n, sizeof(buf) - n, ",%d:%d", ang, falda[k]);
  }
  enviar(buf);
}

// 27 oct: lo mas cercano de cada zona en cm, y el sector mas cercano de toda la falda
void enviarZonas(unsigned long t) {
  char buf[160];
  int n = snprintf(buf, sizeof(buf), "ZONAS_CM,%lu", t);
  int kCerca = -1;
  for (int z = 0; z < N_ZONAS; z++) {
    int minimo = LIBRE;
    for (int k = PRIMER_SECTOR[z]; k < PRIMER_SECTOR[z + 1]; k++) {
      if (falda[k] < minimo) minimo = falda[k];
      if (falda[k] < LIBRE && (kCerca < 0 || falda[k] < falda[kCerca])) kCerca = k;
    }
    if (minimo < LIBRE) n += snprintf(buf + n, sizeof(buf) - n, ",%s:%d", NOMBRE_ZONA[z], (minimo + 5) / 10);
    else n += snprintf(buf + n, sizeof(buf) - n, ",%s:libre", NOMBRE_ZONA[z]);
  }
  if (kCerca >= 0) snprintf(buf + n, sizeof(buf) - n, ",MAS_CERCA:%d:%d", -90 + kCerca * (int)ANCHO_SECTOR, (falda[kCerca] + 5) / 10);
  else snprintf(buf + n, sizeof(buf) - n, ",MAS_CERCA:libre");
  enviar(buf);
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
    if (strcasecmp(txt, "#falda") == 0) {
      verFalda = !verFalda;
      enviar(verFalda ? "INFO,FALDA,SI" : "INFO,FALDA,NO");
    } else if (strcasecmp(txt, "#crudo") == 0) {
      modoCrudo = !modoCrudo;
      enviar(modoCrudo ? "INFO,CRUDO,SI" : "INFO,CRUDO,NO");
    } else if (strcasecmp(txt, "#centro") == 0) {
      modoCentro = !modoCentro;
      if (modoCentro) {
        s = 0;                         // comando 90 en los 3 servos
        moverServos(s);
      }
      limpiarFalda();                  // al seguir, la primera falda sale a medias (arranca en el centro)
      enviar(modoCentro ? "INFO,CENTRO,SI" : "INFO,CENTRO,NO");
    } else if (strcasecmp(txt, "#zonas") == 0) {
      verZonas = !verZonas;
      enviar(verZonas ? "INFO,ZONAS,SI" : "INFO,ZONAS,NO");
    } else enviar("ERR,COMANDO (#falda, #crudo, #centro o #zonas)");
    return;
  }
  // todo lo demas es para la Teensy (vx,vy,w  t  ESTADO?  IR?)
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
