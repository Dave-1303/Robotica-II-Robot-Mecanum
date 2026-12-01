#pragma once

/*
 * MT9005 - Primeros tres puntos del modulo de locomocion.
 * Boton e IR: interrupciones GPIO. Antirrebote (boton e IR, 27 oct) y LED: IntervalTimer.
 * USB: recepcion por el core de Teensyduino; parser y avisos fuera de ISR.
 * Incluir este archivo SOLO desde el sketch principal.
 * No incluye encoders, cinematica, PID ni PWM de movimiento.
 */
#include <Arduino.h>
#include <IntervalTimer.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if !defined(ARDUINO_TEENSY41) && !defined(LOCOMOCION_TEST)
#error "Seleccionar Teensy 4.1 en Arduino IDE."
#endif
#if !defined(USB_SERIAL) && !defined(LOCOMOCION_TEST)
#error "Seleccionar Tools > USB Type > Serial."
#endif

namespace Locomocion {

// ---------------- CONFIGURACION: EDITAR AQUI ----------------
constexpr uint8_t PIN_BOTON = 23;         // Pulsador entre este pin y GND. (5 oct: era 0)
constexpr uint8_t PIN_IR[2] = {22, 21};   // 5 oct: era {2, 3}, que son EN de los drivers
constexpr uint8_t PIN_LED = LED_BUILTIN;
constexpr uint8_t MODO_BOTON = INPUT_PULLUP;
constexpr uint8_t NIVEL_BOTON_PRESIONADO = LOW;

// 5 oct: LOW medido con la mano frente al IR (confirmar los dos con IR?).
constexpr uint8_t NIVEL_IR_DETECTADO[2] = {LOW, LOW};
constexpr uint8_t MODO_IR[2] = {INPUT_PULLUP, INPUT_PULLUP};
constexpr bool POLARIDAD_IR_CONFIRMADA = true;   // 5 oct: era false

constexpr uint32_t ANTIRREBOTE_BOTON_MS = 30; // Poner 0 si se usa filtro RC.
constexpr uint32_t IR_LIBRE_ESTABLE_MS = 100; // Solo para permitir rearmar.
constexpr uint32_t IR_CONFIRMA_MS = 20;       // 27 oct: antirrebote del IR (el arranque de los motores lo activaba).
constexpr uint32_t LED_SEMIPERIODO_MS = 250;
constexpr uint32_t TICK_US = 1000;
constexpr uint8_t PRIORIDAD_GPIO = 64;
constexpr uint8_t PRIORIDAD_TIMER = 96; // Numero menor = mayor prioridad.

// 26 oct: los comandos llegan de la IdeaBoard por los pines 0 (RX1) y 1 (TX1). Era el USB (Serial).
// Para volver al USB: poner Serial aqui y quitar las dos lineas addMemoryFor... de iniciar().
#define PUERTO Serial1
constexpr uint32_t BAUDIOS_PUERTO = 115200;

// Adaptador de frenado para 4 motores / 2 drivers de 2 canales.
// El modelo del driver aun NO se conoce: por defecto NO se escriben salidas.
// enable es un PERMISO LOGICO. No se escribe PWM al habilitar.
constexpr bool USAR_SALIDAS_DRIVER = true;       // 5 oct: era false
constexpr bool TABLA_DRIVER_CONFIRMADA = true;   // 5 oct: L298N (tabla de su hoja de datos)
struct PinesMotor { uint8_t in1, in2, enable; };
constexpr PinesMotor PIN_MOTOR[4] = {
  // 5 oct: pines reales, en orden de CANAL (como EN/IN1/IN2 de Locomocion_Final.ino)
  {6, 7, 2},      // Canal 1: driver delantero, MOTORA (rueda 1).
  {8, 9, 3},      // Canal 2: driver delantero, MOTORB (rueda 2).
  {10, 11, 4},    // Canal 3: driver trasero, MOTORA (rueda 4).
  {24, 25, 5}     // Canal 4: driver trasero, MOTORB (rueda 3).
};

// L298N: EN bajo = motor libre; EN alto con IN1 = IN2 = freno rapido. (5 oct)
constexpr int8_t NIVEL_EN_DESACTIVADO = LOW;
constexpr int8_t NIVEL_IN1_FRENO = LOW;
constexpr int8_t NIVEL_IN2_FRENO = LOW;
constexpr int8_t NIVEL_EN_FRENO = HIGH;
constexpr bool nivelValido(int8_t x) { return x == LOW || x == HIGH; }
static_assert(!USAR_SALIDAS_DRIVER || (TABLA_DRIVER_CONFIRMADA &&
  nivelValido(NIVEL_EN_DESACTIVADO) && nivelValido(NIVEL_IN1_FRENO) &&
  nivelValido(NIVEL_IN2_FRENO) && nivelValido(NIVEL_EN_FRENO)),
  "Falta confirmar y completar la tabla de frenado del driver.");
static_assert(PIN_BOTON != PIN_IR[0] && PIN_BOTON != PIN_IR[1] &&
  PIN_IR[0] != PIN_IR[1] && PIN_LED != PIN_BOTON &&
  PIN_LED != PIN_IR[0] && PIN_LED != PIN_IR[1], "Pines de entrada repetidos.");

// ---------------- ESTADO Y ACCESO ATOMICO ----------------
// Conserva el estado anterior de IRQ: no habilita IRQ que otro codigo bloqueo.
class GuardiaIRQ {
  uint32_t previo;
public:
  GuardiaIRQ() {
#if defined(LOCOMOCION_TEST)
    previo = __get_PRIMASK();
    __disable_irq();
#else
    // Instrucciones Cortex-M7: evita depender de una funcion CMSIS opcional.
    asm volatile("mrs %0, primask\n\tcpsid i" : "=r"(previo) :: "memory");
#endif
  }
  ~GuardiaIRQ() { if (previo == 0) __enable_irq(); }
  GuardiaIRQ(const GuardiaIRQ&) = delete;
  GuardiaIRQ& operator=(const GuardiaIRQ&) = delete;
};

enum class Estado : uint8_t { CONFIGURAR_IR, DETENIDO_BOTON,
                              HABILITADO, DETENIDO_IR, ERROR_TIMER };
struct Velocidades {
  int32_t vx_mm_s = 0;
  int32_t vy_mm_s = 0;
  int32_t omega_grados_s = 0;
  float vx_m_s = 0;
  float vy_m_s = 0;
  float omega_rad_s = 0;
};
static volatile Estado estado = Estado::CONFIGURAR_IR;
static volatile bool permisoMotores = false;
static volatile uint8_t irEnclavados = 0;
enum Evento : uint32_t { IR1 = 1, IR2 = 2, PARADA_BOTON = 4,
                        CAMBIO_ESTADO = 8, ARRANQUE_BLOQUEADO = 16 };
static volatile uint32_t eventos = 0;
static volatile bool botonCandidato = false;
static volatile uint32_t ultimoCambioBotonMs = 0;
static bool botonEstable = false; // Solo lo modifica el timer.
static bool esperandoIRLibre = false;
static bool irLibreEstable = false;
static uint32_t inicioIRLibreMs = 0;
static volatile bool irCandidato[2] = {false, false};   // 27 oct: IR activo, esperando IR_CONFIRMA_MS
static volatile uint32_t inicioIRActivoMs[2] = {0, 0};
static Velocidades velocidades;
static IntervalTimer temporizador;

inline uint8_t mascaraIR() {
  if (!POLARIDAD_IR_CONFIRMADA) return 0;
  uint8_t m = 0;
  for (uint8_t i = 0; i < 2; ++i)
    if (digitalRead(PIN_IR[i]) == NIVEL_IR_DETECTADO[i]) m |= uint8_t(1u << i);
  return m;
}

// Solo GPIO y operaciones acotadas: puede ejecutarse dentro de ISR.
inline void frenarMotores() {
  if (!USAR_SALIDAS_DRIVER) return;
  for (const PinesMotor& p : PIN_MOTOR) {
    // pinMode devuelve EN a GPIO si el control futuro estaba usando PWM.
    digitalWrite(p.enable, NIVEL_EN_DESACTIVADO);
    pinMode(p.enable, OUTPUT);
    digitalWrite(p.enable, NIVEL_EN_DESACTIVADO);
    digitalWrite(p.in1, NIVEL_IN1_FRENO);
    digitalWrite(p.in2, NIVEL_IN2_FRENO);
    digitalWrite(p.enable, NIVEL_EN_FRENO);
  }
}

// Se llama con GuardiaIRQ activa. No borra el ultimo comando de velocidades.
inline void pararPorIR(uint8_t m) {
  if (m == 0) return;
  const bool cambio = estado != Estado::DETENIDO_IR;
  const uint8_t nuevos = m & ~irEnclavados;
  permisoMotores = false;
  irEnclavados |= m;
  estado = Estado::DETENIDO_IR;
  irLibreEstable = false;
  esperandoIRLibre = false;
  if (cambio || nuevos) {
    frenarMotores();
    eventos |= m | CAMBIO_ESTADO;
  }
}

// ---------------- INTERRUPCIONES GPIO ----------------
inline void isrBoton() {
  GuardiaIRQ guardia;
  botonCandidato = digitalRead(PIN_BOTON) == NIVEL_BOTON_PRESIONADO;
  ultimoCambioBotonMs = millis();
}
// 27 oct: el flanco solo marca cuando se activo; frena el timer si sigue activo IR_CONFIRMA_MS (como el boton).
inline void marcarIR(uint8_t i) {
  if (POLARIDAD_IR_CONFIRMADA && !irCandidato[i] &&
      digitalRead(PIN_IR[i]) == NIVEL_IR_DETECTADO[i]) {
    irCandidato[i] = true;
    inicioIRActivoMs[i] = millis();
  }
}
inline void isrIR1() {
  GuardiaIRQ guardia;
  marcarIR(0);
}
inline void isrIR2() {
  GuardiaIRQ guardia;
  marcarIR(1);
}

inline void procesarPulsacion() {
  if (!POLARIDAD_IR_CONFIRMADA || estado == Estado::ERROR_TIMER) {
    eventos |= ARRANQUE_BLOQUEADO;
    return;
  }
  const uint8_t activos = mascaraIR();
  if (activos) {
    pararPorIR(activos);
    eventos |= ARRANQUE_BLOQUEADO;
    return;
  }
  if (estado == Estado::HABILITADO) {
    permisoMotores = false;
    estado = Estado::DETENIDO_BOTON;
    frenarMotores();
    eventos |= PARADA_BOTON | CAMBIO_ESTADO;
  } else if (estado == Estado::DETENIDO_IR && !irLibreEstable) {
    eventos |= ARRANQUE_BLOQUEADO;
  } else {
    irEnclavados = 0;
    permisoMotores = true; // Permiso logico para el controlador futuro.
    estado = Estado::HABILITADO;
    eventos |= CAMBIO_ESTADO;
  }
}

// El timer da servicio al antirrebote aunque loop() este ocupado.
// No usa Serial, delay, memoria dinamica ni conversiones a float.
inline void isrTick() {
  GuardiaIRQ guardia;
  const uint32_t ahora = millis();
  const uint8_t activos = mascaraIR();
  // 27 oct: un IR frena solo si lleva IR_CONFIRMA_MS activo, sin soltarse en ninguna lectura.
  uint8_t confirmados = 0;
  for (uint8_t i = 0; i < 2; ++i) {
    if (!(activos & (1u << i))) irCandidato[i] = false;
    else if (!irCandidato[i]) { irCandidato[i] = true; inicioIRActivoMs[i] = ahora; } // sin flanco
    if (irCandidato[i] && uint32_t(ahora - inicioIRActivoMs[i]) >= IR_CONFIRMA_MS)
      confirmados |= uint8_t(1u << i);
  }
  if (confirmados) {
    pararPorIR(confirmados); // Tambien detecta un nivel activo que ya estaba presente.
  } else if (activos) {
    esperandoIRLibre = false; // Todavia no frena, pero tampoco esta libre para rearmar.
    irLibreEstable = false;
  } else if (POLARIDAD_IR_CONFIRMADA) {
    if (!esperandoIRLibre) {
      esperandoIRLibre = true;
      inicioIRLibreMs = ahora;
    }
    irLibreEstable = uint32_t(ahora - inicioIRLibreMs) >= IR_LIBRE_ESTABLE_MS;
  }
  if (botonCandidato != botonEstable &&
      uint32_t(ahora - ultimoCambioBotonMs) >= ANTIRREBOTE_BOTON_MS) {
    botonEstable = botonCandidato;
    if (botonEstable) procesarPulsacion(); // Una accion por pulsacion estable.
  }
  const bool led = estado == Estado::HABILITADO ||
    (estado == Estado::DETENIDO_IR &&
     (ahora / LED_SEMIPERIODO_MS) % 2u == 0);
  digitalWrite(PIN_LED, led ? HIGH : LOW);
}

// ---------------- PARSER DE TRES ENTEROS ----------------
inline void saltarEspacios(const char*& p) {
  while (*p == ' ' || *p == '\t') ++p;
}
inline bool leerEntero(const char*& p, int32_t& resultado) {
  saltarEspacios(p);
  const bool negativo = *p == '-';
  if (*p == '-' || *p == '+') ++p;
  if (*p < '0' || *p > '9') return false;
  const uint32_t limite = negativo ? 2147483648u : 2147483647u;
  uint32_t n = 0;
  while (*p >= '0' && *p <= '9') {
    const uint8_t d = uint8_t(*p++ - '0');
    if (n > (limite - d) / 10u) return false;
    n = n * 10u + d;
  }
  resultado = negativo ? (n == 2147483648u ? INT32_MIN : -int32_t(n))
                       : int32_t(n);
  saltarEspacios(p);
  return true;
}
inline bool interpretarVelocidades(const char* texto, Velocidades& v) {
  const char* p = texto;
  int32_t x, y, w;
  if (!leerEntero(p, x) || *p++ != ',') return false;
  if (!leerEntero(p, y) || *p++ != ',') return false;
  if (!leerEntero(p, w) || *p != '\0') return false;
  v.vx_mm_s = x;
  v.vy_mm_s = y;
  v.omega_grados_s = w;
  v.vx_m_s = float(x) * 0.001f;
  v.vy_m_s = float(y) * 0.001f;
  v.omega_rad_s = float(w) * (3.14159265358979323846f / 180.0f);
  return true;
}

// ---------------- USB: SOLO DESDE loop() ----------------
constexpr size_t RX_TAM = 80;
constexpr size_t TX_TAM = 64;
static char rx[RX_TAM];
static size_t rxUsados = 0;
static bool descartarLinea = false;
static const char* errorLinea = "ERR,LINEA_LARGA\n";
static char respuesta[TX_TAM] = {};
static uint8_t modoTelemetria = 0; // Agregado 5 oct: lo cambia el comando t.
static uint8_t irPorAvisar = 0;
static bool botonPorAvisar = false;
static bool bloqueadoPorAvisar = false;
static bool estadoPorAvisar = true;
static bool usbAnterior = false;

inline void describirEstado(char* destino, size_t tam) {
  Estado copia;
  uint8_t ir;
  {
    GuardiaIRQ guardia;
    copia = estado;
    ir = irEnclavados;
  }
  switch (copia) {
    case Estado::CONFIGURAR_IR:
      snprintf(destino, tam, "ESTADO,DETENIDO,CONFIGURAR_IR\n"); break;
    case Estado::DETENIDO_BOTON:
      snprintf(destino, tam, "ESTADO,DETENIDO,BOTON\n"); break;
    case Estado::HABILITADO:
      snprintf(destino, tam, "ESTADO,HABILITADO\n"); break;
    case Estado::DETENIDO_IR:
      snprintf(destino, tam, "ESTADO,DETENIDO,IR,%u\n", unsigned(ir)); break;
    case Estado::ERROR_TIMER:
      snprintf(destino, tam, "ESTADO,DETENIDO,ERROR_TIMER\n"); break;
  }
}
inline void procesarLinea(char* linea) {
  // Consultas opcionales para pruebas: no modifican las velocidades.
  if (strcmp(linea, "IR?") == 0) {
    snprintf(respuesta, TX_TAM, "IR,RAW,%d,%d,CONFIRMADA,%u\n",
      digitalRead(PIN_IR[0]), digitalRead(PIN_IR[1]),
      unsigned(POLARIDAD_IR_CONFIRMADA));
  } else if (strcmp(linea, "ESTADO?") == 0) {
    describirEstado(respuesta, TX_TAM);
  } else if (strcmp(linea, "VERSION?") == 0) {
    // 30 nov: para confirmar que programa quedo grabado (cambiar el texto en cada hex nuevo)
    snprintf(respuesta, TX_TAM, "VERSION,30nov_lado_b\n");
  } else if (strcmp(linea, "t") == 0 || strcmp(linea, "T") == 0) {
    // Agregado 5 oct: telemetria 0 nada, 1 ruedas, 2 robot, 3 registro completo.
    modoTelemetria = uint8_t((modoTelemetria + 1) % 4);
    snprintf(respuesta, TX_TAM, "TELEMETRIA,%u\n", unsigned(modoTelemetria));
  } else {
    Velocidades nuevo;
    if (!interpretarVelocidades(linea, nuevo)) {
      snprintf(respuesta, TX_TAM, "ERR,FORMATO\n");
      return;
    }
    {
      GuardiaIRQ guardia;
      velocidades = nuevo; // Se guardan tambien estando detenido.
    }
    snprintf(respuesta, TX_TAM, "ACK,%ld,%ld,%ld\n",
      long(nuevo.vx_mm_s), long(nuevo.vy_mm_s), long(nuevo.omega_grados_s));
  }
}
inline void recibirUSB() {
  if (respuesta[0]) return; // Backpressure; conserva la respuesta pendiente.
  // Maximo 64 bytes y una linea por llamada para dar tiempo a las otras tareas.
  for (uint8_t n = 0; n < 64 && PUERTO.available() > 0; ++n) {   // 26 oct: era Serial
    const int c = PUERTO.read();
    if (c < 0) break;
    if (c == '\n') {
      if (descartarLinea) snprintf(respuesta, TX_TAM, "%s", errorLinea);
      else {
        if (rxUsados && rx[rxUsados - 1] == '\r') --rxUsados;
        rx[rxUsados] = '\0';
        procesarLinea(rx);
      }
      rxUsados = 0;
      descartarLinea = false;
      break;
    }
    if (descartarLinea) continue;
    if (c == 0 || (c < 32 && c != '\t' && c != '\r') || c > 126) {
      descartarLinea = true;
      errorLinea = "ERR,FORMATO\n";
    } else if (rxUsados >= RX_TAM - 1) {
      descartarLinea = true;
      errorLinea = "ERR,LINEA_LARGA\n";
    } else rx[rxUsados++] = char(c);
  }
}
inline bool transmitirSinEsperar(const char* mensaje) {
  const size_t n = strlen(mensaje);
  if (!PUERTO || PUERTO.availableForWrite() < int(n)) return false;   // 26 oct: era Serial
  return PUERTO.write(reinterpret_cast<const uint8_t*>(mensaje), n) == n;
}
inline void actualizarUSB() {
  // Recoge eventos con IRQ bloqueadas solo durante la copia de bits.
  uint32_t e;
  {
    GuardiaIRQ guardia;
    e = eventos;
    eventos = 0;
  }
  irPorAvisar |= uint8_t(e & (IR1 | IR2));
  botonPorAvisar |= (e & PARADA_BOTON) != 0;
  bloqueadoPorAvisar |= (e & ARRANQUE_BLOQUEADO) != 0;
  estadoPorAvisar |= (e & CAMBIO_ESTADO) != 0;

  const bool conectado = bool(PUERTO);   // 26 oct: era Serial (Serial1 siempre da true)
  if (conectado != usbAnterior) {
    // No concatena una linea incompleta de una sesion USB con la siguiente.
    rxUsados = 0;
    descartarLinea = false;
    respuesta[0] = '\0';
    estadoPorAvisar = true;
    usbAnterior = conectado;
  }
  if (!conectado) return;
  char aviso[TX_TAM];
  // Primero avisos de interrupcion; despues estado, bloqueo y ACK/consultas.
  if (irPorAvisar) {
    snprintf(aviso, TX_TAM, "INTERRUMPIDO,IR,%u\n", unsigned(irPorAvisar));
    if (transmitirSinEsperar(aviso)) irPorAvisar = 0;
  } else if (botonPorAvisar) {
    if (transmitirSinEsperar("INTERRUMPIDO,BOTON\n")) botonPorAvisar = false;
  } else if (estadoPorAvisar) {
    describirEstado(aviso, TX_TAM);
    if (transmitirSinEsperar(aviso)) estadoPorAvisar = false;
  } else if (bloqueadoPorAvisar) {
    if (transmitirSinEsperar("ARRANQUE,BLOQUEADO\n")) bloqueadoPorAvisar = false;
  } else if (respuesta[0] && transmitirSinEsperar(respuesta)) respuesta[0] = '\0';
  recibirUSB();
}

// ---------------- FUNCIONES PUBLICAS ----------------
inline bool habilitado() { return permisoMotores; }
inline uint8_t telemetria() { return modoTelemetria; } // Agregada 5 oct.
// Agregada 5 oct (la llama Locomocion_Final.ino): parar por una falla del control.
// Queda DETENIDO igual que con el boton y frena; para seguir hay que apretar el boton.
inline void pararPorFalla() {
  GuardiaIRQ guardia;
  if (estado != Estado::HABILITADO) return;
  permisoMotores = false;
  estado = Estado::DETENIDO_BOTON;
  frenarMotores();
  eventos |= CAMBIO_ESTADO;
}
inline Velocidades comando() {
  GuardiaIRQ guardia;
  return velocidades;
}
inline bool iniciar() {
  // 26 oct: puerto por pines (Serial1) con bufferes mas grandes, para que quepan la telemetria y los avisos
  static uint8_t bufferTx[256];
  static uint8_t bufferRx[128];
  PUERTO.begin(BAUDIOS_PUERTO);
  PUERTO.addMemoryForWrite(bufferTx, sizeof(bufferTx));
  PUERTO.addMemoryForRead(bufferRx, sizeof(bufferRx));
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  pinMode(PIN_BOTON, MODO_BOTON);
  for (uint8_t i = 0; i < 2; ++i) pinMode(PIN_IR[i], MODO_IR[i]);
  {
    GuardiaIRQ guardia;
    permisoMotores = false;
    velocidades = Velocidades{};
    estado = POLARIDAD_IR_CONFIRMADA ? Estado::DETENIDO_BOTON : Estado::CONFIGURAR_IR;
    botonCandidato = digitalRead(PIN_BOTON) == NIVEL_BOTON_PRESIONADO;
    botonEstable = botonCandidato; // Un boton sostenido al encender no arranca.
    ultimoCambioBotonMs = millis();
    irEnclavados = 0;
    eventos = CAMBIO_ESTADO;
    esperandoIRLibre = false;
    irLibreEstable = false;
    if (USAR_SALIDAS_DRIVER) {
      for (const PinesMotor& p : PIN_MOTOR) {
        digitalWrite(p.enable, NIVEL_EN_DESACTIVADO);
        pinMode(p.enable, OUTPUT);
        pinMode(p.in1, OUTPUT);
        pinMode(p.in2, OUTPUT);
      }
      frenarMotores();
    }
    attachInterrupt(digitalPinToInterrupt(PIN_BOTON), isrBoton, CHANGE);
    // CHANGE permite configurar indistintamente deteccion LOW o HIGH.
    attachInterrupt(digitalPinToInterrupt(PIN_IR[0]), isrIR1, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_IR[1]), isrIR2, CHANGE);
    // Todos los GPIO attachInterrupt comparten esta prioridad, incluidos
    // los encoders que se agreguen. No hay una prioridad distinta por pin.
    NVIC_SET_PRIORITY(IRQ_GPIO6789, PRIORIDAD_GPIO);
    pararPorIR(mascaraIR()); // No depende de que ocurra un flanco al arrancar.
  }
  const bool ok = temporizador.begin(isrTick, TICK_US);
  if (ok) temporizador.priority(PRIORIDAD_TIMER);
  else {
    GuardiaIRQ guardia;
    permisoMotores = false;
    estado = Estado::ERROR_TIMER;
    frenarMotores();
    eventos |= CAMBIO_ESTADO;
  }
  // Serial USB ya se inicializa en el core: no esperamos a la computadora.
  return ok;
}

} // namespace Locomocion
