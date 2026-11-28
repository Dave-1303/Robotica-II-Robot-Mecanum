# 4. Cambios al código de César y Daniel

Todo lo que se cambió tiene un comentario con la fecha en el código (por ejemplo `// 26 nov: ...`), así que se puede buscar por «oct» o «nov».

## Locomoción (Teensy, carpeta `Locomocion_Final/`)

La Teensy usa el módulo de César (`LocomocionInterrupts.h`: botón, IR, estados y comandos) con el control de Daniel (`Locomocion_Final.ino`: encoders, cinemática, prealimentación y PI).

### `LocomocionInterrupts.h` (César)

| Fecha | Cambio | Por qué | Líneas |
|---|---|---|---|
| 5 oct | Botón en el pin 23 (era 0) e IR en 22 y 21 (eran 2 y 3) | El 2 y el 3 son los EN de los drivers | 26–27 |
| 5 oct | Polaridad de los IR confirmada (activos en LOW) | Se midió con los sensores | 35 |
| 5 oct | Pines reales de los drivers y freno del L298N (EN alto con IN1 = IN2 = LOW) | Para que frene rápido al detenerse | 64–68 |
| 5 oct | `pararPorFalla()` | La llama el control de Daniel cuando hay una falla: queda DETENIDO y frena. Para seguir hay que apretar el botón | 420–429 |
| 5 oct | Comando `t` y `telemetria()` | Elige qué imprime el control: 0 nada, 1 ruedas, 2 robot, 3 registro completo | 328–331 y 419 |
| 26 oct | `PUERTO` = `Serial1` (pines 0 y 1, 115200) y búferes más grandes | Los comandos ahora llegan de la IdeaBoard, no del USB | 45–48 y 435–440 |
| 27 oct | Antirrebote de los IR: frenan solo si ven algo 20 ms seguidos | Al arrancar los motores, el ruido activaba el IR un instante y frenaba el robot | 39, 168–175 y 217–229 |

No se cambiaron los estados de la Teensy (DETENIDO, HABILITADO), el botón ni el formato de los comandos (`vx,vy,w`, `ESTADO?`, `IR?`).

### `Locomocion_Final.ino` (Daniel)

| Fecha | Cambio | Por qué | Líneas |
|---|---|---|---|
| 5 oct | `FACTOR_TRASPASO` 1,0 → 0,3 | Con 1,0, pidiendo 5 rad/s llegaba a 8–9 en el aire y ~7 en el piso | 59–60 |
| 5 oct | Si una rueda queda quieta 150 ms teniendo referencia, vuelve al despegue, desde el PWM que tenía | Se trababa y no volvía a arrancar | 196–198 |
| 5 oct | Sale del despegue con más de 1 rad/s (era 0,5) | Una vibración de 0,56 rad/s lo sacaba del despegue sin que la rueda girara; de lado se desviaba 10° | 212–213 |
| 5 oct | La telemetría se elige con `t` | Antes salía siempre el registro `L,...` | 251 en adelante |
| 26 oct | `Serial` → `PUERTO` | Igual que en el `.h` | 12–13, 149, 247–248 y 267–268 |
| 26 nov | **`FF_PISO`** = {43, 57, 46, 48}, sumado a la prealimentación | La tabla de PWM se midió en el aire. En el piso, a 50 mm/s el PI bajaba el PWM a ~150, la rueda se paraba y el robot avanzaba a saltos | 75–78 y 205 |
| 26 nov | **KP × 4**: de {1,27; 1,17; 1,34; 0,98} a {5,07; 4,68; 5,38; 3,93}. KI igual | Ver abajo | 63–65 |

**Por qué KP × 4.** Con el método lambda (λ = 0,3 s): KP = τ/(K·λ) y KI = 1/(K·λ).

- Las ganancias se calcularon con las ruedas en el aire, donde τ ≈ 0,07 s.
- En el piso, con el peso del robot, el registro da τ ≈ 0,25 s, unas 3,5 veces más.
- Entonces KP tiene que subir más o menos 4 veces y KI queda igual.
- Resultado:
  - en el aire sigue estable, sin vibrar;
  - a 100 mm/s ya no se para ninguna rueda;
  - a 50 mm/s mejoró mucho.

**Lo que no se cambió:** la cinemática inversa (166–175), la estructura del PI y el anti-windup (217–221), KI, la rampa de referencia (`ACEL_REF` = 4 rad/s²), el tope de 6 rad/s y las protecciones (227–237).

**Programa de prueba aparte:** para medir el voltaje de los motores hay un `.hex` con la protección `PWM_ALTO_SIN_ENCODER` a 2 s en vez de 0,75 s. No está en el código: se compiló desde una copia y es solo para esa medición.

## Máquina de estados

### El diagrama de César (`image.png`, 9 nov)

> Inicio (validar sensores) → Deambular (cruzado −) ↔ Miedo (directo +), con `d < 45` / `d > 60`; Miedo ↔ Escape (giro en sitio), con `dF < 15` / `dF > 25`.

| En el diagrama | Qué pasó | Dónde está ahora |
|---|---|---|
| **Inicio** (validar sensores) | Pasó a ser **ESPERA**: espera el botón de la Teensy (`HABILITADO`) y la primera matriz. No valida los sensores aparte: eso lo cubren las protecciones de la Teensy (encoders) y que llegue la matriz | `navegacion.py`, 255–262 |
| **Deambular** (cruzado −) | Se usó: Braitenberg 3b, cruzado e inhibitorio. En el proyecto, además, gira hacia el siguiente punto de la ruta | `comportamientos.py`, 73–79; `navegacion.py`, 320–326 |
| **Miedo** (directo +) | Se usó: Braitenberg 2a para elegir el sentido de giro; gira en su sitio | `comportamientos.py`, 82–91 |
| Umbrales 45 / 60 cm | En la Tarea 8 quedaron en 40 / 50 cm, porque con 45 / 60 daba muchas vueltas. **El 27 nov se subieron a 50 / 60 cm**: en el robot el frente se revisa bien cada ~1,4 s y con 40 entraba a MIEDO con la caja a 27–30 cm (documentos 3 y 5) | `comportamientos.py`, 25–28 |
| `d` = mínimo de los sensores | Se cambió por la distancia libre dentro de una franja del ancho del robot (±18 cm), para que pase entre una caja y una pared | `comportamientos.py`, 54–59 |
| **Escape** | No se programó (se acordó el 8 nov). El reflejo de seguridad lo hacen los IR de la Teensy | — |

### `Comportamiento.ino` de Daniel (9 nov)

**Lo que tenía:**

- estados APAGADO → DEAMBULAR ↔ MIEDO, que se prendían con `#auto`;
- estímulos `s = (150 − d)/(150 − 50)`, entre 0 y 1, multiplicados por sin(ángulo), y el máximo de cada lado;
- DEAMBULAR 3b: `vIzq = 150 − 120·sDer`, `vDer = 150 − 120·sIzq`, con `ANCHO_MM = 200`;
- cambio de estado con 45 / 60 cm entre 20° y 160°, y al menos 700 ms en cada estado;
- MIEDO pendiente: se detenía.

**Lo que se mantuvo:** la forma de calcular los estímulos, las fórmulas de DEAMBULAR (`V_MAX` 150 y `K` 120), la histéresis y los 700 ms mínimos.

**Lo que se cambió para la Tarea 8** (9–10 nov; probado en el piso y usado en el video):

| Qué | Antes | Ahora | Por qué |
|---|---|---|---|
| `ANCHO_MM` | 200 | 360 | La Teensy usa l + w = 180 mm. Con 200 los giros salían 1,8 veces más fuertes y una rueda podía ir hacia atrás |
| MIEDO | Se detenía | Gira en su sitio a ~29 °/s, con el sentido decidido al entrar (2a; si están parejos, hacia el lado más libre) | Había que programarlo para la tarea |
| `D_LEJOS_CM` | 150 | 100 | En el cuarto casi todo daba estímulo y nunca iba recto |
| Entrar / salir de MIEDO | 45 / 60 cm | 40 / 50 cm | Sale antes y da menos vueltas |
| Qué cuenta como «al frente» | Abanico de 20° a 160° | Franja de ±18 cm | Para pasar entre una caja y una pared |
| Tiempo en MIEDO | Sin límite | Después de 3 s girando se conforma con 40 cm libres (50 desde el 27 nov) | Se quedaba dando vueltas en las esquinas |

También se confirmó en el robot que `SIGNO_W = +1` (w positivo gira a la izquierda).

### Paso a Python para el proyecto (25 nov)

`comportamientos.py` es la versión del video, con los mismos números y la misma lógica:

| En `Comportamiento.ino` | En Python | Líneas |
|---|---|---|
| `calcularEstimulos()` | `calcularEstimulos(matriz)`; devuelve `sIzq`, `sDer`, `distFrente`, `libreIzq` y `libreDer` | `comportamientos.py`, 43–70 |
| `deambular()` | `deambular(e)`; devuelve `(vx, w)` | `comportamientos.py`, 73–79 |
| elegir el sentido de MIEDO | `elegirSentidoMiedo(e)` | `comportamientos.py`, 82–86 |
| `miedo()` | `miedo(sentido)` | `comportamientos.py`, 89–91 |
| `actualizarEstadoAuto()` (transiciones) | dentro de `Maquina.paso()` | `navegacion.py`, 270–292 |
| `mandarTeensy()` por `Serial2` | `Enlace.mandar()`, por el USB de la IdeaBoard (`vx,vy,w`) | `navegacion.py`, 576–583 |

La IdeaBoard todavía tiene `Comportamiento.ino` y el comando `#auto` de la Tarea 8, pero en el proyecto no se usan: ahora solo manda la matriz y le pasa los comandos a la Teensy.

### La idea de seis estados (reunión del 8 nov)

En la reunión se habló de una máquina para el proyecto con «ir de A a B», «orientarse», «recuperar el objetivo» y «atracción» hacia los conos. Así quedó:

| Idea de la reunión | En `navegacion.py` |
|---|---|
| Ir de A a B | DEAMBULAR, con la ruta de puntos: cada tramo va de un punto al siguiente |
| Orientarse / atracción a los conos | CONOS (la cámara lo lleva al centro de la pareja) y ACOPLAR (el ArUco) |
| Recuperar el objetivo | Si pierde la pareja o el ArUco más de 2 s, vuelve a DEAMBULAR, que lo lleva por estima hacia donde debería estar. Al volver a verlo, entra otra vez a CONOS o ACOPLAR |
| Evitar obstáculos (suave y brusco) | DEAMBULAR (suave) y MIEDO (brusco), como se habló |
| Inicio | ESPERA |
