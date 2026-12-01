# 2. Locomoción: la Teensy 4.1

**Capítulo 2 del documento MT9005-PF-MC · Revisión 1 · 1 dic 2026**
Archivos de código: `Locomocion_Final/Locomocion_Final.ino` (md5 `37892416`) y `Locomocion_Final/LocomocionInterrupts.h` (md5 `a02ae5a1`). El programa grabado es `30nov_lado_b`.

> **NOTA:** Este capítulo usa C++ (Arduino), no Python. La sección 2.2.1 da los términos de C++.

## 2.1 Objetivo

Después de este capítulo, usted puede explicar:

- cómo la Teensy mide la velocidad de cada rueda;
- cómo la Teensy pasa el comando `vx,vy,w` a la velocidad de cada rueda;
- cómo la Teensy calcula el PWM con la prealimentación y el PI;
- cómo el botón y los IR paran el robot.

## 2.2 Términos de este capítulo

### 2.2.1 Términos de C++ y Arduino

| Término | Significado en este manual | Ejemplo |
|---|---|---|
| `setup()` | La función que Arduino ejecuta una vez, al encender la placa. | Línea 318 del `.ino` |
| `loop()` | La función que Arduino ejecuta otra vez cada vez que termina, sin fin. | Línea 336 del `.ino` |
| `//` | Comentario. El compilador no lo usa. | Línea 51 del `.ino` |
| Tipos | `int` y `long`: enteros. `float`: número con decimales. `bool`: verdadero o falso. `uint32_t`: entero sin signo de 32 bits. | Líneas 112–126 del `.ino` |
| `constexpr` | Una constante. El valor no cambia mientras el programa funciona. | `constexpr float RADIO = 0.030f;` (línea 49) |
| `0.030f` | La `f` final dice que el número es `float`. | Línea 49 del `.ino` |
| Arreglo `[4]` | Cuatro valores con un solo nombre. `w[0]` es el primer valor y `w[3]` es el último. | `float w[4]` (línea 113) |
| Índice `i` | La posición en el arreglo. En este programa, `i` es la rueda: 0, 1, 2 o 3. | Línea 172 del `.ino` |
| `for (int i = 0; i < 4; ++i)` | Repite el bloque 4 veces, con `i` = 0, 1, 2 y 3. | Línea 172 del `.ino` |
| `++x`, `--x` | Suma 1 o resta 1 a x. | Línea 102 del `.ino` |
| `a ? b : c` | Si a es verdadero, el resultado es b. Si no, el resultado es c. | `objetivo[i] > 0 ? 1 : -1` (línea 204) |
| `&&`, `\|\|`, `!` | y, o, no. | Línea 185 del `.ino` |
| `return` | Termina la función. Puede devolver un valor. | Línea 238 del `.ino` |
| `void` | La función no devuelve un valor. | `void motor(int i, int valor)` (línea 131) |
| Estructura (`struct`) | Un grupo de datos con un nombre. Forma: `c.vx_m_s`. | `Velocidades` (línea 99 del `.h`) |
| `Locomocion::` | El prefijo de las funciones del archivo `.h`. | `Locomocion::comando()` (línea 180 del `.ino`) |
| `#include` | Agrega otro archivo al programa. | Línea 18 del `.ino` |
| `volatile` | Una variable que una interrupción puede cambiar en cualquier momento. | `volatile long cuentas[4]` (línea 101) |
| `millis()`, `micros()` | El tiempo desde el encendido, en milisegundos o en microsegundos. | Líneas 289 y 338 del `.ino` |
| `fabsf`, `fmaxf`, `fminf` | Valor absoluto, máximo y mínimo de números `float`. | Línea 188 del `.ino` |
| `constrain(x, a, b)` | Deja x entre a y b. | Línea 215 del `.ino` |
| `lroundf(x)` | Redondea x al entero más cercano. | Línea 142 del `.ino` |
| `snprintf` | Escribe un texto con números en un arreglo de caracteres. | Línea 279 del `.ino` |

### 2.2.2 Términos de control y motores

| Término | Significado en este manual |
|---|---|
| Periodo | Una repetición del control de la Teensy. Dura 50 ms (`TS_MS`, línea 51). No es igual al ciclo de 0,1 s de la Pi. |
| Interrupción (ISR) | Una función que el procesador ejecuta en el momento de un evento. El procesador deja `loop()`, ejecuta la ISR y vuelve. |
| Encoder | El sensor de cada motor. Da dos señales digitales, A y B, que cambian cuando la rueda gira. |
| Cuenta | Un cambio de A o de B. El programa suma 1 o resta 1 en cada cambio. |
| Lectura 4X | El programa cuenta los cambios de subida y de bajada de A y de B: cuatro cuentas por pulso. |
| CPR | Cuentas por vuelta de la rueda: 900 en 4X (línea 48). |
| ω (omega) | La velocidad angular de una rueda, en rad/s. |
| Objetivo | La ω que la rueda necesita para cumplir el comando. Sale de la cinemática inversa. |
| Referencia (`ref`) | El objetivo después de la rampa. El PI usa la referencia. |
| Error (`e`) | La referencia menos la ω medida. |
| PWM | El valor de 0 a 255 que la Teensy escribe al driver. Más PWM da más voltaje medio al motor. |
| Driver (L298N) | El puente H que da potencia a dos motores. EN recibe el PWM; IN1 e IN2 dan el sentido. |
| Prealimentación (`uff`) | El PWM que una rueda necesita para una ω, según una recta medida. No usa el error. |
| PI | El controlador proporcional e integral. Corrige el PWM con el error. |
| `KP`, `KI` | Las ganancias proporcional e integral del PI, una para cada rueda. |
| Integral | La suma del error en el tiempo, multiplicada por `KI`. Corrige el error que queda. |
| Saturación | El PWM llega a su límite y no puede subir más. |
| Anti-windup | Una corrección de la integral cuando el PWM está saturado. Impide que la integral crezca sin fin. |
| Método lambda (λ) | Un método para calcular `KP` y `KI` desde el modelo de primer orden del motor. λ es el tiempo de respuesta deseado. |
| Rampa | El límite de cambio de la referencia: 4 rad/s². La referencia no salta. |
| Despegue | La fase en que la rueda está quieta y el PWM sube poco a poco hasta que la rueda gira. |
| Habilitada | La Teensy tiene permiso para mover los motores. El botón da el permiso. |
| Antirrebote | Un filtro de tiempo para el botón y los IR. Una señal cuenta solo si dura un tiempo mínimo. |
| IR | Un sensor infrarrojo de obstáculo cercano. La Teensy tiene dos (`PIN_IR`, línea 27 del `.h`). |
| Falla | Una parada del robot por una protección. La Teensy manda `FALLA,motivo,rueda`. |

## 2.3 Descripción general

**Idea general.** La Teensy recibe un comando `vx,vy,w` y tiene que mover el robot a esa velocidad. Para esto, la Teensy trabaja con cada rueda por separado.

Primero, la Teensy calcula la ω que cada rueda necesita. Ese cálculo es la cinemática inversa del mecanum. Después, la Teensy controla cada rueda para que gire a esa ω.

El control es de lazo cerrado. Cada 50 ms, la Teensy mide la ω real con el encoder, la compara con la referencia y corrige el PWM. Si una rueda va lenta, el PI sube el PWM.

El PWM tiene dos partes. La prealimentación da casi todo el PWM, con una recta medida para cada rueda. El PI corrige la diferencia que queda.

Al mismo tiempo, la Teensy cuida la seguridad. El botón y los IR funcionan con interrupciones: frenan los motores en el momento, aunque el control esté ocupado.

```
                            ┌─────────────── prealimentación (uff) ───────────┐
                            │                                                 ▼
comando ─► cinemática ─► objetivo ─► rampa ─► ref ─►(+)─► PI ─────────────►(+)─► PWM ─► driver ─► motor
vx,vy,w     inversa        ω                        ▲ −                                              │
                                                    │                                                │
                                                    └──────── ω medida ◄── encoder ◄─────────────────┘
```

El trabajo está en dos archivos:

| Archivo | Qué tiene |
|---|---|
| `Locomocion_Final.ino` | El control: encoders, cinemática, prealimentación, PI, PWM, protecciones y telemetría. |
| `LocomocionInterrupts.h` | La seguridad y la comunicación: botón, IR, LED, puerto serie y lectura del comando. |

## 2.4 El código, bloque por bloque

### 2.4.1 Los parámetros

**Idea general.** Al inicio del programa están los números fijos del robot: la geometría, el periodo, los límites y las ganancias. Si un número cambia, el programa cambia en un solo lugar.

`Locomocion_Final/Locomocion_Final.ino`, líneas 47–59, 66–71:
```cpp
  47  constexpr float DOS_PI = 6.28318530718f;
  48  constexpr float CPR = 900.0f;            // cuentas por vuelta de RUEDA en 4X (medido)
  49  constexpr float RADIO = 0.030f;          // m
  50  constexpr float K_GEOMETRICO = 0.180f;   // m, l + w
  51  constexpr uint32_t TS_MS = 50;           // periodo del bucle
  52  constexpr uint32_t DT_MAX_US = 75000;    // periodo maximo tolerado (1.5 T)
  53  // 28 nov: bateria 2S (~8 V) en VMS en vez del PowerBoost (5.2 V). Las tablas y el PI se hicieron con ~5 V,
  54  // asi que el control sigue en "PWM de 5 V" y al escribir al pin se multiplica por ESCALA_PWM.
  55  // 28 nov: 0.6 salio al aire; en el piso andando usa lo que da la tabla con FF_PISO si es 0.7
  56  constexpr float ESCALA_PWM = 0.7f;
  57  constexpr float PWM_MAX = 255.0f / ESCALA_PWM;   // 364 "de 5 V" = 255 en el pin (era 255, 8 bits)
  58  constexpr float W_MAX = 6.0f;            // rad/s, limite de referencia (peor caso: lateral en piso)
  59  constexpr float ACEL_REF = 4.0f;         // rad/s^2, rampa de referencia
     ...
  66  // PI por rueda fisica (error en rad/s -> PWM). Metodo lambda, lambda = 0.30 s.
  67  // 26 nov: KP x4 (antes {1.2668, 1.1710, 1.3438, 0.9834}, del aire con tau ~0.07 s).
  68  // En el piso tau ~0.25 s y KP = tau/(K*lambda), KI = 1/(K*lambda) no cambia.
  69  constexpr float KP[4]  = {5.06720916f, 4.68412904f, 5.37539332f, 3.93377112f};
  70  constexpr float KI[4]  = {18.60252096f, 22.27672532f, 22.70939295f, 18.74861700f};
  71  constexpr float KAW    = 3.33333333f;    // 1/s = 1/lambda, anti-windup por back-calculation
```

| Línea | Qué hace |
|---|---|
| 48 | `CPR`: 900 cuentas por vuelta de la rueda, en lectura 4X. Es un valor medido. |
| 49 | `RADIO`: el radio de la rueda, 0,030 m. |
| 50 | `K_GEOMETRICO`: ℓ + w = 0,180 m. Es la suma de la mitad del largo y la mitad del ancho entre ruedas. |
| 51 | `TS_MS`: el periodo del control, 50 ms. |
| 52 | `DT_MAX_US`: el periodo más largo permitido, 75 ms. Si un periodo dura más, la Teensy para (falla). |
| 53–56 | `ESCALA_PWM`: 0,7. Con la batería 2S (~8 V), la Teensy escribe al pin el 70 % del PWM calculado. |
| 57 | `PWM_MAX`: 255 / 0,7 = 364. Es el límite del PWM calculado: 364 × 0,7 = 255 en el pin. |
| 58 | `W_MAX`: 6 rad/s. Ninguna rueda recibe un objetivo mayor. |
| 59 | `ACEL_REF`: 4 rad/s². Es la pendiente de la rampa. |
| 66–68 | El PI se calculó con el método lambda, con λ = 0,30 s. En el piso, τ ≈ 0,25 s. |
| 69–70 | `KP` y `KI`: una ganancia para cada rueda. |
| 71 | `KAW` = 1/λ = 3,33 1/s. Es la ganancia del anti-windup. |

> **NOTA:** Las líneas 22–31 dan los pines y el cableado. Las conexiones traseras van cruzadas: `CANAL_MOTOR` y los signos corrigen eso. Las líneas 33–44 revisan al compilar que ningún pin está repetido.

### 2.4.2 `setup()` y `loop()`

**Idea general.** `setup()` prepara la placa una vez: pines, interrupciones de los encoders y el módulo del botón y los IR.

`loop()` se repite miles de veces por segundo. En cada vuelta, atiende el puerto serie. Después mira el reloj. Si pasaron 50 ms desde el último periodo, ejecuta un periodo del control.

Así el puerto serie responde rápido, y el control tiene un periodo fijo de 50 ms.

`Locomocion_Final/Locomocion_Final.ino`, líneas 318–343:
```cpp
 318  void setup() {
 319    analogWriteResolution(8);
 320    for (int c = 0; c < 4; ++c) {
 321      pinMode(A[c], INPUT_PULLUP);
 322      pinMode(B[c], INPUT_PULLUP);
 323    }
 324    Locomocion::iniciar();                               // motores en freno, boton, IR, LED
 325    for (int c = 0; c < 4; ++c) {
 326      attachInterrupt(digitalPinToInterrupt(A[c]), ISR_A[c], CHANGE);
 327      attachInterrupt(digitalPinToInterrupt(B[c]), ISR_B[c], CHANGE);
 328    }
 329    noInterrupts();
 330    for (int g = 0; g < 4; ++g) anteriores[g] = cuentas[g];
 331    interrupts();
 332    tAnteriorMs = millis();
 333    tAnteriorUs = micros();
 334  }
 335
 336  void loop() {
 337    Locomocion::actualizarUSB();                         // punto 3: recepcion y avisos
 338    const uint32_t ahora = millis();
 339    if ((uint32_t)(ahora - tAnteriorMs) < TS_MS) return;
 340    tAnteriorMs += TS_MS;                                // sin acumular error de periodo
 341    if ((uint32_t)(ahora - tAnteriorMs) >= TS_MS) tAnteriorMs = ahora;  // resincroniza
 342    bucleTemporizado(ahora);
 343  }
```

| Línea | Qué hace |
|---|---|
| 319 | El PWM tiene 8 bits: de 0 a 255. |
| 320–323 | Los pines A y B de los encoders son entradas con resistencia de pull-up. |
| 324 | Prepara el botón, los IR, el LED y el puerto serie. Deja los motores frenados (sección 2.4.9). |
| 325–328 | Conecta una interrupción a cada cambio (`CHANGE`) de A y de B de los cuatro encoders. |
| 329–331 | Copia las cuentas iniciales. |
| 332–333 | Guarda la hora de inicio. |
| 337 | Atiende el puerto serie en cada vuelta: lee el comando y manda los avisos (sección 2.4.10). |
| 338–339 | Si no pasaron 50 ms desde el último periodo, sale de `loop()`. |
| 340 | Suma 50 ms a la hora del último periodo. Así el error de tiempo no se acumula. |
| 341 | Si la Teensy se atrasó más de un periodo, usa la hora actual. |
| 342 | Ejecuta un periodo del control. |

### 2.4.3 El periodo de 50 ms: `bucleTemporizado()`

**Idea general.** Cada periodo tiene tres pasos, siempre en este orden. Paso 1: medir la ω de cada rueda. Paso 2: calcular la ω que cada rueda necesita. Paso 3: calcular y escribir el PWM.

Antes del paso 3, la Teensy revisa si tiene permiso para mover los motores y si las protecciones están bien. Si algo falla, no escribe el PWM.

`Locomocion_Final/Locomocion_Final.ino`, líneas 288–315:
```cpp
 288  void bucleTemporizado(uint32_t tMs) {
 289    const uint32_t t0 = micros();
 290    const uint32_t du = t0 - tAnteriorUs;                // tiempo real del periodo
 291    tAnteriorUs = t0;
 292    const float dt = du * 1e-6f;
 293
 294    long dc[4];
 295    medirVelocidades(dt, dc);                            // 1)
 296    calcularObjetivos();                                 // 2)
 297
 298    const bool hab = Locomocion::habilitado();
 299    if (hab && !estabaHabilitado) reiniciarControl();    // arranque limpio tras boton
 300    estabaHabilitado = hab;
 301
 302    if (hab && du > DT_MAX_US) avisarFalla("PERIODO_MAYOR_75MS", -1);
 303    else if (!hab) reiniciarControl();                   // boton o IR: frenado por ISR
 304    else if (revisarProtecciones(dc)) {
 305      int u[4];
 306      for (int i = 0; i < 4; ++i) u[i] = controlar(i, dt);   // 3)
 307      // Comprobar permiso y escribir sin que una ISR del IR quede en medio.
 308      Locomocion::GuardiaIRQ guardia;
 309      if (Locomocion::habilitado()) for (int i = 0; i < 4; ++i) motor(i, u[i]);
 310    }
 311
 312    cinematicaDirecta();
 313    tEjecUs = micros() - t0;
 314    imprimirTelemetria(tMs, du);
 315  }
```

| Línea | Qué hace |
|---|---|
| 289–292 | Mide la duración real del periodo con `micros()`. `dt` está en segundos. |
| 295 | Paso 1: mide la ω de cada rueda (sección 2.4.4). |
| 296 | Paso 2: calcula el objetivo de cada rueda (sección 2.4.5). |
| 298–300 | Si la Teensy recién recibió el permiso, borra el estado del control. Así arranca limpio. |
| 302 | Si el periodo duró más de 75 ms, para el robot con una falla. |
| 303 | Si la Teensy no tiene permiso, borra el estado del control. Los motores ya están frenados. |
| 304 | Revisa las protecciones (sección 2.4.8). |
| 305–306 | Paso 3: calcula el PWM de cada rueda (sección 2.4.6). |
| 308–309 | Bloquea las interrupciones. Si la Teensy todavía tiene permiso, escribe el PWM a los cuatro motores. |
| 312 | Calcula la velocidad del robot con las ω medidas (cinemática directa). |
| 313 | Mide cuánto tardó el periodo. |
| 314 | Manda la telemetría. |

> **NOTA:** La línea 308 impide un problema: un IR frena los motores, y un instante después el control escribe el PWM otra vez. Con las interrupciones bloqueadas, el control revisa el permiso y escribe sin una interrupción en medio.

### 2.4.4 Paso 1: la velocidad de cada rueda

**Idea general.** El encoder da dos señales, A y B, desfasadas un cuarto de pulso. Cada cambio de A o de B produce una interrupción, y la ISR suma o resta una cuenta.

El sentido sale de comparar A con B. Si la rueda gira hacia un lado, A y B tienen una relación; hacia el otro lado, la relación contraria.

Cada 50 ms, la Teensy mira cuántas cuentas sumó cada rueda. Con 900 cuentas por vuelta, calcula cuántas vueltas dio la rueda y la divide entre el tiempo.

`Locomocion_Final/Locomocion_Final.ino`, líneas 101–109:
```cpp
 101  volatile long cuentas[4] = {0, 0, 0, 0};   // por canal electrico
 102  void contarA(int g) { if (digitalRead(A[g]) == digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
 103  void contarB(int g) { if (digitalRead(A[g]) != digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
 104  void a1() { contarA(0); } void b1() { contarB(0); }
 105  void a2() { contarA(1); } void b2() { contarB(1); }
 106  void a3() { contarA(2); } void b3() { contarB(2); }
 107  void a4() { contarA(3); } void b4() { contarB(3); }
 108  void (*const ISR_A[4])() = {a1, a2, a3, a4};
 109  void (*const ISR_B[4])() = {b1, b2, b3, b4};
```

| Línea | Qué hace |
|---|---|
| 101 | `cuentas`: las cuentas de cada encoder. Es `volatile` porque las ISR la cambian. |
| 102 | ISR de un cambio de A: si A = B, suma 1; si no, resta 1. |
| 103 | ISR de un cambio de B: si A ≠ B, suma 1; si no, resta 1. |
| 104–109 | Una ISR para cada señal de cada encoder: 8 ISR en total. |

`Locomocion_Final/Locomocion_Final.ino`, líneas 166–176:
```cpp
 166  void medirVelocidades(float dt, long dc[4]) {
 167    long actuales[4];
 168    noInterrupts();                                   // copia atomica
 169    for (int g = 0; g < 4; ++g) actuales[g] = cuentas[g];
 170    interrupts();
 171    for (int g = 0; g < 4; ++g) { dc[g] = actuales[g] - anteriores[g]; anteriores[g] = actuales[g]; }
 172    for (int i = 0; i < 4; ++i) {
 173      w[i] = SIGNO_ENCODER[i] * DOS_PI * dc[GRUPO_ENCODER[i]] / (CPR * dt);
 174      quietas[i] = fabsf(w[i]) < W_QUIETA ? min(quietas[i] + 1, 3) : 0;
 175    }
 176  }
```

| Línea | Qué hace |
|---|---|
| 168–170 | Copia las cuentas con las interrupciones apagadas. Así una ISR no cambia un valor en medio de la copia. |
| 171 | `dc`: las cuentas de este periodo. Es la cuenta actual menos la cuenta anterior. |
| 173 | ω = signo · 2π · `dc` / (900 · `dt`). El signo corrige el sentido de cada encoder. |
| 174 | `quietas`: cuenta los periodos seguidos con \|ω\| < 0,5 rad/s, hasta 3. |

```
ω = 2π · Δcuentas / (CPR · dt)
```

Ejemplo: una rueda suma 45 cuentas en 0,05 s. ω = 2π · 45 / (900 · 0,05) = 6,28 rad/s. Es una vuelta por segundo.

### 2.4.5 Paso 2: la cinemática del mecanum

**Idea general.** Las ruedas mecanum tienen rodillos a 45°. Por eso el robot se puede mover en cualquier dirección: adelante, de lado o en giro.

La cinemática inversa responde esta pregunta: «Para mover el robot a `vx, vy, w`, ¿qué ω necesita cada rueda?». Cada rueda suma o resta las tres partes del movimiento.

Si una rueda pide más de 6 rad/s, el programa no recorta solo esa rueda. Escala las cuatro ruedas por igual. Así el robot va más lento, pero en la misma dirección.

`Locomocion_Final/Locomocion_Final.ino`, líneas 179–190:
```cpp
 179  void calcularObjetivos() {
 180    const Locomocion::Velocidades c = Locomocion::comando();  // ya en m/s y rad/s
 181    objetivo[0] = (c.vx_m_s - c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
 182    objetivo[1] = (c.vx_m_s + c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
 183    objetivo[2] = (c.vx_m_s + c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
 184    objetivo[3] = (c.vx_m_s - c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
 185    deLado = fabsf(c.vy_m_s) >= 0.020f && fabsf(c.vy_m_s) >= fabsf(c.vx_m_s);   // 30 nov
 186    // Saturacion proporcional: conserva la direccion del movimiento.
 187    float mayor = 0;
 188    for (int i = 0; i < 4; ++i) mayor = fmaxf(mayor, fabsf(objetivo[i]));
 189    if (mayor > W_MAX) for (int i = 0; i < 4; ++i) objetivo[i] *= W_MAX / mayor;
 190  }
```

| Línea | Qué hace |
|---|---|
| 180 | Lee el último comando. El archivo `.h` ya lo pasó a m/s y rad/s (sección 2.4.10). |
| 181–184 | Calcula el objetivo de cada rueda con la cinemática inversa. |
| 185 | `deLado` es verdadero si el comando es de lado: \|vy\| ≥ 20 mm/s y \|vy\| ≥ \|vx\|. |
| 187–188 | Busca el objetivo más grande, sin signo. |
| 189 | Si el más grande pasa de 6 rad/s, multiplica los cuatro objetivos por 6 / el más grande. |

```
ω1 = (vx − vy − K·ωz) / r      rueda 0: delantera izquierda
ω2 = (vx + vy + K·ωz) / r      rueda 1: delantera derecha
ω3 = (vx + vy − K·ωz) / r      rueda 2: trasera izquierda
ω4 = (vx − vy + K·ωz) / r      rueda 3: trasera derecha
con r = 0,030 m y K = 0,180 m
```

| Comando | ω1 | ω2 | ω3 | ω4 | Qué pasa |
|---|---|---|---|---|---|
| `100,0,0` (adelante) | +3,33 | +3,33 | +3,33 | +3,33 | Las cuatro ruedas giran igual. |
| `0,100,0` (de lado, a la izquierda) | −3,33 | +3,33 | +3,33 | −3,33 | Las ruedas de una diagonal giran al revés de las otras. |
| `0,0,30` (giro a la izquierda) | −3,14 | +3,14 | −3,14 | +3,14 | Las ruedas izquierdas van atrás y las derechas adelante. |

Cálculo del giro: 30 °/s = 0,524 rad/s. K · ωz = 0,180 · 0,524 = 0,094 m/s. ω2 = 0,094 / 0,030 = 3,14 rad/s.

`Locomocion_Final/Locomocion_Final.ino`, líneas 192–196:
```cpp
 192  void cinematicaDirecta() {
 193    vxEst = RADIO / 4.0f * (w[0] + w[1] + w[2] + w[3]);
 194    vyEst = RADIO / 4.0f * (-w[0] + w[1] + w[2] - w[3]);
 195    wzEst = RADIO / (4.0f * K_GEOMETRICO) * (-w[0] + w[1] - w[2] + w[3]);
 196  }
```

| Línea | Qué hace |
|---|---|
| 193 | vx = r/4 · (ω1 + ω2 + ω3 + ω4). |
| 194 | vy = r/4 · (−ω1 + ω2 + ω3 − ω4). |
| 195 | ωz = r/(4K) · (−ω1 + ω2 − ω3 + ω4). |

La cinemática directa hace el camino contrario: con las cuatro ω medidas, calcula la velocidad del robot. La Teensy manda ese resultado a la Pi en la telemetría 2. La Pi usa esa velocidad en la estima (capítulo 1).

Ejemplo: las cuatro ruedas a 3,33 rad/s. vx = 0,030/4 · 13,33 = 0,100 m/s.

### 2.4.6 Paso 3: el PWM de cada rueda, `controlar()`

**Idea general.** Esta función decide el PWM de una rueda. Tiene cuatro partes:

1. **Arranque y paro.** Si el objetivo es cero, el motor queda libre. Si la rueda cambia de sentido, la Teensy espera a que la rueda esté quieta.
2. **Rampa.** La referencia se acerca al objetivo poco a poco, 0,2 rad/s en cada periodo. Así la rueda no recibe un salto.
3. **Despegue.** Una rueda quieta necesita más PWM para empezar a girar que una rueda en movimiento. Por eso el PWM sube poco a poco hasta que la rueda gira.
4. **Prealimentación más PI.** Con la rueda en movimiento, la prealimentación da el PWM de la recta medida. El PI corrige el error que queda.

`Locomocion_Final/Locomocion_Final.ino`, líneas 199–215:
```cpp
 199  int controlar(int i, float dt) {
 200    if (fabsf(objetivo[i]) < W_OBJ_MIN) {                // paro: motor libre
 201      integral[i] = ref[i] = uDesp[i] = 0; dir[i] = 0; despegue[i] = false;
 202      return 0;
 203    }
 204    const int deseado = objetivo[i] > 0 ? 1 : -1;
 205    if (dir[i] != deseado) {                             // arranque o inversion
 206      integral[i] = ref[i] = uDesp[i] = 0;
 207      if (quietas[i] < 3) return 0;                      // esperar 3 periodos en reposo
 208      dir[i] = deseado; despegue[i] = true;
 209    }
 210    // 5 oct: si la rueda quedo quieta con referencia (falso despegue o se trabo), volver a despegue
 211    // (sigue desde el PWM que tenia, no desde la tabla)
 212    if (!despegue[i] && quietas[i] >= 3) { despegue[i] = true; uDesp[i] = abs(pwm[i]); }
 213    // Rampa de referencia.
 214    const float paso = ACEL_REF * dt;
 215    ref[i] += constrain(objetivo[i] - ref[i], -paso, paso);
```

| Línea | Qué hace |
|---|---|
| 200–203 | Si el objetivo es casi cero, borra el estado de la rueda y devuelve 0: motor libre. |
| 204 | `deseado`: +1 si la rueda va adelante, −1 si va atrás. |
| 205–206 | Si el sentido cambió (o la rueda arranca), borra la integral y la referencia. |
| 207 | Si la rueda no lleva 3 periodos quieta, devuelve 0 y espera. |
| 208 | Guarda el sentido nuevo y empieza el despegue. |
| 212 | Si la rueda está quieta con una referencia (trabada), vuelve al despegue desde el PWM que tenía. |
| 214–215 | Rampa: la referencia cambia como máximo 4 rad/s² · 0,05 s = 0,2 rad/s en cada periodo. |

`Locomocion_Final/Locomocion_Final.ino`, líneas 217–239:
```cpp
 217    const int s = deseado > 0 ? 0 : 1;
 218    const float magRef = fmaxf(deseado * ref[i], 0.0f);
 219    const float uff = FF_U0[i][s] + FF_PISO[i] + FF_M[i][s] * magRef   // prealimentacion (26 nov: + piso)
 220                      + (deLado ? FF_LADO : 0.0f);                     // 30 nov: de lado
 221    const float e = deseado * (ref[i] - w[i]);           // error de magnitud
 222    float u;
 223    if (despegue[i]) {
 224      // Rueda aun detenida: el PWM sube desde uff a TASA_DESPEGUE, sin integrar.
 225      uDesp[i] = (uDesp[i] <= 0.0f) ? uff : fmaxf(uff, uDesp[i] + TASA_DESPEGUE * dt);
 226      u = fminf(uDesp[i], PWM_MAX);
 227      // 5 oct: era > W_QUIETA; una vibracion de 0.56 rad/s lo sacaba del despegue sin girar
 228      if (deseado * w[i] > 2 * W_QUIETA) {               // despego: pasa al PI sin salto
 229        despegue[i] = false;
 230        integral[i] = FACTOR_TRASPASO * (u - uff) - KP[i] * e;
 231      }
 232    } else {
 233      const float v = uff + KP[i] * e + integral[i];     // prealimentacion + PI
 234      u = constrain(v, 0.0f, PWM_MAX);                   // nunca invierte para frenar
 235      if (deLado) u = fmaxf(u, PISO_LADO);               // 30 nov: que no se pare (va con el anti-windup)
 236      integral[i] += dt * (KI[i] * e + KAW * (u - v));   // Euler + back-calculation
 237    }
 238    return deseado * (int)lroundf(u);
 239  }
```

| Línea | Qué hace |
|---|---|
| 217 | `s` es el sentido: 0 adelante, 1 atrás. Cada sentido tiene su propia recta. |
| 218 | `magRef`: el tamaño de la referencia, sin signo. |
| 219–220 | La prealimentación: U0 + piso + M · \|ref\|. De lado suma `FF_LADO`. |
| 221 | El error, en el sentido de la rueda: referencia menos ω medida. |
| 223–226 | Despegue: el PWM empieza en `uff` y sube 200 PWM/s (10 en cada periodo). El PI no funciona en esta fase. |
| 228 | Si la rueda ya gira a más de 1 rad/s en el sentido correcto, termina el despegue. |
| 229–230 | Pasa al PI. La integral arranca con el 30 % del PWM extra del despegue (`FACTOR_TRASPASO`, línea 63). |
| 233 | `v`: prealimentación + parte proporcional + integral. |
| 234 | `u`: `v` limitado entre 0 y `PWM_MAX`. El PWM nunca cambia de sentido para frenar. |
| 235 | De lado, el PWM no baja de 270 (`PISO_LADO`). Con menos PWM, las ruedas de lado se paraban. |
| 236 | Actualiza la integral con Euler: KI · e más la corrección del anti-windup KAW · (u − v). |
| 238 | Devuelve el PWM con el signo del sentido. |

Las fórmulas de las líneas 219–236:

```
uff = U0 + PISO + M · |ref|          (+ FF_LADO si va de lado)
e   = ref − ω                         (en el sentido de la rueda)
v   = uff + KP · e + I
u   = v limitado entre 0 y 364        (de lado: u ≥ 270)
I   = I + dt · (KI · e + KAW · (u − v))
```

**Ejemplo sin saturación.** Rueda 0, adelante, ref = 3,33 rad/s, ω medida = 3,00 rad/s, I = 0:

```
uff = 116,6 + 43 + 9,80 · 3,33 = 192,2
e   = 3,33 − 3,00 = 0,33 rad/s
v   = 192,2 + 5,07 · 0,33 + 0 = 193,9      u = 193,9      en el pin: 193,9 · 0,7 = 136
I   = 0 + 0,05 · (18,6 · 0,33 + 3,33 · 0) = 0,31
```

La rueda va lenta: el error es positivo, el PWM sube un poco y la integral crece.

**Ejemplo con saturación.** Si v = 400, entonces u = 364 (el límite). u − v = −36. La corrección KAW · (u − v) = −120 baja la integral. Sin esta corrección, la integral crece mientras el PWM está saturado. Después, la rueda se pasa de velocidad hasta que la integral baja.

**De dónde salen `KP` y `KI` (método lambda).** Cada rueda se modela como un sistema de primer orden: ganancia K (rad/s por unidad de PWM) y constante de tiempo τ. Con λ = 0,30 s:

```
KP = τ / (K · λ)        KI = 1 / (K · λ)        KAW = 1 / λ
```

Ejemplo, rueda 0: KI = 18,6 da K · λ = 0,054. KP = 5,07 da τ = KP / KI = 0,27 s.

### 2.4.7 Escribir al motor: `motor()`

**Idea general.** El driver L298N mueve cada motor con tres pines. EN recibe el PWM: más PWM, más velocidad. IN1 e IN2 dan el sentido.

Antes de cambiar el sentido, la Teensy apaga EN. Después cambia IN1 e IN2, y al final escribe el PWM. Así el puente H no tiene un cambio brusco con corriente.

`Locomocion_Final/Locomocion_Final.ino`, líneas 131–145:
```cpp
 131  void motor(int i, int valor) {
 132    valor = constrain(valor, -(int)PWM_MAX, (int)PWM_MAX);   // 28 nov: era +-255
 133    const int c = CANAL_MOTOR[i], electrico = valor * SIGNO_MOTOR[i];
 134    if (valor == 0) {
 135      analogWrite(EN[c], 0); digitalWrite(IN1[c], LOW); digitalWrite(IN2[c], LOW);
 136    } else {
 137      if (pwm[i] == 0 || (valor > 0) != (pwm[i] > 0)) {
 138        analogWrite(EN[c], 0);
 139        digitalWrite(IN1[c], electrico > 0 ? HIGH : LOW);
 140        digitalWrite(IN2[c], electrico < 0 ? HIGH : LOW);
 141      }
 142      analogWrite(EN[c], min(255, (int)lroundf(abs(valor) * ESCALA_PWM)));   // 28 nov: escala de la bateria 2S
 143    }
 144    pwm[i] = valor;
 145  }
```

| Línea | Qué hace |
|---|---|
| 132 | Limita el valor entre −364 y 364. |
| 133 | Busca el canal eléctrico de la rueda y corrige el signo del cableado. |
| 134–135 | Si el valor es 0: EN = 0 e IN1 = IN2 = bajo. El motor queda libre. |
| 137–141 | Si el motor arranca o cambia de sentido: apaga EN y después fija IN1 e IN2. |
| 142 | Escribe el PWM en EN, multiplicado por 0,7 (batería 2S). Nunca pasa de 255. |
| 144 | Guarda el valor escrito. |

### 2.4.8 Protecciones

**Idea general.** Las protecciones detectan problemas de hardware y paran el robot. Un motor o un encoder desconectado es peligroso: el PI sube el PWM sin fin, porque el encoder no muestra movimiento.

`Locomocion_Final/Locomocion_Final.ino`, líneas 243–253:
```cpp
 243  bool revisarProtecciones(const long dc[4]) {
 244    for (int i = 0; i < 4; ++i) {
 245      const long d = dc[GRUPO_ENCODER[i]];
 246      sinPulsos[i] = (abs(pwm[i]) >= PWM_ALTO && labs(d) < 2) ? sinPulsos[i] + 1 : 0;
 247      if (sinPulsos[i] > PERIODOS_SIN_PULSOS) { avisarFalla("PWM_ALTO_SIN_ENCODER", i); return false; }
 248      sentidoMal[i] = (abs(pwm[i]) > PWM_SENTIDO && w[i] * (pwm[i] > 0 ? 1 : -1) < -W_QUIETA)
 249                      ? sentidoMal[i] + 1 : 0;
 250      if (sentidoMal[i] > PERIODOS_SENTIDO) { avisarFalla("SENTIDO_ENCODER", i); return false; }
 251    }
 252    return true;
 253  }
```

| Línea | Qué hace |
|---|---|
| 246–247 | Si el PWM es alto (≥ 327) y el encoder casi no cuenta durante más de 15 periodos (0,75 s), manda `FALLA,PWM_ALTO_SIN_ENCODER`. |
| 248–250 | Si la rueda gira al revés del PWM durante más de 4 periodos (0,2 s), manda `FALLA,SENTIDO_ENCODER`. |
| 252 | Si no hay problemas, devuelve verdadero: el control puede escribir el PWM. |

Una falla para el robot igual que el botón (`pararPorFalla`, línea 425 del `.h`). Para seguir, alguien tiene que apretar el botón.

### 2.4.9 Botón e IR

**Idea general.** El botón y los IR usan interrupciones. Una interrupción funciona aunque `loop()` esté ocupado. Por eso el freno llega en el momento.

Un botón real rebota: un solo apretón da varios cambios en pocos milisegundos. Un IR también puede dar un pulso falso, por ejemplo con el ruido del arranque de los motores.

Por eso la ISR solo anota el cambio. Un temporizador revisa cada 1 ms si la señal sigue igual. El botón cuenta después de 30 ms estables. Un IR frena después de 20 ms activo.

El botón funciona como interruptor: con el robot habilitado, lo para; con el robot parado, lo habilita. Si un IR todavía ve un obstáculo, el botón no habilita.

`Locomocion_Final/LocomocionInterrupts.h`, líneas 163–183:
```cpp
 163  inline void isrBoton() {
 164    GuardiaIRQ guardia;
 165    botonCandidato = digitalRead(PIN_BOTON) == NIVEL_BOTON_PRESIONADO;
 166    ultimoCambioBotonMs = millis();
 167  }
 168  // 27 oct: el flanco solo marca cuando se activo; frena el timer si sigue activo IR_CONFIRMA_MS (como el boton).
 169  inline void marcarIR(uint8_t i) {
 170    if (POLARIDAD_IR_CONFIRMADA && !irCandidato[i] &&
 171        digitalRead(PIN_IR[i]) == NIVEL_IR_DETECTADO[i]) {
 172      irCandidato[i] = true;
 173      inicioIRActivoMs[i] = millis();
 174    }
 175  }
 176  inline void isrIR1() {
 177    GuardiaIRQ guardia;
 178    marcarIR(0);
 179  }
 180  inline void isrIR2() {
 181    GuardiaIRQ guardia;
 182    marcarIR(1);
 183  }
```

| Línea | Qué hace |
|---|---|
| 163–167 | ISR del botón: anota si el botón está apretado y la hora del cambio. No hace nada más. |
| 169–175 | Si el IR se activó, anota la hora de inicio (`irCandidato`). |
| 176–183 | ISR de cada IR: llama a `marcarIR()`. |

`Locomocion_Final/LocomocionInterrupts.h`, líneas 213–241:
```cpp
 213  inline void isrTick() {
 214    GuardiaIRQ guardia;
 215    const uint32_t ahora = millis();
 216    const uint8_t activos = mascaraIR();
 217    // 27 oct: un IR frena solo si lleva IR_CONFIRMA_MS activo, sin soltarse en ninguna lectura.
 218    uint8_t confirmados = 0;
 219    for (uint8_t i = 0; i < 2; ++i) {
 220      if (!(activos & (1u << i))) irCandidato[i] = false;
 221      else if (!irCandidato[i]) { irCandidato[i] = true; inicioIRActivoMs[i] = ahora; } // sin flanco
 222      if (irCandidato[i] && uint32_t(ahora - inicioIRActivoMs[i]) >= IR_CONFIRMA_MS)
 223        confirmados |= uint8_t(1u << i);
 224    }
 225    if (confirmados) {
 226      pararPorIR(confirmados); // Tambien detecta un nivel activo que ya estaba presente.
 227    } else if (activos) {
 228      esperandoIRLibre = false; // Todavia no frena, pero tampoco esta libre para rearmar.
 229      irLibreEstable = false;
 230    } else if (POLARIDAD_IR_CONFIRMADA) {
 231      if (!esperandoIRLibre) {
 232        esperandoIRLibre = true;
 233        inicioIRLibreMs = ahora;
 234      }
 235      irLibreEstable = uint32_t(ahora - inicioIRLibreMs) >= IR_LIBRE_ESTABLE_MS;
 236    }
 237    if (botonCandidato != botonEstable &&
 238        uint32_t(ahora - ultimoCambioBotonMs) >= ANTIRREBOTE_BOTON_MS) {
 239      botonEstable = botonCandidato;
 240      if (botonEstable) procesarPulsacion(); // Una accion por pulsacion estable.
 241    }
```

| Línea | Qué hace |
|---|---|
| 213 | El temporizador ejecuta `isrTick()` cada 1 ms (`TICK_US`, línea 41). |
| 216 | Lee los dos IR. |
| 218–224 | Un IR queda confirmado si lleva 20 ms activo sin soltarse (`IR_CONFIRMA_MS`, línea 39). |
| 225–226 | Si un IR está confirmado, para el robot. |
| 230–235 | Si los dos IR están libres durante 100 ms, el robot puede volver a arrancar. |
| 237–241 | Si el botón está estable 30 ms, procesa la pulsación. |

`Locomocion_Final/LocomocionInterrupts.h`, líneas 185–209:
```cpp
 185  inline void procesarPulsacion() {
 186    if (!POLARIDAD_IR_CONFIRMADA || estado == Estado::ERROR_TIMER) {
 187      eventos |= ARRANQUE_BLOQUEADO;
 188      return;
 189    }
 190    const uint8_t activos = mascaraIR();
 191    if (activos) {
 192      pararPorIR(activos);
 193      eventos |= ARRANQUE_BLOQUEADO;
 194      return;
 195    }
 196    if (estado == Estado::HABILITADO) {
 197      permisoMotores = false;
 198      estado = Estado::DETENIDO_BOTON;
 199      frenarMotores();
 200      eventos |= PARADA_BOTON | CAMBIO_ESTADO;
 201    } else if (estado == Estado::DETENIDO_IR && !irLibreEstable) {
 202      eventos |= ARRANQUE_BLOQUEADO;
 203    } else {
 204      irEnclavados = 0;
 205      permisoMotores = true; // Permiso logico para el controlador futuro.
 206      estado = Estado::HABILITADO;
 207      eventos |= CAMBIO_ESTADO;
 208    }
 209  }
```

| Línea | Qué hace |
|---|---|
| 190–195 | Si un IR ve un obstáculo, no arranca: manda `ARRANQUE,BLOQUEADO`. |
| 196–200 | Si el robot está habilitado, lo para: quita el permiso y frena los motores. |
| 201–202 | Si el robot se paró por un IR y el IR no está libre todavía, no arranca. |
| 203–208 | En los otros casos, habilita el robot: da el permiso a los motores. |

`Locomocion_Final/LocomocionInterrupts.h`, líneas 147–160:
```cpp
 147  inline void pararPorIR(uint8_t m) {
 148    if (m == 0) return;
 149    const bool cambio = estado != Estado::DETENIDO_IR;
 150    const uint8_t nuevos = m & ~irEnclavados;
 151    permisoMotores = false;
 152    irEnclavados |= m;
 153    estado = Estado::DETENIDO_IR;
 154    irLibreEstable = false;
 155    esperandoIRLibre = false;
 156    if (cambio || nuevos) {
 157      frenarMotores();
 158      eventos |= m | CAMBIO_ESTADO;
 159    }
 160  }
```

| Línea | Qué hace |
|---|---|
| 151 | Quita el permiso a los motores. |
| 153 | El estado pasa a `DETENIDO_IR`. |
| 156–159 | Frena los motores y anota el evento. Después, `loop()` manda `INTERRUMPIDO,IR`. |

- Frenar (`frenarMotores()`, líneas 133–144) es distinto de dejar libre. Frenar pone EN alto con IN1 = IN2 = bajo: el L298N frena el motor.
- Cuando la Teensy se para, la Pi pasa a ESPERA. Después del botón, la Pi sigue donde iba (capítulo 5).

### 2.4.10 Puerto serie: comandos, avisos y telemetría

**Idea general.** La Teensy recibe líneas de texto por `Serial1` (pines 0 y 1), desde la IdeaBoard. Cada línea es una consulta o un comando.

La Teensy junta los caracteres hasta el fin de línea. Después revisa la línea completa. Si el formato está mal, contesta `ERR` y no cambia la velocidad.

Para contestar, la Teensy no espera. Si el puerto está ocupado, deja el mensaje para la vuelta siguiente de `loop()`. Así el control nunca se detiene por el puerto serie.

`Locomocion_Final/LocomocionInterrupts.h`, líneas 320–347:
```cpp
 320  inline void procesarLinea(char* linea) {
 321    // Consultas opcionales para pruebas: no modifican las velocidades.
 322    if (strcmp(linea, "IR?") == 0) {
 323      snprintf(respuesta, TX_TAM, "IR,RAW,%d,%d,CONFIRMADA,%u\n",
 324        digitalRead(PIN_IR[0]), digitalRead(PIN_IR[1]),
 325        unsigned(POLARIDAD_IR_CONFIRMADA));
 326    } else if (strcmp(linea, "ESTADO?") == 0) {
 327      describirEstado(respuesta, TX_TAM);
 328    } else if (strcmp(linea, "VERSION?") == 0) {
 329      // 30 nov: para confirmar que programa quedo grabado (cambiar el texto en cada hex nuevo)
 330      snprintf(respuesta, TX_TAM, "VERSION,30nov_lado_b\n");
 331    } else if (strcmp(linea, "t") == 0 || strcmp(linea, "T") == 0) {
 332      // Agregado 5 oct: telemetria 0 nada, 1 ruedas, 2 robot, 3 registro completo.
 333      modoTelemetria = uint8_t((modoTelemetria + 1) % 4);
 334      snprintf(respuesta, TX_TAM, "TELEMETRIA,%u\n", unsigned(modoTelemetria));
 335    } else {
 336      Velocidades nuevo;
 337      if (!interpretarVelocidades(linea, nuevo)) {
 338        snprintf(respuesta, TX_TAM, "ERR,FORMATO\n");
 339        return;
 340      }
 341      {
 342        GuardiaIRQ guardia;
 343        velocidades = nuevo; // Se guardan tambien estando detenido.
 344      }
 345      snprintf(respuesta, TX_TAM, "ACK,%ld,%ld,%ld\n",
 346        long(nuevo.vx_mm_s), long(nuevo.vy_mm_s), long(nuevo.omega_grados_s));
 347    }
```

| Línea | Qué hace |
|---|---|
| 322–325 | `IR?`: contesta las lecturas de los dos IR. |
| 326–327 | `ESTADO?`: contesta el estado, por ejemplo `ESTADO,HABILITADO`. |
| 328–330 | `VERSION?`: contesta `VERSION,30nov_lado_b`. Sirve para confirmar el programa grabado. |
| 331–334 | `t`: pasa al modo de telemetría siguiente (0 → 1 → 2 → 3 → 0) y contesta el modo. |
| 336–339 | Otra línea: la lee como `vx,vy,w`. Si el formato está mal, contesta `ERR,FORMATO`. |
| 341–344 | Guarda el comando nuevo con las interrupciones bloqueadas. |
| 345–346 | Contesta `ACK,vx,vy,w`. La Pi no usa esta respuesta. |

`Locomocion_Final/LocomocionInterrupts.h`, líneas 275–280:
```cpp
 275  v.vx_mm_s = x;
 276  v.vy_mm_s = y;
 277  v.omega_grados_s = w;
 278  v.vx_m_s = float(x) * 0.001f;
 279  v.vy_m_s = float(y) * 0.001f;
 280  v.omega_rad_s = float(w) * (3.14159265358979323846f / 180.0f);
```

| Línea | Qué hace |
|---|---|
| 275–277 | Guarda el comando como llegó: mm/s y grados/s. |
| 278–280 | Pasa el comando a m/s y rad/s para la cinemática. |

`Locomocion_Final/Locomocion_Final.ino`, líneas 277–281:
```cpp
 277  } else {
 278    const Locomocion::Velocidades c = Locomocion::comando();
 279    n = snprintf(buf, sizeof(buf), "vx:%ld vx_est:%.0f vy:%ld vy_est:%.0f w:%ld w_est:%.0f\n",
 280                 long(c.vx_mm_s), vxEst * 1000.0f, long(c.vy_mm_s), vyEst * 1000.0f,
 281                 long(c.omega_grados_s), wzEst * 180.0f / 3.14159265f);
```

| Línea | Qué hace |
|---|---|
| 278 | Lee el comando actual. |
| 279–281 | Escribe la telemetría 2: el comando y la velocidad medida del robot, en mm/s y grados/s. |

- La Teensy manda los avisos en este orden: IR, botón, estado, arranque bloqueado y respuestas (`actualizarUSB()`, líneas 406–416 del `.h`).
- La Teensy manda la telemetría al final de cada periodo: una línea cada 50 ms.

## 2.5 Procedimiento: cómo explicar el capítulo 2

1. Muestre el diagrama de la sección 2.3.
2. Diga: «La Teensy recibe `vx,vy,w` y controla cada rueda con prealimentación más un PI».
3. Abra `Locomocion_Final.ino` en la línea 336 (`loop`).
4. Diga: «Cada 50 ms ejecuta un periodo con tres pasos».
5. Abra la línea 288. Señale las líneas 295, 296 y 306.
6. Abra la línea 173. Diga: «ω sale de las cuentas del encoder en el periodo».
7. Abra la línea 181. Diga: «Esta es la cinemática inversa del mecanum».
8. Muestre la tabla de los tres comandos de la sección 2.4.5.
9. Abra la línea 219. Diga: «La prealimentación da casi todo el PWM, con una recta medida».
10. Abra la línea 233. Diga: «El PI corrige el error que queda».
11. Abra la línea 236. Diga: «Si el PWM se satura, el anti-windup descarga la integral».

> **PRECAUCIÓN:** No diga que el PI es un PID. El programa no tiene parte derivativa.

12. Abra `LocomocionInterrupts.h` en la línea 185.
13. Diga: «El botón y los IR usan interrupciones, con antirrebote por temporizador».

## 2.6 Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué prealimentación y no solo un PI? | Cada motor necesita de 100 a 130 de PWM solo para empezar a girar (`FF_U0`). Con solo el PI, la integral tardaba en llegar ahí y la rueda iba a saltos. |
| ¿Cómo se sintonizó el PI? | Con el método lambda y el modelo de primer orden de cada rueda (K y τ medidos). λ = 0,30 s. En el piso, τ ≈ 0,25 s (líneas 66–70). |
| ¿Para qué sirve el anti-windup? | Cuando el PWM se satura, la integral crece sin fin. Después, la rueda se pasa de velocidad. El back-calculation descarga la integral con KAW · (u − v). |
| ¿Por qué un periodo de 50 ms? | Con 900 cuentas por vuelta, una cuenta en 50 ms vale 0,14 rad/s. Con un periodo menor, la medida de ω tiene menos resolución. Además, 50 ms es 5 veces menor que τ. |
| ¿Qué pasa si un encoder se desconecta? | El PWM sube y el encoder no cuenta. Después de 0,75 s, la Teensy para con `FALLA,PWM_ALTO_SIN_ENCODER` (líneas 243–253). |
| ¿Por qué interrupciones para el botón y los IR? | Una interrupción funciona aunque `loop()` esté ocupado. El freno llega en el momento. |
| ¿Por qué el robot de lado necesita más PWM? | De lado giran todos los rodillos y hay más fricción. Por eso hay `FF_LADO` y `PISO_LADO` (líneas 83–90). |
| ¿Cómo funciona con la batería 2S? | El control se hizo con 5 V. Con ~8 V, la Teensy escribe al pin el 70 % del PWM (`ESCALA_PWM`, línea 56). |
