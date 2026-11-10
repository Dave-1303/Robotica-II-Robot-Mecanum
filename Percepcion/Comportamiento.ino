// Comportamiento (Tarea 8): maquina de estados con comportamientos de Braitenberg
// 9 nov: pestana nueva del sketch Percepcion (IdeaBoard). Arduino la junta con Percepcion.ino al compilar.
// Usa la matriz de Percepcion: 37 angulos cada 5 grados (0 = derecha, 90 = frente, 180 = izquierda),
// distancia en cm desde el centro del robot, 999 = libre.
// Manda a la Teensy "vx,0,w" (mm/s, mm/s, grados/s) por Serial2, igual que un comando manual.
//
// Estados:  APAGADO -> DEAMBULAR <-> MIEDO
//   APAGADO   = control manual (lo de siempre). #auto lo prende y lo apaga.
//   DEAMBULAR = Braitenberg 3b: cruzado e inhibitorio. Mas estimulo, mas lento; se aleja suave.
//   MIEDO     = Braitenberg 2a: PENDIENTE. Por ahora se detiene (0,0,0).
//
// Nota: la Teensy tiene que estar HABILITADA (boton) para que los comandos muevan el robot.
// Nota: no usar structs ni enums propios en las firmas de funciones de esta pestana:
//       Arduino genera los prototipos arriba de Percepcion.ino, antes de que esos tipos existan.

// ================= PARAMETROS (ajustar en pruebas) =================
// Estimulo: 0 a D_LEJOS_CM o mas lejos, 1 a D_CERCA_CM o mas cerca
const float D_LEJOS_CM = 150;          // desde aqui el obstaculo empieza a frenar
const float D_CERCA_CM = 50;           // aqui el estimulo ya es maximo (frontera con MIEDO)

// Velocidades de cada lado (mm/s), como en la lamina: v = V_MAX - K * s del otro lado
const float V_MAX_MM_S = 150;          // crucero sin obstaculos (linea recta)
const float K_MM_S = 120;              // cuanto frena un lado con estimulo 1 (dejar < V_MAX para no ir hacia atras)
const float ANCHO_MM = 200;            // MEDIR: distancia entre ruedas izquierdas y derechas
const int SIGNO_W = 1;                 // CONFIRMAR: +1 si en la Teensy w positivo gira a la izquierda (antihorario)

// Transiciones DEAMBULAR <-> MIEDO, con histeresis (cm)
const float D_MIEDO_ENTRA_CM = 45;
const float D_MIEDO_SALE_CM = 60;
const float ANG_FRENTE_MIN = 20;       // la distancia de transicion se mira solo entre 20 y 160 grados
const float ANG_FRENTE_MAX = 160;      // (una pared justo al costado no debe disparar MIEDO)
const unsigned long T_MIN_ESTADO_MS = 700;   // ~una pasada minimo en cada estado (evita rebotes)

// ================= VARIABLES =================
const int AUTO_APAGADO = 0;
const int AUTO_DEAMBULAR = 1;
const int AUTO_MIEDO = 2;
int estadoAuto = AUTO_APAGADO;
unsigned long tEntradaEstado = 0;

float estimuloIzq = 0;                 // estimulo del lado izquierdo (angulos > 90)
float estimuloDer = 0;                 // estimulo del lado derecho (angulos < 90)
float distFrente = LIBRE_CM;           // menor distancia entre ANG_FRENTE_MIN y ANG_FRENTE_MAX
int vxComando = 0;
int wComando = 0;

// ================= API PARA Percepcion.ino =================
bool autonomiaActiva() {
  return estadoAuto != AUTO_APAGADO;
}

void prenderAutonomia() {
  cambiarEstadoAuto(AUTO_DEAMBULAR);
  enviar("INFO,AUTO,SI");
}

void apagarAutonomia() {
  if (estadoAuto == AUTO_APAGADO) return;
  estadoAuto = AUTO_APAGADO;
  mandarTeensy(0, 0);
  enviar("INFO,AUTO,NO");
}

// se llama justo despues de cerrarPasada(): hay matriz nueva cada 0.72 s
void actualizarComportamiento() {
  if (estadoAuto == AUTO_APAGADO) return;
  if (modoCentro) {                    // con los servos quietos la matriz no se renueva: no es seguro moverse
    apagarAutonomia();
    return;
  }

  calcularEstimulos();
  actualizarEstadoAuto();

  if (estadoAuto == AUTO_DEAMBULAR) deambular();
  else if (estadoAuto == AUTO_MIEDO) miedo();

  mandarTeensy(vxComando, wComando);
  enviarRegistroAuto();
}

// ================= PERCEPCION -> ESTIMULOS =================
// Cada angulo da un estimulo s = (D_LEJOS - d) / (D_LEJOS - D_CERCA), entre 0 y 1,
// pesado por sin(angulo): 1 al frente, 0 justo al costado (lo que esta al lado no estorba al avanzar).
// Cada lado se queda con su estimulo mas fuerte (el obstaculo que mas importa de ese lado).
void calcularEstimulos() {
  estimuloIzq = 0;
  estimuloDer = 0;
  distFrente = LIBRE_CM;

  for (int k = 0; k < N_ANGULOS; k++) {
    float ang = k * PASO_MATRIZ;
    float d = matriz[k];
    if (d >= LIBRE_CM) continue;

    if (ang >= ANG_FRENTE_MIN && ang <= ANG_FRENTE_MAX && d < distFrente) distFrente = d;

    float s = constrain((D_LEJOS_CM - d) / (D_LEJOS_CM - D_CERCA_CM), 0.0f, 1.0f);
    s *= sin(radians(ang));

    if (ang > 90) estimuloIzq = max(estimuloIzq, s);
    else if (ang < 90) estimuloDer = max(estimuloDer, s);
    else {                             // 90 exacto: cuenta para los dos lados
      estimuloIzq = max(estimuloIzq, s);
      estimuloDer = max(estimuloDer, s);
    }
  }
}

// ================= TRANSICIONES =================
void cambiarEstadoAuto(int nuevo) {
  if (nuevo == estadoAuto) return;
  estadoAuto = nuevo;
  tEntradaEstado = millis();
}

void actualizarEstadoAuto() {
  unsigned long t = millis() - tEntradaEstado;
  if (estadoAuto == AUTO_DEAMBULAR) {
    if (distFrente < D_MIEDO_ENTRA_CM && t >= T_MIN_ESTADO_MS) cambiarEstadoAuto(AUTO_MIEDO);
  } else if (estadoAuto == AUTO_MIEDO) {
    if (distFrente > D_MIEDO_SALE_CM && t >= T_MIN_ESTADO_MS) cambiarEstadoAuto(AUTO_DEAMBULAR);
  }
}

// ================= COMPORTAMIENTOS =================
// DEAMBULAR (Braitenberg 3b): cada lado frena el motor del OTRO lado (cruzado, signo -).
//   obstaculo a la izquierda -> estimuloIzq sube -> frena la derecha -> gira a la derecha, se aleja
//   obstaculo al frente      -> frenan los dos   -> baja la velocidad
//   sin obstaculos           -> V_MAX recto
// Luego se pasa de dos ruedas (vIzq, vDer) a lo que entiende la Teensy (vx, w).
void deambular() {
  float vIzq = V_MAX_MM_S - K_MM_S * estimuloDer;
  float vDer = V_MAX_MM_S - K_MM_S * estimuloIzq;
  float vx = (vIzq + vDer) / 2;                          // mm/s
  float w = degrees((vDer - vIzq) / ANCHO_MM) * SIGNO_W;  // grados/s
  vxComando = lround(vx);
  wComando = lround(w);
}

// MIEDO (Braitenberg 2a): PENDIENTE. Por ahora se queda quieto para que la demo de DEAMBULAR sea segura.
void miedo() {
  vxComando = 0;
  wComando = 0;
}

// ================= SALIDAS =================
// vy = 0: el mecanum se usa como robot diferencial, como en el modelo de Braitenberg
void mandarTeensy(int vx, int w) {
  char buf[32];
  snprintf(buf, sizeof(buf), "%d,0,%d\n", vx, w);
  Serial2.print(buf);
}

// AUTO,t_ms,estado,dFrente_cm,sIzq,sDer,vx,w  (una linea por pasada, sirve para el video)
void enviarRegistroAuto() {
  const char* nombre = estadoAuto == AUTO_DEAMBULAR ? "DEAMBULAR" : "MIEDO";
  char buf[96];
  snprintf(buf, sizeof(buf), "AUTO,%lu,%s,%d,%.2f,%.2f,%d,%d",
           tMatriz, nombre, (int)distFrente, estimuloIzq, estimuloDer, vxComando, wComando);
  enviar(buf);
}
