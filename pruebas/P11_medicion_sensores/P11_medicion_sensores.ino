// P11: medicion de los 2 Sharp GP2Y0A21YK0F y del laser ToF VL53L1X (Tarea 6 y Avance 2)
// IdeaBoard (ESP32). Sharp 1: salida a IO34; Sharp 2: salida a IO35 (Vcc de los dos a V+ = 5 V).
// ToF: I2C (SDA IO21, SCL IO22) a 3.3 V.
// Serial Monitor a 115200 con "Nueva linea":
//   escribir la distancia real en cm (ej. 30) -> 50 muestras, promedio y desviacion
//   v -> ver las lecturas en vivo (para acomodar los sensores); v otra vez -> parar
// Libreria: "VL53L1X" de Pololu (gestor de librerias)

#include <Wire.h>
#include <VL53L1X.h>

// ---- Pines ----
const int PIN_SHARP1 = 34;   // ADC1: sigue funcionando con el WiFi encendido
const int PIN_SHARP2 = 35;
const int PIN_SDA = 21;
const int PIN_SCL = 22;

// ---- Medicion ----
const int N_MUESTRAS = 50;
const int PERIODO_MS = 100;  // una muestra cada 100 ms (timing budget del ToF, como en la hoja de datos, sec. 3.1)

VL53L1X tof;
bool tofOk = false;

// estado de la medicion
int distReal = 0;            // cm; 0 = no se esta midiendo
int n = 0;
int nTof = 0;                // muestras validas del ToF
float suma1 = 0, suma1_2 = 0; // Sharp 1 (mV)
float suma2 = 0, suma2_2 = 0; // Sharp 2 (mV)
float sumaT = 0, sumaT_2 = 0; // ToF (mm)
bool enVivo = false;

// serial
char linea[16];
int largo = 0;

void setup() {
  Serial.begin(115200);
  delay(500);
  analogSetPinAttenuation(PIN_SHARP1, ADC_11db);   // rango del ADC hasta ~3.1 V
  analogSetPinAttenuation(PIN_SHARP2, ADC_11db);

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);                           // I2C rapido (hoja de datos del ToF, tabla 1)
  tof.setTimeout(500);
  tofOk = tof.init();
  if (tofOk) {
    tof.setDistanceMode(VL53L1X::Long);
    tof.setMeasurementTimingBudget(PERIODO_MS * 1000UL);   // en us
    tof.startContinuous(PERIODO_MS);
    Serial.println("ToF listo (modo largo, 100 ms)");
  } else {
    Serial.println("No encuentro el ToF: revisar SDA, SCL, 3.3 V y GND");
  }
  Serial.println("Escribir la distancia real en cm (ej. 30), o v para ver en vivo");
}

void loop() {
  leerSerial();

  // ---- una muestra de cada sensor ----
  int mm = -1;
  int estado = -1;
  if (tofOk) {
    mm = tof.read();                         // espera el dato nuevo (~100 ms)
    estado = tof.ranging_data.range_status;  // 0 = medida valida
  } else {
    delay(PERIODO_MS);
  }
  int s1 = leerSharp(PIN_SHARP1);
  int s2 = leerSharp(PIN_SHARP2);

  if (enVivo) {
    // V,sharp1_mV,sharp2_mV,tof_mm,estado_tof
    Serial.print("V,");
    Serial.print(s1);
    Serial.print(",");
    Serial.print(s2);
    Serial.print(",");
    Serial.print(mm);
    Serial.print(",");
    Serial.println(estado);
  }

  if (distReal > 0) guardarMuestra(s1, s2, mm, estado);
}

// el Sharp cambia su salida cada ~38 ms (hoja, fig. 1); 4 lecturas seguidas
// solo promedian el ruido del ADC del ESP32, no el del sensor
int leerSharp(int pin) {
  int suma = 0;
  for (int i = 0; i < 4; i++) suma += analogReadMilliVolts(pin);
  return suma / 4;
}

void guardarMuestra(int s1, int s2, int mm, int estado) {
  n++;
  suma1 += s1;
  suma1_2 += (float)s1 * s1;
  suma2 += s2;
  suma2_2 += (float)s2 * s2;
  if (estado == 0) {
    nTof++;
    sumaT += mm;
    sumaT_2 += (float)mm * mm;
  }

  // M,distancia_cm,muestra,sharp1_mV,sharp2_mV,tof_mm,estado_tof
  Serial.print("M,");
  Serial.print(distReal);
  Serial.print(",");
  Serial.print(n);
  Serial.print(",");
  Serial.print(s1);
  Serial.print(",");
  Serial.print(s2);
  Serial.print(",");
  Serial.print(mm);
  Serial.print(",");
  Serial.println(estado);

  if (n >= N_MUESTRAS) {
    imprimirResumen();
    distReal = 0;
  }
}

// desviacion estandar de muestra (n - 1)
float desviacion(float suma, float suma2, int cant) {
  if (cant < 2) return 0;
  float prom = suma / cant;
  float var = (suma2 - cant * prom * prom) / (cant - 1);
  if (var < 0) var = 0;
  return sqrt(var);
}

void imprimirResumen() {
  // R,distancia_cm,s1_prom,s1_desv,s2_prom,s2_desv,tof_prom,tof_desv,tof_validas
  Serial.print("R,");
  Serial.print(distReal);
  Serial.print(",");
  Serial.print(suma1 / n, 1);
  Serial.print(",");
  Serial.print(desviacion(suma1, suma1_2, n), 1);
  Serial.print(",");
  Serial.print(suma2 / n, 1);
  Serial.print(",");
  Serial.print(desviacion(suma2, suma2_2, n), 1);
  Serial.print(",");
  if (nTof > 0) Serial.print(sumaT / nTof, 1);
  else Serial.print("-");
  Serial.print(",");
  Serial.print(desviacion(sumaT, sumaT_2, nTof), 1);
  Serial.print(",");
  Serial.println(nTof);
  Serial.println("Listo. Mover los sensores y escribir la nueva distancia.");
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
  if (linea[0] == 'v') {
    enVivo = !enVivo;
    return;
  }
  int d = atoi(linea);
  if (d <= 0) {
    Serial.println("Error: escribir la distancia en cm (ej. 30) o v");
    return;
  }
  // empezar una medicion nueva
  distReal = d;
  n = 0;
  nTof = 0;
  suma1 = 0;
  suma1_2 = 0;
  suma2 = 0;
  suma2_2 = 0;
  sumaT = 0;
  sumaT_2 = 0;
  enVivo = false;
  Serial.print("Midiendo a ");
  Serial.print(d);
  Serial.println(" cm...");
}
