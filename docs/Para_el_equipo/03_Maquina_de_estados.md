# 3. Máquina de estados del proyecto

Archivos (carpeta `Navegacion/`, corren en la Raspberry Pi 4):

- **`navegacion.py`** (574 líneas): la máquina de estados, la posición por estima, la comunicación con la IdeaBoard y el registro.
- **`comportamientos.py`** (89 líneas): DEAMBULAR y MIEDO de la Tarea 8, pasados a Python con los mismos números.
- **`vision.py`**: conos, parejas y ArUco (documento 2).

## Dónde corre y cómo se conecta todo

Según el enunciado (sección 3, Figura 3), la Raspberry es la encargada de la navegación y de detectar los hitos visuales. Por eso la máquina de estados pasó de la IdeaBoard (Tarea 8) a la Pi.

```
Sensores (ToF, Sharp) ──► IdeaBoard ──► "MATRIZ,..." cada 0,72 s ──► Raspberry Pi
Cámara ───────────────────────────────────────────────────────────► Raspberry Pi
Raspberry Pi ──► "vx,vy,w" ──► IdeaBoard (lo pasa tal cual) ──► Teensy ──► motores
Teensy ──► velocidades medidas con los encoders (cada 50 ms) ──► IdeaBoard ──► Raspberry Pi
```

- **IdeaBoard:** solo percepción. Con `#matriz` manda la matriz de distancias: 37 ángulos de 0° (derecha) a 180° (izquierda), cada 5°, en cm; 999 = libre. Lo que no empieza con `#` se lo pasa a la Teensy (`Percepcion.ino`, líneas 396–400).
- **Teensy:** mueve las ruedas y manda las velocidades medidas (telemetría 2). Su botón sirve para arrancar y parar.
- **Comandos:** `vx` y `vy` en mm/s, `w` en grados/s (positivo = gira a la izquierda).

## El ciclo principal: `main()` (líneas 481–570)

Diez veces por segundo (`T_CICLO = 0.1`, línea 35):

1. Lee lo que llegó por el USB de la IdeaBoard (línea 507).
2. Si llegó una matriz nueva, calcula los estímulos para DEAMBULAR y MIEDO (líneas 509–511).
3. Toma una foto y busca conos y la pareja; el ArUco lo busca solo en el último tramo (líneas 513–518).
4. La máquina de estados decide qué hacer: `maq.paso()` (línea 520).
5. Manda `vx,vy,w`; solo si cambió o cada 0,5 s (línea 522; función `mandar`, líneas 430–437).
6. Actualiza la posición por estima con las velocidades medidas (líneas 524–533).
7. Escribe una fila en el registro y guarda una foto si cambió de estado (líneas 539–556).

## Los estados

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> DEAMBULAR: boton (HABILITADO) y primera matriz
    DEAMBULAR --> MIEDO: frente a menos de 40 cm
    MIEDO --> DEAMBULAR: frente a mas de 50 cm, o 3 s girando con al menos 40 cm
    DEAMBULAR --> CONOS: ve la pareja esperada a menos de 2,5 m
    CONOS --> DEAMBULAR: la cruzo (siguiente punto) o la perdio
    CONOS --> MIEDO: obstaculo antes de la pareja
    DEAMBULAR --> ACOPLAR: ultimo tramo y ve el ArUco a menos de 3 m
    ACOPLAR --> DEAMBULAR: pierde el ArUco mas de 2 s
    ACOPLAR --> LLEGO: alineado 5 ciclos seguidos
    DEAMBULAR --> LLEGO: llega a la base por estima sin ver el ArUco
```

Además, **desde cualquier estado**, si la Teensy se detiene (botón, IR o falla), la máquina pasa a ESPERA y manda 0,0,0. Al volver a habilitarla, sigue con el mismo punto de la ruta (líneas 225–228).

| Estado | Qué hace | Entra cuando | Sale cuando | Líneas |
|---|---|---|---|---|
| **ESPERA** | Quieto. La primera vez, la estima arranca en el Inicio (0, 0, 0°). | Al empezar, o si la Teensy se detiene | La Teensy dice `ESTADO,HABILITADO` y ya llegó una matriz | 225–238 |
| **DEAMBULAR** | Avanza con Braitenberg 3b (se aleja suave de los obstáculos) **y** gira hacia el siguiente punto de la ruta | Viene de ESPERA, MIEDO, CONOS o ACOPLAR | Ver la tabla de transiciones | 244–259 y 294–300 |
| **MIEDO** | Gira en su sitio a ~29 °/s, en un sentido que decide al entrar | Algo en el camino a menos de 40 cm | Camino libre a más de 50 cm, o 3 s girando con al menos 40 cm | 260–266 y 301–303 |
| **CONOS** | Va al centro de la pareja con la cámara y la cruza; de cerca corrige la estima | Ve la pareja que toca, a menos de 2,5 m y cerca de donde dice la ruta | La cruzó, o la perdió más de 2 s estando a más de 1 m | 267–285 y 304–308 |
| **ACOPLAR** | Se centra con el ArUco, se acerca hasta 0,30 m y se endereza de lado | Último tramo y ve el ArUco a menos de 3 m | 5 ciclos seguidos alineado → LLEGÓ; si lo pierde más de 2 s → DEAMBULAR | 286–290 y 313–327 |
| **LLEGÓ** | Quieto | Se acopló, o llegó a la base por estima | — | 229–230 |

### DEAMBULAR, en detalle

- **Parte de la Tarea 8** (`comportamientos.py`, líneas 71–77). Braitenberg 3b, cruzado e inhibitorio:
  - cada lado tiene una «rueda virtual»: `vIzq = 150 − 120·sDer` y `vDer = 150 − 120·sIzq` (mm/s);
  - `s` es el estímulo de cada lado: 0 si lo más cercano está a 100 cm o más, 1 si está a 50 cm o menos. Se multiplica por sin(ángulo), así lo que está justo al costado no cuenta (`calcularEstimulos`, líneas 41–68);
  - de las dos ruedas se saca `vx = (vIzq + vDer)/2` y `w = (vDer − vIzq)/360 mm`, pasado a grados/s.
- **Parte nueva: ir hacia el siguiente punto** (`navegacion.py`, líneas 296–299).
  - Se calcula cuánto le falta girar para mirar al punto (`errorRumbo`, líneas 161–164) y se suma un giro de 1 °/s por cada grado de error, máximo 40 °/s.
  - Si el punto no está al frente, avanza menos: `vx · cos(error)`. Con 90° o más de error, gira sin avanzar.
  - Al salir de MIEDO, durante 2 s no apunta al punto (`T_SIN_DESTINO_S`, línea 62), para que primero se aleje del obstáculo, como en la Tarea 8.
- **Transiciones** (líneas 244–259), en este orden:
  1. algo en el camino a menos de 40 cm → MIEDO;
  2. el punto actual es de conos y ve la pareja esperada → CONOS;
  3. el punto actual es la base y ve el ArUco a menos de 3 m → ACOPLAR;
  4. llegó al punto por estima (a menos de 20 cm, o ya lo pasó) → siguiente punto (`alcanzado`, líneas 166–172).

### MIEDO, en detalle

Es el de la Tarea 8, igual (`comportamientos.py`, líneas 80–89):

- **«En el camino»** quiere decir dentro de una franja del ancho del robot más 5 cm de cada lado (±18 cm), mirando hacia adelante (`comportamientos.py`, líneas 52–57). Así una caja al lado no lo hace frenar.
- **Sentido de giro** (se decide al entrar, `elegirSentidoMiedo`):
  - si un lado tiene claramente más estímulo (diferencia ≥ 0,3), gira hacia el otro (Braitenberg 2a);
  - si los dos lados están parejos, gira hacia la mitad con más espacio libre.
- Gira en su sitio a ~29 °/s (`vx = 0`), siempre hacia el mismo lado hasta salir.
- Se queda al menos 0,7 s (una pasada de la matriz). Después de 3 s girando (~90°) se conforma con 40 cm libres, para no dar vueltas en las esquinas.

### CONOS, en detalle

- **Entrar** (líneas 248–252): la pareja tiene que estar a menos de 2,5 m (más lejos la distancia no es confiable) y a menos de 2 m de donde la ruta dice que está (`parejaEsperada`, líneas 182–187). Así no se confunde con la pareja siguiente.
- **Hacia dónde va:** a un punto 35 cm **después** del centro de la pareja, para que al girar después los conos ya queden atrás (`puntoDeCruce`, líneas 206–212).
- **Cómo se mueve** (líneas 304–308):
  - si ve la pareja, apunta con la cámara: `w = 1,5 × ángulo` de la pareja;
  - si ya no la ve (de cerca los conos se salen de la imagen), sigue por estima;
  - va a 150 mm/s, y a 100 mm/s con la pareja a menos de 1 m.
- **Corrige la estima** con la pareja a menos de 1,5 m (líneas 273–274; ver «Cómo se ubica el robot»).
- **MIEDO dentro de CONOS** (líneas 276–281): solo si el obstáculo está **antes** de la pareja. Los conos mismos no lo disparan: el hueco de la puerta (~37 cm entre las bases de los conos) es casi igual a la franja de MIEDO (36 cm).
- **Salir:**
  - cruzó (llegó al punto de cruce o lo pasó) → siguiente punto (líneas 284–285);
  - la perdió más de 2 s y la última vez estaba a más de 1 m → DEAMBULAR (líneas 282–283). Si la vio a menos de 1 m, la cruza aunque la pierda.

### ACOPLAR, en detalle (`acoplar`, líneas 313–327)

- `w` centra el ArUco en la imagen: 1 °/s por grado, máximo 20 °/s.
- `vx` se acerca hasta que la cámara queda a 0,30 m: 300 mm/s por metro de error, máximo 100 mm/s.
- `vy` lo endereza (líneas 320–321): con el ArUco a menos de 0,8 m usa la asimetría de los bordes (documento 2), máximo 60 mm/s. **Este es el único estado que usa movimiento de lado, y hoy de lado el robot no arranca** (documento 1, plan B).
- Si está alineado (distancia ±3 cm, ángulo ±3°, asimetría ±0,01) durante 5 ciclos seguidos → LLEGÓ.
- Si deja de ver el ArUco, se queda quieto; si pasan más de 2 s, vuelve a DEAMBULAR.

## Cómo se ubica el robot («el mapeo»)

No se arma un mapa de obstáculos. Lo que hay es una **ruta de puntos con coordenadas**, la **posición por estima** y **correcciones con los hitos** (parejas de conos y ArUco). Es lo que permite la sección 8 del enunciado: si ve un cono puede corregir la orientación, y al cruzar una pareja puede reiniciar su posición con el croquis.

### 1. La ruta (`RUTA`, líneas 42–51)

Puntos en metros desde el Inicio (x hacia adelante, y hacia la izquierda), cada uno con su tipo:

| Punto | x | y | Tipo | Qué es |
|---|---|---|---|---|
| P1 | 2,8 | 0,0 | conos | salida del aula |
| P2 | 3,2 | 0,0 | punto | esquina del pasillo |
| P3 | 3,2 | −4,2 | conos | sobre el obstáculo fijo |
| P4 | 3,2 | −6,5 | punto | frente a la puerta |
| P5 | 4,7 | −6,5 | conos | puerta |
| P6 | 7,7 | −3,9 | conos | pareja en diagonal |
| P7 | 11,6 | −2,5 | conos | entre mesas |
| P8 | 15,0 | −2,7 | base | ArUco |

**Son aproximados:** el croquis no está a escala, solo sirven sus cotas. Hay que medirlos en el TEC. Para probar en la casa está `RUTA_CASA` (líneas 54–57): una pareja a 1,5 m y la base a 3 m.

### 2. La estima (clase `Estima`, líneas 105–122)

- La Teensy manda cada 50 ms las velocidades del robot calculadas con los encoders (`vx_est`, `vy_est`, `w_est`).
- `mover()` (líneas 112–117) las va sumando: con el rumbo a mitad del paso, convierte la velocidad del robot a coordenadas del Inicio y la multiplica por el tiempo.
- Si no llegan velocidades medidas, usa lo que se mandó (líneas 532–533).
- El error de la estima en el robot todavía no se ha medido (falta recorrer 3 m en línea recta y comparar). En la simulación se probó con 3–5 % de error en distancia y 0,2–0,5 °/s en el giro. Ese error se acumula, y por eso hacen falta las correcciones.

### 3. Corrección con las parejas (`corregirConPareja`, líneas 189–204)

Solo con la pareja a menos de 1,5 m (de lejos la distancia es menos precisa):

- **Rumbo:**
  - se supone que la línea entre los dos conos es perpendicular al tramo por el que llega el robot (`lineaPareja`, líneas 174–180); si no lo es, se pone su ángulo como cuarto valor en `RUTA`;
  - la cámara mide el ángulo de esa línea visto desde el robot;
  - la diferencia entre los dos da hacia dónde mira el robot;
  - si eso difiere más de 45° de la estima, no se usa.
- **Posición:** el centro de la pareja está donde dice la ruta. Restando lo que mide la cámara (girado al marco del Inicio), sale dónde está el robot.
- La corrección no se aplica de golpe: en cada foto la estima se acerca un 30 % a lo que dice la pareja (`K_CORR = 0.3`, línea 75). Así una foto mala no la desordena.

### Otras opciones de mapeo (para discutir)

- **Mapa de obstáculos en cuadrícula** (guardar la matriz de la IdeaBoard en un mapa): necesita saber muy bien la posición, gasta más CPU y no hace falta para una ruta fija. Hoy la matriz solo se usa para reaccionar (DEAMBULAR y MIEDO).
- **Solo la secuencia de parejas, sin coordenadas:** más simple, pero el robot no sabría hacia dónde buscar la siguiente pareja ni cuándo girar en las esquinas.

## Seguridad

- Si la Teensy se detiene (botón, IR o falla), la Pi pasa a ESPERA y manda 0,0,0 (líneas 225–228).
- Los IR de la Teensy frenan el robot por sí solos si algo queda a pocos centímetros, aunque la Pi siga mandando.
- Al terminar (Ctrl+C, `pkill` o si se cae el SSH) siempre manda 0,0,0 (líneas 488–490 y 563–566).
- Con `--seco` hace todo, pero no mueve los motores (línea 432).

## Cómo se corre y qué guarda

```bash
cd ~/Navegacion
python3 navegacion.py --seco --casa   # prueba sin motores, con la ruta corta de la casa
python3 navegacion.py --casa          # ruta corta, moviéndose
python3 navegacion.py                 # ruta del TEC
```

- Se arranca con el botón de la Teensy.
- Guarda `registros/nav_<fecha>.csv` con una fila por ciclo: tiempo, estado, punto, x, y, rumbo, comando, distancia al frente, estímulos, conos, pareja, ArUco, ms por ciclo y avisos (líneas 446–473).
- También guarda una foto en cada cambio de estado, con lo que vio (máximo 60).

## Qué está probado y qué no

- **Probado en la Pi:** la visión (documento 2) y la conexión Pi → IdeaBoard → Teensy (`prueba_ideaboard.py`).
- **Probado solo en simulación** (`simulacion_navegacion.py`, un programa en la PC de David que no está en el repo; usa el croquis, obstáculos y error en la estima):
  - en 6 de 6 corridas cruzó las 5 parejas a menos de 3 cm del centro y se acopló en unos 4 minutos;
  - en casos más difíciles apareció lo siguiente:
    - con 0,5 °/s de error en el giro, pasa a menos de 15 cm de un cono de las parejas 3 y 5;
    - con −3 % en distancia y −0,5 °/s, se pierde después de la pareja 3;
    - sin paredes, termina lejos de la base.
- **Falta probar en el robot:**
  - [ ] `--seco --casa`: que cambien los estados y que cada ciclo tarde menos de 100 ms.
  - [ ] `--casa` en el pasillo, con una pareja y un ArUco impreso.
  - [ ] La ruta del TEC, con las medidas reales.

## Pendientes y cosas para decidir

- **Plan B:** quitar `vy` de ACOPLAR (documento 1).
- **Velocidades mínimas.** DEAMBULAR puede bajar hasta 30 mm/s cerca de obstáculos, y ACOPLAR también va muy lento al final. Hacia adelante, por debajo de ~80 mm/s las ruedas se paran a ratos (documento 1). Propuesta: si `vx` sale entre 0 y 80, mandar 80 o mandar 0.
- **ESCAPE** (estaba en el diagrama de César): no está programado. Hoy el reflejo de seguridad lo hacen los IR de la Teensy.
- **Medir la ruta en el TEC** y poner los puntos reales en `RUTA`. En el F3-03 ya están los conos, las cajas de obstáculos y el ArUco de la presentación, así que se puede probar ahí antes del 2 dic.
