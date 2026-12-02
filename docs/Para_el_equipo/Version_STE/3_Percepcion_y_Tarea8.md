# 3. Percepción: la IdeaBoard, DEAMBULAR y MIEDO

**Capítulo 3 del documento MT9005-PF-MC · Revisión 1 · 1 dic 2026**
Archivos de código: `Percepcion/Percepcion.ino` (md5 `69de6f04`, IdeaBoard) y `Navegacion/comportamientos.py` (md5 `dc873cae`, Pi). Las transiciones de MIEDO están en `Navegacion/navegacion.py` (md5 `75e5f5e7`).

> **NOTA:** La primera parte (3.4) es C++ de la IdeaBoard. Los términos de C++ están en la sección 2.2.1. La segunda parte (3.5) es Python de la Pi.

## 3.1 Objetivo

Después de este capítulo, usted puede explicar:

- cómo la IdeaBoard barre los sensores y arma la matriz de distancias;
- cómo la IdeaBoard junta las lecturas de varios sensores en un ángulo;
- cómo la Pi calcula los estímulos desde la matriz;
- cómo funcionan DEAMBULAR (Braitenberg 3b) y MIEDO (Braitenberg 2a).

## 3.2 Términos de este capítulo

| Término | Significado en este manual |
|---|---|
| IdeaBoard | La placa ESP32 de la percepción. |
| Servo | Un motor pequeño que gira a un ángulo fijo. El robot tiene tres: uno para cada sensor. |
| Barrido | El movimiento de los servos de −45° a +45° y de vuelta. Los tres servos se mueven juntos. |
| Pasada | Un barrido en un solo sentido: de un extremo al otro. Dura 0,72 s. |
| Ciclo de la IdeaBoard | Una repetición del bucle de la IdeaBoard. Dura 40 ms. En cada ciclo, el servo avanza 5° y la IdeaBoard lee los sensores. |
| Sharp | Un sensor infrarrojo de distancia. Da un voltaje: más voltaje, más cerca. El robot tiene dos, en las esquinas delanteras. |
| ToF | Un sensor láser de distancia (VL53L1X). Mide el tiempo de vuelo de la luz. Está al frente. |
| I2C | El bus de comunicación del ToF (pines 21 y 22). |
| ADC | El conversor analógico-digital. Lee el voltaje del Sharp en milivoltios (mV). |
| Ángulo de la matriz | El ángulo de cada casilla: 0° = derecha, 90° = frente, 180° = izquierda. Hay una casilla cada 5°: 37 casillas. |
| Lectura | Una distancia que un sensor midió, con el ángulo del servo en ese momento. |
| Punto | La posición del obstáculo de una lectura, medida desde el centro del robot. |
| Unificar | Juntar en una sola distancia todas las lecturas que caen en la misma casilla. |
| σ (sigma) | La desviación estándar de un sensor: cuánto varía la medida. Sale de la Tarea 6. |
| Peso | 1/σ². Un sensor con menos variación tiene más peso. |
| 999 | El valor de una casilla sin lecturas: libre. |
| Estímulo (`s`) | Un número de 0 a 1 para cada lado: 0 = nada cerca, 1 = un obstáculo a 50 cm o menos. |
| Franja del camino | La zona de ±18 cm a cada lado del eje del robot, hacia adelante. Es el ancho del robot más un margen. |
| Distancia al frente (`distFrente`) | La distancia libre hacia adelante, dentro de la franja del camino. |
| Vehículo de Braitenberg | Un robot simple: cada sensor está conectado a un motor. La conexión decide el comportamiento. |
| Cruzado | El sensor de un lado controla el motor del otro lado. |
| Inhibitorio | Más estímulo da menos velocidad. |
| Histéresis | Dos umbrales distintos para entrar y para salir de un estado. Así el robot no cambia de estado a cada rato. |

## 3.3 Descripción general

**Idea general.** Un sensor fijo ve solo una línea hacia adelante. Para ver más, cada sensor está sobre un servo que gira ±45°. Así los tres sensores cubren de la derecha a la izquierda del robot.

Cada 40 ms, los servos avanzan 5° y la IdeaBoard lee los tres sensores. Cada lectura es una distancia desde la cara del sensor. La IdeaBoard pasa cada lectura al centro del robot y la guarda en la casilla de su ángulo.

Varias lecturas pueden caer en la misma casilla. Por ejemplo, el ToF y un Sharp ven el mismo obstáculo. La IdeaBoard junta esas lecturas con un promedio con pesos.

Al final de cada pasada (0,72 s), la matriz queda completa. La IdeaBoard la manda a la Pi y empieza una matriz nueva.

En la Pi, la matriz tiene 37 números. La Pi los resume en pocos valores: el estímulo de cada lado y la distancia libre al frente. Con esos valores funcionan DEAMBULAR y MIEDO, los comportamientos de la Tarea 8.

Qué ve cada sensor en la matriz:

```
                 90° (frente)
       135°        ▲        45°
          ╲   ToF: 45°–135°  ╱
           ╲       │       ╱
Sharp 2:    ╲      │      ╱    Sharp 1:
135°–180°    ╲     │     ╱     0°–45°
180° ◄──────────── robot ────────────► 0°
(izquierda)                     (derecha)
```

| Sensor | Dónde está | Rango que usa | Casillas de la matriz |
|---|---|---|---|
| ToF | Al frente, en el centro | 4 cm a 300 cm | 45°–135° (el frente) |
| Sharp 1 | Esquina delantera derecha | 10 cm a 35 cm | 0°–45° |
| Sharp 2 | Esquina delantera izquierda | 10 cm a 35 cm | 135°–180° |

## 3.4 La IdeaBoard: `Percepcion.ino`

### 3.4.1 El bucle de 40 ms y el barrido

**Idea general.** `loop()` tiene dos partes. La primera parte se ejecuta en cada vuelta: lee las tres entradas de texto y revisa el ToF. La segunda parte se ejecuta cada 40 ms: lee los sensores y mueve los servos 5°.

Cuando los servos llegan a un extremo (−45° o +45°), la pasada termina. La IdeaBoard cierra la matriz, la manda y cambia el sentido del barrido.

`Percepcion/Percepcion.ino`, líneas 146–171:
```cpp
 146  void loop() {
 147    leerEntrada(Serial, lineaUSB, false);
 148    leerEntrada(SerialBT, lineaBT, false);
 149    leerEntrada(Serial2, lineaTeensy, true);
 150    revisarBluetooth();
 151    revisarToF();
 152
 153    // ---- bucle temporizado de 40 ms ----
 154    unsigned long ahora = millis();
 155    if (ahora - tAnterior < T_MS) return;
 156    tAnterior += T_MS;
 157
 158    ciclo++;
 159    if (ciclo % CICLOS_LECTURA == 0) tomarLecturas(ahora);
 160    if (modoCentro) return;              // servos quietos: se lee, pero no se barre ni se renueva la matriz
 161
 162    bool extremo = (sentido > 0 && s >= BARRIDO) || (sentido < 0 && s <= -BARRIDO);
 163    if (extremo) {
 164      cerrarPasada(ahora);               // termino la pasada: queda lista la matriz nueva
 165      if (verMatriz) enviarMatriz();
 166      actualizarComportamiento();        // 9 nov: Tarea 8, decide y manda vx,0,w a la Teensy (si #auto esta prendido)
 167      sentido = -sentido;
 168    }
 169    s += sentido * PASO;
 170    moverServos(s);
 171  }
```

| Línea | Qué hace |
|---|---|
| 147–149 | Lee las tres entradas: USB (la Pi), Bluetooth y la Teensy (sección 3.4.6). |
| 150–151 | Revisa el Bluetooth y el ToF. |
| 154–156 | Si no pasaron 40 ms, sale. Si pasaron, suma 40 ms a la hora del último ciclo. |
| 159 | Lee los sensores (sección 3.4.2). |
| 160 | Con `#centro`, los servos quedan quietos. La presentación no usa `#centro`. |
| 162 | `extremo` es verdadero si los servos llegaron a +45° o a −45°. |
| 164 | Cierra la pasada: la matriz nueva queda lista (sección 3.4.5). |
| 165 | Si la Pi pidió la matriz (`#matriz`), la manda. |
| 166 | Comportamiento de la Tarea 8 en la IdeaBoard (`#auto`). La presentación no lo usa: la Pi decide. |
| 167 | Cambia el sentido del barrido. |
| 169–170 | Mueve los tres servos 5° en el sentido actual. |

- Un ciclo dura 40 ms: es el doble del periodo del servo (50 Hz = 20 ms). El Sharp da una medida cada 38,3 ms (líneas 49–52).
- Una pasada tiene 90° / 5° = 18 ciclos: 18 × 40 ms = 0,72 s.

### 3.4.2 Leer los sensores: `tomarLecturas()`

**Idea general.** En cada ciclo, la IdeaBoard lee los dos Sharp y, si hay un dato nuevo, el ToF.

El Sharp da un voltaje. Una curva medida pasa el voltaje a centímetros: L = A / (V − B) − K. El Sharp a veces da un pico falso de una sola lectura. Por eso la IdeaBoard usa la menor de las dos últimas lecturas.

El ToF mide solo, cada 40 ms, y avisa cuando tiene un dato. La IdeaBoard usa el dato solo si es nuevo y válido.

La medida llega con un retraso de ~31 ms. En ese tiempo, el servo avanzó unos 4°. Por eso la IdeaBoard guarda cada lectura con el ángulo de 4° antes.

`Percepcion/Percepcion.ino`, líneas 188–214:
```cpp
 188  void tomarLecturas(unsigned long t) {
 189    // 8 nov: la medicion llega con retraso, asi que se guarda con el angulo donde se midio de verdad
 190    // (sin esto la matriz alternaba ~8 cm entre pasadas, segun el sentido del barrido)
 191    float sLectura = modoCentro ? s : s - sentido * RETRASO_GRADOS;
 192
 193    int mv[2];
 194    for (int k = 0; k < 2; k++) {
 195      mv[k] = leerSharp(PIN_SHARP[k]);
 196      // 8 nov: los picos del Sharp suben el voltaje y duran una sola lectura (13-15 % de las lecturas):
 197      // se usa la menor de dos lecturas seguidas
 198      int mvFiltrado = min(mv[k], mvAnterior[k]);
 199      mvAnterior[k] = mv[k];
 200      float v = mvFiltrado / 1000.0;
 201      if (v > SHARP_B[k]) {
 202        float cm = SHARP_A[k] / (v - SHARP_B[k]) - SHARP_K[k];
 203        if (cm >= SHARP_MIN_CM && cm <= SHARP_MAX_CM[k]) agregarPunto(k + 1, anguloSensor(k + 1, sLectura), cm * 10);
 204      }
 205    }
 206
 207    // el ToF mide solo; se usa el dato si llego uno nuevo desde la lectura anterior
 208    int mm = -1, est = -1;
 209    if (tofNuevo) {
 210      mm = tofMm;
 211      est = tofEstado;
 212      tofNuevo = false;
 213      if (est == 0 && mm >= TOF_MIN_MM && mm <= TOF_MAX_MM) agregarPunto(0, anguloSensor(0, sLectura), mm);
 214    }
```

| Línea | Qué hace |
|---|---|
| 191 | `sLectura`: la posición del servo cuando el sensor midió, 4° antes de la posición actual (`RETRASO_GRADOS`, línea 53). |
| 195 | Lee el Sharp en mV: promedio de 4 lecturas del ADC (`leerSharp()`, líneas 225–229). |
| 198–199 | Usa la menor de la lectura actual y la anterior. Así quita los picos de una sola lectura. |
| 200 | Pasa de mV a V. |
| 201–202 | Calcula la distancia con la curva del Sharp: L = A / (V − B) − K, en cm. |
| 203 | Si la distancia está entre 10 y 35 cm, agrega el punto (sección 3.4.3). La distancia pasa a mm. |
| 209–212 | Si el ToF tiene un dato nuevo, lo toma. |
| 213 | Si el dato es válido (estado 0, entre 40 y 3000 mm), agrega el punto. |

> **NOTA:** `revisarToF()` (líneas 318–344) revisa el ToF en cada vuelta, sin esperar. Si el ToF no contesta por 1 s, la IdeaBoard avisa y lo inicia otra vez cada 3 s. Mientras tanto, sigue con los Sharp.

### 3.4.3 Pasar la lectura al centro del robot: `agregarPunto()`

**Idea general.** Cada sensor está en un servo, y el servo no está en el centro del robot. La lectura es la distancia desde la cara del sensor. La matriz necesita la distancia y el ángulo desde el centro del robot.

Para esto, la IdeaBoard calcula el punto del obstáculo en el marco del robot. Empieza en el eje del servo y suma la distancia en la dirección del sensor. Después pasa ese punto a distancia y ángulo desde el centro.

`Percepcion/Percepcion.ino`, líneas 233–243:
```cpp
 233  void agregarPunto(int i, float phi, float d) {
 234    float r = R_SENSOR[i] + d;                    // del eje del servo al obstaculo
 235    float x = EJE_X[i] + r * cos(radians(phi));
 236    float y = EJE_Y[i] + r * sin(radians(phi));
 237    float rho = sqrt(x * x + y * y) / 10;         // distancia desde el centro del robot, en cm
 238    float theta = degrees(atan2(y, x)) + 90;      // 7 nov: angulo de 0 a 180 (90 = frente)
 239    if (i > 0 && theta > ANG_SOLO_TOF_MIN && theta < ANG_SOLO_TOF_MAX) return;   // 10 nov: Sharp al frente no cuenta
 240    int k = lround(theta / PASO_MATRIZ);
 241    if (k < 0 || k >= N_ANGULOS) return;
 242    unificar(k, rho, 1 / (SIGMA_CM[i] * SIGMA_CM[i]));
 243  }
```

| Línea | Qué hace |
|---|---|
| 234 | `r`: la distancia del eje del servo al obstáculo. Es la lectura más la distancia del eje a la cara del sensor. |
| 235–236 | `x, y`: el punto del obstáculo. Posición del eje + r en la dirección del sensor (ángulo φ). |
| 237 | `rho`: la distancia del centro del robot al punto, en cm. |
| 238 | `theta`: el ángulo del punto. Suma 90° para que el frente sea 90°. |
| 239 | Si un Sharp ve algo entre 45° y 135° (el frente), no lo usa. El frente es solo del ToF. |
| 240–241 | `k`: la casilla más cercana a `theta`. Si está fuera de la matriz, no lo usa. |
| 242 | Unifica el punto en la casilla `k`, con el peso del sensor: 1/σ² (sección 3.4.4). |

```
r     = R_SENSOR + d
x     = EJE_X + r · cos φ          (x hacia adelante, en mm)
y     = EJE_Y + r · sin φ          (y hacia la izquierda, en mm)
rho   = √(x² + y²) / 10            (cm)
theta = atan2(y, x) + 90°          (0° = derecha, 90° = frente)
k     = redondear(theta / 5)
```

**Ejemplo 1.** El ToF mira al frente (φ = 0°) y mide d = 500 mm. Eje en (90, 0) mm y R_SENSOR = 20 mm (líneas 43–45):

```
r = 20 + 500 = 520 mm      x = 90 + 520 = 610 mm      y = 0
rho = 61 cm      theta = 0° + 90° = 90°      k = 18 (casilla de 90°)
```

**Ejemplo 2.** El Sharp 2 mira a la izquierda (φ = 90°) y mide d = 200 mm. Eje en (80, 95) mm y R_SENSOR = 30 mm:

```
r = 30 + 200 = 230 mm      x = 80 + 0 = 80 mm      y = 95 + 230 = 325 mm
rho = √(80² + 325²) / 10 = 33,5 cm      theta = 76,2° + 90° = 166,2°      k = 33 (casilla de 165°)
```

El sensor midió 20 cm desde su cara. Desde el centro del robot, el obstáculo está a 33,5 cm.

### 3.4.4 Unificar las lecturas: `unificar()`

**Idea general.** En una pasada, varias lecturas pueden caer en la misma casilla. La IdeaBoard las junta con un promedio con pesos. El ToF varía menos que el Sharp, así que su lectura vale más.

El peso es 1/σ². Con σ = 0,5 cm para el ToF y σ = 5 cm para los Sharp, el ToF pesa 100 veces más (línea 79).

Hay una excepción. Si una lectura nueva difiere más de 15 cm del promedio, no se mezcla. Si la lectura nueva está más lejos, no cuenta. Si está más cerca, reemplaza al promedio. Así un obstáculo cercano nunca queda escondido por un promedio.

`Percepcion/Percepcion.ino`, líneas 247–258:
```cpp
 247  void unificar(int k, float d, float w) {
 248    if (sumaW[k] > 0) {
 249      float actual = sumaWD[k] / sumaW[k];
 250      if (d > actual + DIFERENCIA_MAX_CM) return;   // mucho mas lejos: no cuenta
 251      if (d < actual - DIFERENCIA_MAX_CM) {         // mucho mas cerca: se empieza con la nueva
 252        sumaWD[k] = 0;
 253        sumaW[k] = 0;
 254      }
 255    }
 256    sumaWD[k] += w * d;
 257    sumaW[k] += w;
 258  }
```

| Línea | Qué hace |
|---|---|
| 248–249 | Si la casilla ya tiene datos, calcula el promedio actual. |
| 250 | Si la lectura nueva está más de 15 cm más lejos, no la usa. |
| 251–254 | Si la lectura nueva está más de 15 cm más cerca, borra la casilla. La lectura nueva empieza otra vez. |
| 256–257 | Suma peso × distancia y suma el peso. |

```
promedio = Σ(w · d) / Σ(w)        con w = 1/σ²
```

| Caso | Lecturas en la casilla | Resultado |
|---|---|---|
| Parecidas | ToF 60 cm (w = 4), Sharp 62 cm (w = 0,04) | (4 · 60 + 0,04 · 62) / 4,04 = 60,02 cm |
| La nueva, más lejos | Promedio 50 cm, lectura nueva 80 cm | 80 > 50 + 15: no cuenta. Queda 50 cm. |
| La nueva, más cerca | Promedio 80 cm, lectura nueva 50 cm | 50 < 80 − 15: borra y empieza con 50 cm. |

### 3.4.5 Cerrar la pasada y mandar la matriz

**Idea general.** Al final de la pasada, cada casilla tiene su suma. La IdeaBoard divide para obtener el promedio y lo guarda en la matriz. Una casilla sin lecturas queda en 999 (libre). Después, la IdeaBoard borra las sumas para la pasada siguiente.

`Percepcion/Percepcion.ino`, líneas 261–268, 278–284:
```cpp
 261  void cerrarPasada(unsigned long t) {
 262    for (int k = 0; k < N_ANGULOS; k++) {
 263      if (sumaW[k] > 0) matriz[k] = lround(sumaWD[k] / sumaW[k]);
 264      else matriz[k] = LIBRE_CM;
 265    }
 266    tMatriz = t;
 267    limpiarPasada();
 268  }
     ...
 278  void enviarMatriz() {
 279    char buf[400];
 280    int n = snprintf(buf, sizeof(buf), "MATRIZ,%lu", tMatriz);
 281    for (int k = 0; k < N_ANGULOS && n < (int)sizeof(buf) - 10; k++)
 282      n += snprintf(buf + n, sizeof(buf) - n, ",%d:%d", k * (int)PASO_MATRIZ, matriz[k]);
 283    enviar(buf);
 284  }
```

| Línea | Qué hace |
|---|---|
| 262–265 | Para cada casilla: si tiene lecturas, guarda el promedio redondeado; si no, guarda 999. |
| 266 | Guarda la hora de la matriz. |
| 267 | Borra las sumas para la pasada siguiente. |
| 280 | Empieza el texto con `MATRIZ,` y la hora. |
| 281–282 | Agrega `,ángulo:distancia` para cada casilla. |
| 283 | Manda la línea por USB a la Pi. |

Ejemplo de línea: `MATRIZ,52310,0:999,5:999,…,85:61,90:61,95:62,…,180:999`.

### 3.4.6 Pasar las líneas entre la Pi y la Teensy

**Idea general.** La IdeaBoard está en medio: la Pi le habla por USB y la Teensy por un UART. La IdeaBoard junta los caracteres de cada entrada hasta el fin de línea.

Si la línea viene de la Teensy, la IdeaBoard la manda a la Pi tal como llegó. Si la línea viene de la Pi y empieza con `#`, es para la IdeaBoard. Si no empieza con `#`, la IdeaBoard la pasa a la Teensy.

`Percepcion/Percepcion.ino`, líneas 354–370:
```cpp
 354  void leerEntrada(Stream& entrada, Linea& l, bool esTeensy) {
 355    while (entrada.available() > 0) {
 356      char c = entrada.read();
 357      if (c == '\r') continue;
 358      if (c == '\n') {
 359        if (l.largo > 0) {
 360          l.txt[l.largo] = '\0';
 361          if (esTeensy) enviar(l.txt);     // respuesta de la Teensy (ACK, ESTADO, FALLA...) a la PC
 362          else procesarLinea(l.txt);
 363          l.largo = 0;
 364        }
 365      } else if (l.largo < (int)sizeof(l.txt) - 1) {
 366        l.txt[l.largo] = c;
 367        l.largo++;
 368      }
 369    }
 370  }
```

| Línea | Qué hace |
|---|---|
| 355–356 | Lee los caracteres que llegaron. |
| 357 | No usa el carácter `\r`. |
| 358–364 | Con el fin de línea: si viene de la Teensy, la manda a la Pi. Si no, la procesa. |
| 365–368 | Agrega el carácter a la línea, si cabe. |

`Percepcion/Percepcion.ino`, líneas 372–376, 396–401:
```cpp
 372  void procesarLinea(const char* txt) {
 373    if (txt[0] == '#') {
 374      if (strcasecmp(txt, "#matriz") == 0) {
 375        verMatriz = !verMatriz;
 376        enviar(verMatriz ? "INFO,MATRIZ,SI" : "INFO,MATRIZ,NO");
     ...
 396    // todo lo demas es para la Teensy (vx,vy,w  t  ESTADO?  IR?)
 397    // 9 nov: un comando de velocidad manual le quita el control a la autonomia
 398    if (autonomiaActiva() && strchr(txt, ',') != NULL) apagarAutonomia();
 399    Serial2.print(txt);
 400    Serial2.print('\n');
 401  }
```

| Línea | Qué hace |
|---|---|
| 373 | Si la línea empieza con `#`, es para la IdeaBoard. |
| 374–376 | `#matriz` prende o apaga el envío de la matriz. Contesta `INFO,MATRIZ,SI` o `NO`. |
| 398 | Si el modo `#auto` está activo y llega un comando de velocidad, apaga `#auto`. |
| 399–400 | Pasa la línea a la Teensy, con el fin de línea. |

## 3.5 La Pi: los comportamientos de la Tarea 8 (`comportamientos.py`)

### 3.5.1 Los estímulos: `calcularEstimulos()`

**Idea general.** La matriz tiene 37 distancias. Los comportamientos necesitan pocos números. Esta función resume la matriz en estos valores:

- `sIzq` y `sDer`: qué tan fuerte es el obstáculo más cercano de cada lado.
- `distFrente`: cuánto espacio libre hay adelante, en el camino del robot.
- `libreIzq` y `libreDer`: qué lado tiene más espacio libre. Sirven para desempatar en MIEDO.

El estímulo crece cuando el obstáculo se acerca: 0 a 100 cm o más, 1 a 50 cm o menos. Además, se multiplica por el seno del ángulo. Un obstáculo al costado (0° o 180°) no estorba el camino: su estímulo es 0.

La distancia al frente mira solo la franja del camino. Un obstáculo a 40 cm, pero a 30 cm al lado del eje, no está en el camino del robot.

`Navegacion/comportamientos.py`, líneas 46–78:
```python
  46  def calcularEstimulos(matriz):
  47      e = Estimulos()
  48      for ang, d in matriz.items():
  49          dLim = min(d, D_LEJOS_CM)       # 999 = libre cuenta como D_LEJOS_CM
  50          if ang > 90:
  51              e.libreIzq += dLim
  52          elif ang < 90:
  53              e.libreDer += dLim
  54          if d >= LIBRE_CM:
  55              continue
  56          e.puntos.append((ang, d))
  57          if ang >= 135:
  58              e.cercaIzq = min(e.cercaIzq, d)
  59          elif ang <= 45:
  60              e.cercaDer = min(e.cercaDer, d)
  61
  62          # el punto en cm hacia el costado y hacia adelante; solo cuenta si cae en la franja
  63          rad = math.radians(ang)
  64          lateral = d * math.cos(rad)
  65          adelante = d * math.sin(rad)
  66          if abs(lateral) < MEDIO_ANCHO_CM and adelante < e.distFrente:
  67              e.distFrente = adelante
  68
  69          s = (D_LEJOS_CM - d) / (D_LEJOS_CM - D_CERCA_CM)
  70          s = min(max(s, 0.0), 1.0) * math.sin(rad)   # pesado por sin: al costado no estorba
  71          if ang > 90:
  72              e.sIzq = max(e.sIzq, s)
  73          elif ang < 90:
  74              e.sDer = max(e.sDer, s)
  75          else:                           # 90 exacto: cuenta para los dos lados
  76              e.sIzq = max(e.sIzq, s)
  77              e.sDer = max(e.sDer, s)
  78      return e
```

| Línea | Qué hace |
|---|---|
| 48 | Recorre cada casilla de la matriz: ángulo y distancia. |
| 49–53 | Suma el espacio libre de cada mitad, con un máximo de 100 cm por casilla. |
| 54–55 | Si la casilla está libre (999), pasa a la casilla siguiente. |
| 56–60 | Guarda el punto y lo más cerca en cada costado (para `--lado` y ALINEAR). |
| 63–65 | Pasa el punto a cm hacia el costado (`lateral`) y hacia adelante (`adelante`). |
| 66–67 | Si el punto está dentro de la franja (±18 cm) y es el más cercano, guarda su distancia hacia adelante. |
| 69 | El estímulo: (100 − d) / (100 − 50). |
| 70 | Lo deja entre 0 y 1 y lo multiplica por sin(ángulo). |
| 71–77 | Guarda el estímulo más grande de cada lado. El ángulo de 90° cuenta para los dos lados. |

```
s = (100 − d) / 50          limitado entre 0 y 1
s = s · sin(ángulo)
lateral  = d · cos(ángulo)          adelante = d · sin(ángulo)
```

| Obstáculo | s antes del seno | sin(ángulo) | Estímulo | Lado |
|---|---|---|---|---|
| 75 cm a 90° (frente) | 0,5 | 1 | 0,5 | los dos |
| 75 cm a 30° (derecha) | 0,5 | 0,5 | 0,25 | derecho |
| 40 cm a 150° (izquierda) | 1 | 0,5 | 0,5 | izquierdo |
| 120 cm a 90° | 0 | 1 | 0 | — |

| Obstáculo | lateral | adelante | ¿En la franja? |
|---|---|---|---|
| 40 cm a 75° | 10,4 cm | 38,6 cm | Sí: `distFrente` = 38,6 cm |
| 40 cm a 60° | 20 cm | 34,6 cm | No: 20 > 18 |

### 3.5.2 DEAMBULAR: Braitenberg 3b

**Idea general.** El vehículo 3b tiene conexiones cruzadas e inhibitorias. El sensor derecho frena la rueda izquierda, y el sensor izquierdo frena la rueda derecha.

Si hay un obstáculo a la derecha, la rueda izquierda va más lenta. Entonces el robot gira a la izquierda, lejos del obstáculo, y también va más lento. Sin obstáculos, el robot avanza recto a 150 mm/s.

El programa calcula la velocidad de cada lado y después la pasa a `vx` y `w` para la Teensy.

`Navegacion/comportamientos.py`, líneas 81–87:
```python
  81  def deambular(e):
  82      """Braitenberg 3b. Devuelve (vx en mm/s, w en grados/s)."""
  83      vIzq = V_MAX_MM_S - K_MM_S * e.sDer
  84      vDer = V_MAX_MM_S - K_MM_S * e.sIzq
  85      vx = (vIzq + vDer) / 2
  86      w = math.degrees((vDer - vIzq) / ANCHO_MM)    # w positivo = gira a la izquierda
  87      return vx, w
```

| Línea | Qué hace |
|---|---|
| 83 | Velocidad del lado izquierdo: 150 − 120 · estímulo derecho (cruzado e inhibitorio). |
| 84 | Velocidad del lado derecho: 150 − 120 · estímulo izquierdo. |
| 85 | `vx`: el promedio de los dos lados. |
| 86 | `w`: la diferencia de los lados dividida entre 360 mm, en grados/s. Positivo = a la izquierda. |

```
vIzq = 150 − 120 · sDer          vDer = 150 − 120 · sIzq
vx   = (vIzq + vDer) / 2          w = (vDer − vIzq) / 360   (rad/s, después a grados/s)
```

Ejemplo: sDer = 0,5 y sIzq = 0. vIzq = 90 mm/s, vDer = 150 mm/s. vx = 120 mm/s. w = 60 / 360 = 0,167 rad/s = 9,5 °/s a la izquierda.

- 360 mm = 2 · 180 mm. Con K = 180 mm, la diferencia entre la velocidad de los lados es 2 · K · w (capítulo 2).
- Con `--rapido`, la velocidad sin obstáculos sube de 150 a 180 mm/s (`navegacion.py`, líneas 221 y 226).

### 3.5.3 MIEDO: Braitenberg 2a

**Idea general.** El vehículo 2a tiene conexiones directas y excitatorias: el robot se aleja del estímulo. En este robot, MIEDO gira en su sitio (vx = 0), a ~29 °/s, para no acercarse más al obstáculo.

El sentido del giro se decide una sola vez, al entrar a MIEDO. Si un lado tiene un estímulo claramente mayor, el robot gira al lado contrario. Si los dos lados son parecidos, el robot gira hacia la mitad con más espacio libre.

`Navegacion/comportamientos.py`, líneas 90–99:
```python
  90  def elegirSentidoMiedo(e):
  91      """+1 = girar a la izquierda, -1 = a la derecha. Se decide al entrar a MIEDO."""
  92      if abs(e.sIzq - e.sDer) >= DIF_CLARA:
  93          return 1 if e.sDer > e.sIzq else -1       # Braitenberg 2a: hacia la rueda lenta
  94      return 1 if e.libreIzq > e.libreDer else -1   # parejos: hacia la mitad mas libre
  95
  96
  97  def miedo(sentido):
  98      """Gira en su sitio (vx = 0) para no acercarse mas."""
  99      return 0.0, math.degrees(sentido * K_MIEDO_MM_S / ANCHO_MM)   # ~29 grados/s
```

| Línea | Qué hace |
|---|---|
| 92–93 | Si un lado tiene 0,3 o más de estímulo que el otro, gira al lado contrario. +1 = izquierda. |
| 94 | Si los lados son parecidos, gira hacia la mitad más libre. |
| 99 | vx = 0 y w = 180 / 360 rad/s = 28,6 °/s, en el sentido elegido. |

### 3.5.4 Cuándo entra y cuándo sale de MIEDO

**Idea general.** La máquina de estados (capítulo 5) usa los dos comportamientos. DEAMBULAR no es un estado: es la forma de avanzar de EXPLORAR y de IR_HACIA_PAREJA. MIEDO sí es un estado.

El robot entra a MIEDO si el frente libre baja de 50 cm. Sale cuando el frente libre pasa de 60 cm. Entre 50 y 60 cm, el robot no cambia: es la histéresis.

Si el giro dura 3 s (~90°), el robot acepta un frente de 50 cm y sale. Así el robot no gira sin fin frente a una pared.

`Navegacion/navegacion.py`, líneas 1174–1176:
```python
1174  elif self.estado in ("EXPLORAR", "IR_HACIA_PAREJA"):
1175      if eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S:
1176          self.esquivarOMiedo(t, eNuevo, f"frente a {eNuevo.distFrente:.0f} cm")
```

| Línea | Qué hace |
|---|---|
| 1174–1176 | En EXPLORAR o IR_HACIA_PAREJA: si el frente baja de 50 cm y el estado lleva 0,7 s o más, entra a MIEDO. |

`Navegacion/navegacion.py`, líneas 387–402:
```python
 387  def revisarSalidaMiedo(self, t, eNuevo):
 388      tEst = t - self.tEntrada
 389      if eNuevo is None or tEst < T_MIN_ESTADO_S:
 390          return
 391
 392      frente = eNuevo.distFrente
 393      if frente > D_MIEDO_SALE_CM:
 394          activacion = f"frente libre ({frente:.0f} cm > {D_MIEDO_SALE_CM:g} cm)"
 395      elif tEst >= T_MIEDO_MAX_S and frente >= D_MIEDO_ENTRA_CM:
 396          activacion = (f"giro de {tEst:.1f} s y frente de "
 397                        f"{frente:.0f} cm (minimo {D_MIEDO_ENTRA_CM:g} cm)")
 398      else:
 399          return
 400
 401      self.tSalidaMiedo = t
 402      self.retomarAvance(t, activacion)
```

| Línea | Qué hace |
|---|---|
| 389–390 | Sin matriz nueva o con menos de 0,7 s en MIEDO, no sale. |
| 393–394 | Si el frente libre pasa de 60 cm, sale. |
| 395–397 | Si el giro lleva 3 s y el frente tiene 50 cm o más, sale. |
| 401–402 | Sale de MIEDO y vuelve a avanzar. |

`Navegacion/navegacion.py`, líneas 582–588:
```python
 582  def avanzar(self, t, objetivo):
 583      vx, w = deambular(self.e)
 584      if objetivo is not None and t - self.tSalidaMiedo >= T_SIN_DESTINO_S:
 585          err = self.errorRumbo(*objetivo)
 586          w += limitar(K_RUMBO * err, W_DESTINO_MAX)
 587          vx *= max(0.0, math.cos(math.radians(err)))
 588      return vx, 0, limitar(w, W_MAX)
```

| Línea | Qué hace |
|---|---|
| 583 | Calcula `vx` y `w` con DEAMBULAR. |
| 584–587 | Si hay un objetivo (una pareja o el mapa), suma un giro hacia el objetivo. Si el objetivo está muy de lado, avanza más lento. |
| 588 | Devuelve el comando: `vy` = 0 y `w` limitado a 45 °/s. |

> **NOTA:** Sin `--lado`, `esquivarOMiedo()` (líneas 346–355) siempre lleva a MIEDO. La presentación no usa `--lado`.

## 3.6 Procedimiento: cómo explicar el capítulo 3

1. Muestre el dibujo de los sensores de la sección 3.3.
2. Diga: «Cada sensor está en un servo que barre ±45° cada 0,72 s».
3. Abra `Percepcion.ino` en la línea 233 (`agregarPunto`).
4. Diga: «Cada lectura pasa al centro del robot y cae en una casilla cada 5°».
5. Abra la línea 247 (`unificar`).
6. Diga: «Si dos sensores ven la misma casilla, el promedio usa pesos 1/σ² de la Tarea 6».
7. Diga: «Si las lecturas difieren más de 15 cm, gana la más cercana, para no chocar».
8. Abra `comportamientos.py` en la línea 69.
9. Diga: «El estímulo va de 0 a 100 cm hasta 1 a 50 cm, por el seno del ángulo».
10. Abra la línea 83. Diga: «DEAMBULAR es Braitenberg 3b: cruzado e inhibitorio».
11. Abra la línea 90. Diga: «MIEDO es Braitenberg 2a: gira en su sitio, lejos del obstáculo».

> **PRECAUCIÓN:** No diga que DEAMBULAR es un estado de la navegación final. Es la forma de avanzar de EXPLORAR e IR_HACIA_PAREJA.

12. Diga: «MIEDO entra a 50 cm y sale a 60 cm: es una histéresis».

## 3.7 Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué los sensores están en servos? | El barrido amplía el rango de detección: con 3 sensores, el robot ve de la derecha a la izquierda. |
| ¿Por qué un ciclo de 40 ms? | Es el doble del periodo del servo (20 ms). El Sharp da una medida cada 38,3 ms y el ToF cada 33 ms o más (líneas 49–52 y 68). |
| ¿Por qué el Sharp solo hasta 35 cm? | Arriba de 50 cm, σ pasa de 5 cm (Tarea 6). Con el barrido, el Sharp daba lecturas falsas de 41 a 49 cm (líneas 62–65). |
| ¿Por qué el frente es solo del ToF? | El Sharp derecho daba obstáculos falsos a ~42 cm cerca del frente. Como gana la lectura más cercana, tapaba al ToF (líneas 81–85). |
| ¿Por qué el promedio con pesos 1/σ²? | El sensor que varía menos debe pesar más. σ sale de la Tarea 6. |
| ¿Por qué gana la lectura más cercana? | Para no chocar: un obstáculo cercano no puede quedar escondido en un promedio. |
| ¿Qué es la corrección de 4°? | La medida llega ~31 ms tarde. A 125 °/s, el servo ya avanzó 4°. Sin esto, la matriz cambiaba ~8 cm según el sentido del barrido. |
| ¿Por qué DEAMBULAR es 3b y MIEDO es 2a? | 3b: cruzado e inhibitorio, se aleja suave y va lento. 2a: directo y excitatorio, huye del estímulo. |
| ¿Por qué la histéresis en MIEDO? | Con un solo umbral, el robot entra y sale de MIEDO a cada rato cerca de 50 cm. |
