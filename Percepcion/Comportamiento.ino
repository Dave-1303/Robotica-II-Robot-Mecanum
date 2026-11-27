// Comportamiento (Tarea 8): maquina de estados con comportamientos de Braitenberg
// 9 nov: pestana nueva del sketch Percepcion (IdeaBoard). Arduino la junta con Percepcion.ino al compilar.
// Usa la matriz de Percepcion: 37 angulos cada 5 grados (0 = derecha, 90 = frente, 180 = izquierda),
// distancia en cm desde el centro del robot, 999 = libre.
// Manda a la Teensy "vx,0,w" (mm/s, mm/s, grados/s) por Serial2, igual que un comando manual.
//
// Estados:  APAGADO -> DEAMBULAR <-> MIEDO
//   APAGADO   = control manual (lo de siempre). #auto lo prende y lo apaga.
//   DEAMBULAR = Braitenberg 3b: cruzado e inhibitorio. Mas estimulo, mas lento; se aleja suave.
//   MIEDO     = Braitenberg 2a: directo y positivo. Gira en su sitio alejandose del obstaculo; el sentido
//               se decide al entrar y se mantiene hasta salir (9 y 10 nov).
//
// Nota: la Teensy tiene que estar HABILITADA (boton) para que los comandos muevan el robot.
// Nota: no usar structs ni enums propios en las firmas de funciones de esta pestana:
//       Arduino genera los prototipos arriba de Percepcion.ino, antes de que esos tipos existan.

// ================= PARAMETROS (ajustar en pruebas) =================
// Estimulo: 0 a D_LEJOS_CM o mas lejos, 1 a D_CERCA_CM o mas cerca
// 10 nov: era 150; en el cuarto (2 x 1.8 m) casi todo daba estimulo y nunca iba recto
const float D_LEJOS_CM = 100;          // desde aqui el obstaculo empieza a frenar
const float D_CERCA_CM = 50;           // aqui el estimulo ya es maximo (frontera con MIEDO)

// Velocidades de cada lado (mm/s), como en la lamina: v = V_MAX - K * s del otro lado
const float V_MAX_MM_S = 150;          // crucero sin obstaculos (linea recta)
const float K_MM_S = 120;              // cuanto frena un lado con estimulo 1 (dejar < V_MAX para no ir hacia atras)
// 9 nov: era 200. La Teensy usa l + w = 180 mm: cada lado cambia 180*w, la diferencia es 360*w,
// asi las ruedas van justo a vIzq y vDer (con 200 giraba 1.8 veces mas y una rueda pasaba de 180 mm/s)
const float ANCHO_MM = 360;
const int SIGNO_W = 1;                 // +1: en la Teensy w positivo gira a la izquierda (antihorario). Confirmado con 0,0,30 (9 nov)

// 9 nov: MIEDO, v = K_MIEDO * s del mismo lado
const float K_MIEDO_MM_S = 180;        // giro 180/360 rad/s = ~29 grados/s (~21 grados por pasada)
const float DIF_CLARA = 0.3;           // 10 nov: si un lado tiene esto mas de estimulo, el obstaculo esta claro de ese lado

// Transiciones DEAMBULAR <-> MIEDO, con histeresis (cm)
// 10 nov: eran 45 y 60. Mas cerca no: al girar, las esquinas quedarian a menos de 20 cm y frenaria el IR
const float D_MIEDO_ENTRA_CM = 40;
const float D_MIEDO_SALE_CM = 50;
// La distancia de transicion se mira solo en el CAMINO del robot: una franja de su ancho hacia adelante.
// 10 nov: antes era un abanico de angulos (20-160 y luego 45-135). Con una caja y una pared cerca,
//   las dos caian en el abanico aunque el robot cupiera entre ellas, y giraba de mas.
//   Lo que queda fuera de la franja (a los costados) lo esquiva DEAMBULAR.
const float MEDIO_ANCHO_CM = 18;       // mitad del ancho del robot (26.5 cm en los Sharp) + ~5 cm de margen
const unsigned long T_MIN_ESTADO_MS = 700;   // ~una pasada minimo en cada estado (evita rebotes)
// 10 nov: en las esquinas no habia ningun lado libre a 50 cm y MIEDO daba vueltas completas.
//   Despues de girar ~90 grados se conforma con D_MIEDO_ENTRA_CM (40 cm) libres en el camino y avanza.
const unsigned long T_MIEDO_MAX_MS = 3000;   // ~90 grados a ~29 grados/s

// ================= VARIABLES =================
const int AUTO_APAGADO = 0;
const int AUTO_DEAMBULAR = 1;
const int AUTO_MIEDO = 2;
int estadoAuto = AUTO_APAGADO;
unsigned long tEntradaEstado = 0;

float estimuloIzq = 0;                 // estimulo del lado izquierdo (angulos > 90)
float estimuloDer = 0;                 // estimulo del lado derecho (angulos < 90)
float distFrente = LIBRE_CM;           // cm libres hacia adelante dentro de la franja del camino
float libreIzq = 0;                    // 10 nov: suma de distancias libres de la mitad izquierda (hasta D_LEJOS_CM)
float libreDer = 0;                    // 10 nov: lo mismo de la mitad derecha
int vxComando = 0;
int wComando = 0;
int sentidoMiedo = -1;                 // 10 nov: lado al que gira MIEDO (+1 izquierda, -1 derecha); se decide al entrar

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
  libreIzq = 0;
  libreDer = 0;

  for (int k = 0; k < N_ANGULOS; k++) {
    float ang = k * PASO_MATRIZ;
    float d = matriz[k];

    // 10 nov: espacio libre de cada mitad (999 = libre cuenta como D_LEJOS_CM), para desempatar en MIEDO
    float dLim = min(d, D_LEJOS_CM);
    if (ang > 90) libreIzq += dLim;
    else if (ang < 90) libreDer += dLim;

    if (d >= LIBRE_CM) continue;

    // 10 nov: el punto se pasa a cm hacia el costado y hacia adelante; solo cuenta si cae en la franja
    float lateral = d * cos(radians(ang));
    float adelante = d * sin(radians(ang));
    if (fabs(lateral) < MEDIO_ANCHO_CM && adelante < distFrente) distFrente = adelante;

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
    if (distFrente < D_MIEDO_ENTRA_CM && t >= T_MIN_ESTADO_MS) {
      cambiarEstadoAuto(AUTO_MIEDO);
      elegirSentidoMiedo();
    }
  } else if (estadoAuto == AUTO_MIEDO) {
    bool frenteLibre = distFrente > D_MIEDO_SALE_CM;
    bool yaGiroMucho = t >= T_MIEDO_MAX_MS && distFrente >= D_MIEDO_ENTRA_CM;   // 10 nov
    if ((frenteLibre || yaGiroMucho) && t >= T_MIN_ESTADO_MS) cambiarEstadoAuto(AUTO_DEAMBULAR);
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

// MIEDO (Braitenberg 2a): cada lado acelera el motor de SU lado (directo, signo +).
//   obstaculo a la izquierda -> vIzq sube -> gira a la derecha, se aleja rapido
// Se decide al entrar a MIEDO: gira hacia el lado de la rueda lenta (lejos del obstaculo).
// 10 nov: probado de dos formas. Calculado en cada pasada, en las esquinas iba y venia entre las dos
//   paredes sin salir. Decidido al entrar y fijo, girando a un solo lado siempre encuentra salida.
//   Si no esta claro de que lado esta el obstaculo (lados parejos), gira hacia la mitad con mas espacio
//   libre (antes giraba al mismo lado que la vez anterior y entre una pared y una caja no veia la salida).
void elegirSentidoMiedo() {
  float vIzq = K_MIEDO_MM_S * estimuloIzq;
  float vDer = K_MIEDO_MM_S * estimuloDer;
  if (fabs(estimuloIzq - estimuloDer) >= DIF_CLARA) sentidoMiedo = (vDer > vIzq) ? 1 : -1;
  else sentidoMiedo = (libreIzq > libreDer) ? 1 : -1;
}

// 9 nov: el obstaculo ya esta cerca (menos de D_MIEDO_ENTRA_CM), asi que solo se gira en el sitio (vx = 0) para no acercarse.
void miedo() {
  vxComando = 0;
  wComando = lround(degrees(sentidoMiedo * K_MIEDO_MM_S / ANCHO_MM) * SIGNO_W);   // ~29 grados/s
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
