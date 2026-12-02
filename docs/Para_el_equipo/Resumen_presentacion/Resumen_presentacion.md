# Resumen para la presentación (2 dic)

Este resumen es para repasar antes de la presentación. Junta lo más importante de los capítulos 1 a 5 del manual STE (`Version_STE/`) y de la corrida del 30 nov a las 17:01 (`Corrida_30nov_1701/`). Los números de línea, el código y los detalles están en esos documentos.

## 1. El robot en una página

**Idea general.** El robot tiene tres trabajos al mismo tiempo: medir lo que tiene alrededor, decidir qué hacer y mover las ruedas. Cada trabajo está en una placa distinta, y las placas se hablan con líneas de texto por el puerto serie.

| Placa | Programa | Qué hace |
|---|---|---|
| Teensy 4.1 | `Locomocion_Final.ino` | Mueve cada rueda a la velocidad del comando y la mide con su encoder. Lee el botón y los IR. |
| IdeaBoard (ESP32) | `Percepcion.ino` | Mueve los servos, mide con el ToF y los Sharp y manda la matriz de distancias cada 0,72 s. |
| Raspberry Pi 4 | `navegacion.py` (con `vision.py`, `parejas.py` y `comportamientos.py`) | Toma las fotos, busca los conos y el ArUco, decide el estado y manda el comando `vx,vy,w`. |

```
Sensores (ToF, Sharp) ──► IdeaBoard ──► matriz cada 0,72 s ──────────────► Raspberry Pi
Cámara ─────────────────────────────────────────────────────────────────► Raspberry Pi
Raspberry Pi ──► comando "vx,vy,w" ──► IdeaBoard (lo pasa igual) ──► Teensy ──► motores
Teensy ──► telemetría (velocidades medidas) ──► IdeaBoard ──► Raspberry Pi
```

El enunciado pide esta división: la percepción no usa el microcontrolador de la locomoción, y la navegación va en la Raspberry Pi.

**Números que conviene saber de memoria:**

| Qué | Valor |
|---|---|
| Ciclo de la Pi | 0,1 s (decide 10 veces por segundo). Procesar una foto tarda de 5 a 8 ms. |
| Periodo de control de la Teensy | 50 ms |
| Matriz de distancias | Cada 0,72 s. 37 casillas de 5° (de 0° a 180°). |
| Geometría del mecanum | r = 30 mm. K = ℓ + w = 180 mm. Rodillos a 45°. |
| Cámara | f = 516 px (medida el 25 nov). El cono mide 24 cm de alto. |
| Pareja | Dos conos a 0,6 m ± 0,3 m. El instructivo dice 50 cm. |
| Punto de cruce | 35 cm después del centro de la pareja. |
| MIEDO | Entra con el frente a menos de 50 cm. Sale con más de 60 cm. |
| ALINEAR | Con la pareja a 1,3 m o menos y más de 15° de inclinación. |
| ArUco | ACOPLAR desde 4 m. Se detiene a 0,65 m. ARRIMAR avanza hasta 0,45 m. |
| Velocidad en CONOS con `--rapido` | 180 mm/s |

## 2. Capítulo 1: el sistema y el ciclo de la Pi

**Idea general.** El programa de la Pi es un ciclo que se repite cada 0,1 s. En cada ciclo el robot percibe, decide y actúa. La Pi no espera a los sensores: la foto llega en cada ciclo, pero la matriz llega cada 0,72 s. Si no llegó una matriz, la máquina usa los últimos estímulos.

Los pasos de un ciclo, en orden:

1. Lee los mensajes del puerto serie.
2. Si llegó una matriz nueva, calcula los estímulos.
3. Toma una foto y busca los conos y la pareja.
4. Busca el ArUco (en CONOS no lo busca: la pareja va primero).
5. Si no hay pareja, busca un cono suelto o un pedazo de cono.
6. Ejecuta un paso de la máquina de estados, que da `vx, vy, w`.
7. Manda el comando.
8. Actualiza la estima.
9. Escribe una fila en el registro. Si cambió el estado, guarda una foto.
10. Espera lo que falta para completar 0,1 s.

**La estima (odometría).** El robot no tiene GPS. La Pi suma los movimientos pequeños de cada ciclo desde el inicio. Como la Teensy mide la velocidad en el marco del robot, la Pi primero la gira con el rumbo actual (matriz de rotación) y después la integra. Usa el rumbo de la mitad del paso, porque el robot puede avanzar y girar a la vez. Usa las velocidades que miden los encoders (telemetría 2), no el comando: si una rueda va más lenta, la telemetría lo muestra. La estima acumula error, por eso solo es una guía.

**Al terminar** (Ctrl+C o un error), el bloque `finally` siempre manda `0,0,0`. Desde hoy, además arma el informe en PDF de la corrida.

> **Para decir:** «La Pi decide, la IdeaBoard mide las distancias y la Teensy mueve las ruedas». «La estima es solo una guía. La cámara decide qué pareja se cruza».

## 3. Capítulo 2: la locomoción en la Teensy

**Idea general.** La Teensy recibe `vx,vy,w` y tiene que mover el robot a esa velocidad. Primero calcula la ω que necesita cada rueda (cinemática inversa del mecanum). Después controla cada rueda por separado, en lazo cerrado, cada 50 ms: mide la ω real con el encoder, la compara con la referencia y corrige el PWM.

```
comando ─► cinemática ─► objetivo ω ─► rampa ─► ref ─►(+)─► PI ─►(+)─► PWM ─► driver ─► motor
vx,vy,w     inversa                             ▲ −             ▲ prealimentación            │
                                                └──── ω medida ◄── encoder ◄─────────────────┘
```

**Cinemática inversa** (`Locomocion_Final.ino`, líneas 181–184; K = 0,18 m y r = 0,03 m):

```
objetivo[0] = (vx − vy − K·ω) / r
objetivo[1] = (vx + vy + K·ω) / r
objetivo[2] = (vx + vy − K·ω) / r
objetivo[3] = (vx − vy + K·ω) / r
```

Si una rueda pide más de 6 rad/s, la Teensy escala las cuatro por igual: el robot va más lento, pero en la misma dirección.

**El PWM tiene dos partes:**

- **Prealimentación:** una recta medida para cada rueda. Da casi todo el PWM. Cada motor necesita de 100 a 130 de PWM solo para empezar a girar; con solo el PI, la rueda iba a saltos.
- **PI:** corrige la diferencia que queda. Se sintonizó con el método lambda y el modelo de primer orden de cada rueda (λ = 0,30 s; en el piso τ ≈ 0,25 s). Tiene anti-windup (back-calculation): si el PWM se satura, descarga la integral.

**Seguridad:**

- El botón y los IR usan interrupciones: frenan en el momento, aunque `loop()` esté ocupado.
- Si el PWM sube y el encoder no cuenta durante 0,75 s, la Teensy para con `FALLA,PWM_ALTO_SIN_ENCODER`.
- Con la batería 2S (~8 V), la Teensy escribe al pin el 70 % del PWM, porque el control se hizo con 5 V.
- De lado giran todos los rodillos y hay más fricción. Por eso hay una prealimentación extra para el movimiento de lado (`FF_LADO`).

> **PRECAUCIÓN:** No decir que el PI es un PID. El programa no tiene parte derivativa.

## 4. Capítulo 3: la percepción y la Tarea 8

**Idea general.** Un sensor fijo solo ve una línea hacia adelante. Por eso cada sensor está sobre un servo que barre ±45°. Cada 40 ms los servos avanzan 5° y la IdeaBoard lee los tres sensores. Cada lectura se pasa al centro del robot y se guarda en la casilla de su ángulo. Al final de cada pasada (0,72 s), la matriz queda completa y se manda a la Pi.

| Sensor | Dónde está | Rango que usa | Casillas |
|---|---|---|---|
| ToF | Al frente, en el centro | 4 cm a 300 cm | 45°–135° (el frente) |
| Sharp 1 | Esquina delantera derecha | 10 cm a 35 cm | 0°–45° |
| Sharp 2 | Esquina delantera izquierda | 10 cm a 35 cm | 135°–180° |

- **Juntar lecturas:** si dos sensores ven la misma casilla, se promedian con pesos 1/σ² (σ de la Tarea 6). Si difieren más de 15 cm, gana la más cercana, para no chocar.
- **Estímulos (en la Pi):** cada lado da un estímulo de 0 (a 100 cm) a 1 (a 50 cm), pesado por el seno del ángulo. También se calcula la distancia libre al frente.
- **DEAMBULAR = Braitenberg 3b** (cruzado e inhibitorio): se aleja suave de los obstáculos y va lento. Es la forma de avanzar de EXPLORAR e IR_HACIA_PAREJA, no un estado.
- **MIEDO = Braitenberg 2a** (directo y excitatorio): gira en su sitio, lejos del obstáculo. Si un lado tiene 0,3 o más de estímulo que el otro, gira al lado contrario; si no, hacia la mitad más libre.
- **Histéresis:** MIEDO entra a 50 cm y sale a 60 cm. Con un solo umbral, entraba y salía a cada rato.

> **PRECAUCIÓN:** No decir que DEAMBULAR es un estado de la navegación final.

## 5. Capítulo 4: la visión

**Idea general.** El robot reconoce los conos sin IA: usa el color, la forma y la separación entre conos.

1. **Color:** la foto pasa a HSV, donde el color (H) está separado del brillo (V). Así el naranja sigue siendo naranja con más o menos luz.
2. **Máscara:** se marca en blanco cada píxel con el color del cono y se limpia (se borran puntos sueltos y se llenan huecos).
3. **Forma:** una mancha es un cono solo si es grande, más alta que ancha y está completa en la foto. Si toca el borde, queda como **pedazo** (solo tiene ángulo).
4. **Distancia y ángulo** (modelo estenopeico):

```
d   = f · H / h  = 516 · 0,24 / h           (m; h = alto del cono en píxeles)
ang = atan((320 − cx) / 516)                (grados; + = a la izquierda)
```

   Ejemplos: un cono de 62 px de alto está a 2,00 m; uno de 124 px, a 1,00 m (el doble de alto, la mitad de distancia).

5. **Pareja:** con d y el ángulo, cada cono se ubica en el piso. Dos conos a 0,6 m ± 0,3 m forman una pareja. Se elige la más cercana. Los conos a menos de 0,8 m de una pareja ya cruzada no cuentan.

**El ArUco:** la foto pasa a gris y el detector de OpenCV encuentra el cuadro y su ID. El tamaño da la distancia, la columna da el ángulo y la forma da la **asimetría**: si el robot lo mira de lado, un borde se ve más alto. CENTRAR usa la asimetría.

> **PRECAUCIÓN:** La distancia de los conos es la profundidad (hacia adelante), no la distancia en línea recta.

## 6. Capítulo 5: la máquina de estados

**Idea general.** La máquina de estados decide qué hace el robot en cada ciclo. Con `--seguir`, el robot no sigue una ruta fija: sigue lo que ve la cámara.

1. Espera el botón (ESPERA).
2. Avanza y busca una pareja (EXPLORAR).
3. Cuando ve una pareja, va al centro y la cruza (CONOS). Si llega inclinado, primero se alinea (ALINEAR).
4. Después de cruzar, gira a tramos para buscar la pareja siguiente (BUSCAR).
5. Repite los pasos 3 y 4 con las cinco parejas.
6. Busca el ArUco y se acerca (ACOPLAR).
7. Se corre de lado hasta el eje del ArUco (CENTRAR) y avanza hasta la pared (ARRIMAR).
8. Se detiene (LLEGO).

En cualquier momento, un obstáculo a menos de 50 cm lleva a MIEDO. Si la Teensy se detiene (botón, IR o falla), el robot pasa a ESPERA y recuerda la pareja; con el botón sigue donde iba.

![Diagrama de la máquina de estados](maquina_de_estados.png)

| Estado | Qué hace el robot |
|---|---|
| ESPERA | Queda quieto hasta el botón y la primera matriz. |
| EXPLORAR | Avanza con DEAMBULAR hacia la pareja siguiente del mapa. |
| IR_HACIA_PAREJA | Avanza con DEAMBULAR hacia una pareja recordada, un cono suelto o un pedazo. |
| BUSCAR | Gira 30°, mira quieto 0,4 s y repite (con giro continuo la foto sale movida). |
| CONOS | Va al centro de la pareja y sigue 35 cm más: w = 1,5 · ángulo y vx = v · cos(ángulo). |
| ALINEAR | Gira paralelo al eje de la pareja y se corre de lado hasta el eje. |
| MIEDO | Gira en su sitio (Braitenberg 2a). |
| ACOPLAR | Centra el ArUco en la foto y se acerca hasta 0,65 m. |
| CENTRAR | Mide con la asimetría si está corrido y se corre de lado al eje del ArUco. |
| ARRIMAR | Avanza recto hasta la pared. |
| LLEGO | Queda quieto. |

**Reglas que conviene repetir:**

- Cada estado tiene **transiciones** (si cambia de estado) y una **acción** (el comando `vx, vy, w`). En cada ciclo, primero se revisan las transiciones y después se ejecuta la acción.
- Las transiciones van en **orden de prioridad** (`if` / `elif`): primero el obstáculo, después la pareja.
- **La cámara decide** qué pareja se cruza. La estima y el mapa solo dicen hacia dónde buscar y dónde quedaron las parejas cruzadas.
- El robot sabe que **cruzó** una pareja cuando la estima pasa el punto que está 35 cm después del centro. Así, al girar para buscar la siguiente, los conos ya quedaron atrás.
- En CONOS, un obstáculo solo cuenta antes de la pareja, porque los conos también aparecen en la matriz.

**ALINEAR**, por fases (versión de hoy, con `--alinear --corregir`):

1. **Mirar:** quieto 0,8 s, promedia el centro y el eje de la pareja. Usa solo las vistas con los dos conos enteros.
2. **Girar:** hasta quedar paralelo al eje de la pareja (±3°).
3. **Lado:** se corre de lado hasta el eje (vx = 0, solo vy). La estima mide cuánto se corrió. Es la ventaja del mecanum.
4. **Verificar y corregir** (`--corregir`): quieto 0,5 s, mira los conos. Si el centro está a 3 cm o más, se corre otra vez (2 veces como máximo). Usa la separación medida de los conos (50 o 66 cm).
5. **Salir:** vuelve a CONOS con el punto de cruce sobre el eje y cruza recto.

Si al mirar hay una caja a menos de 0,8 m al lado, **no se corre de lado** (de lado no ve los costados): va a un punto del eje 0,8 m antes de la pareja, avanzando y girando. El diagrama de estas fases está en la sección 10.

**El final, con el ArUco:**

- **ACOPLAR:** dos controles proporcionales: vx = K · (d − 0,65) y w = 1 · ángulo. Queda alineado con ±3 cm y ±3° durante 5 ciclos seguidos. Se detiene a 0,65 m porque más cerca el ArUco sale por arriba de la foto.
- **CENTRAR:** quieto 0,8 s, mide la asimetría. Con ella calcula el ángulo con la pared y cuánto está corrido. Gira y se corre de lado hasta el eje.
- **ARRIMAR:** avanza recto a 100 mm/s hasta que los IR lo frenan, o hasta recorrer 0,45 m.

> **PRECAUCIÓN:** No decir que el mapa decide la ruta. El mapa solo dice hacia dónde buscar.

> **Para decir:** «ALINEAR gira paralelo al eje y se corre de lado: aprovecha el mecanum». «ACOPLAR usa dos controles proporcionales: distancia y ángulo». «CENTRAR calcula con la asimetría si está corrido y se corre al eje».

## 7. La corrida del 30 nov a las 17:01, paso a paso

```
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --centrar --rapido
```

**Resultado:** cruzó las cinco parejas y se estacionó frente al ArUco en **220 s** (contados desde el botón). Cada ciclo de la Pi tardó 38 ms en promedio y 81 ms como máximo: siempre cupo en los 100 ms. El robot guardó 30 fotos, una en cada cambio de estado (F01 a F30).

![Ruta de la corrida sobre el croquis del enunciado](ruta_croquis.png)

La línea es la estima del robot, ajustada sobre el croquis (que no está a escala). Los colores son los estados: verde = CONOS, azul = avanzar, naranja = ALINEAR, ámbar = ArUco. Los círculos grises son las parejas del mapa `pista`.

| Paso | Fotos | Qué pasó | Qué regla lo explica |
|---|---|---|---|
| 1. Arranque | F01–F03 | Vio la pareja 1 a 3,12 m. A los 1,9 s la Teensy paró con `FALLA,PWM_ALTO_SIN_ENCODER,1` y la Pi pasó a ESPERA. Con el botón siguió hacia la misma pareja. | Teensy detenida → ESPERA y recuerda la pareja. |
| 2. Pareja 1 | F04 | Fue derecho 3,37 m en 22,6 s y la cruzó. BUSCAR a la derecha. | Punto de cruce 35 cm después; el lado sale de `--giros`. |
| 3. Pareja 2 | F05–F09 | Vio un pedazo a −29° hacia donde dice el mapa y avanzó hacia él. Armó la pareja con un cono entero y un pedazo. La perdió 2 s, volvió a su último centro, la recuperó y la cruzó. | Un pedazo solo cuenta si está hacia el mapa. Detecciones falsas (una camisa, un logo) no forman pareja. |
| 4. Pareja 3 (puerta) | F10–F13 | A 1,30 m, inclinado +45°. ALINEAR 13,9 s: miró, giró ~50° y se corrió 0,92 m de lado. Quedó a +4 cm del eje y cruzó recto. | ALINEAR a ≤ 1,3 m y > 15°. |
| 5. Pareja 4 | F14–F16 | Vio un solo cono a 4,42 m y se acercó para ver mejor. Una pierna tapaba el otro cono. Vio la pareja y la cruzó. | Con un cono suelto no adivina: se acerca. |
| 6. Pareja 5 | F17–F25 | Dos cajas: MIEDO dos veces (frente a 49 cm y a 38 cm) y salió con el frente libre. ALINEAR a −38° con una caja a 0,33 m: no se corrió de lado, llegó al eje avanzando y girando (−7 cm). | MIEDO de la Tarea 8 con histéresis; caja cerca → fase «ir». |
| 7. ArUco | F26–F30 | ACOPLAR desde 3,55 m (20,6 s). CENTRAR: estaba +10 cm corrido y se corrió ~8 cm. ARRIMAR y LLEGO al recorrer 0,45 m. | Dos controles P; asimetría para el eje. |

| F11 · llega a la puerta inclinado (ALINEAR) | F12 · alineado, a +4 cm del eje |
|---|---|
| ![F11](../Corrida_30nov_1701/fotos/nav_20261130_170135_11.jpg) | ![F12](../Corrida_30nov_1701/fotos/nav_20261130_170135_12.jpg) |
| **F21 · MIEDO por una caja a 38 cm** | **F28 · CENTRAR frente al ArUco a 0,65 m** |
| ![F21](../Corrida_30nov_1701/fotos/nav_20261130_170135_21.jpg) | ![F28](../Corrida_30nov_1701/fotos/nav_20261130_170135_28.jpg) |

**En qué se fue el tiempo:** CONOS 114 s (52 %), ALINEAR 32 s, IR_HACIA_PAREJA 29 s, ACOPLAR 21 s, MIEDO 8 s, BUSCAR 7 s, CENTRAR y ARRIMAR 8 s, ESPERA 1,5 s.

**Lo que muestra esta corrida:**

1. **La cámara decide:** todas las parejas se confirmaron con la cámara. El mapa solo ayudó a aceptar pedazos y a elegir hacia dónde ir.
2. **Pistas de menos a más:** pedazo → cono suelto → pareja. El robot se acerca a lo que ve hasta confirmar la pareja.
3. **La Tarea 8 sigue viva:** MIEDO resolvió las dos cajas antes de la pareja 5.
4. **El mecanum se usa donde sirve:** ALINEAR en la puerta (0,92 m de lado) y CENTRAR frente al ArUco (8 cm).
5. **Seguridad:** una protección de la Teensy paró el robot en el arranque, y con el botón siguió donde iba.

## 8. Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué decide la Pi y no la IdeaBoard? | El enunciado pone la navegación y los hitos visuales en la Raspberry Pi. La IdeaBoard hace solo la percepción. |
| ¿Cada cuánto decide el robot? | Diez veces por segundo. Una foto tarda de 5 a 8 ms. |
| ¿Por qué la estima usa la telemetría y no el comando? | El comando es lo que la Pi pide; la telemetría es lo que hacen las ruedas. |
| ¿Por qué prealimentación y no solo un PI? | Cada motor necesita de 100 a 130 de PWM para arrancar. Con solo el PI, la integral tardaba y la rueda iba a saltos. |
| ¿Cómo se sintonizó el PI? | Método lambda con el modelo de primer orden de cada rueda (K y τ medidos), λ = 0,30 s. |
| ¿Por qué los sensores están en servos? | El barrido amplía el rango: con 3 sensores, el robot ve de la derecha a la izquierda. |
| ¿Por qué el promedio con pesos 1/σ²? | El sensor que varía menos debe pesar más. σ sale de la Tarea 6. |
| ¿Por qué DEAMBULAR es 3b y MIEDO es 2a? | 3b: cruzado e inhibitorio, se aleja suave. 2a: directo y excitatorio, huye del estímulo. |
| ¿Por qué HSV y no BGR? | En HSV el color está separado del brillo. Con más o menos luz, el naranja sigue con el mismo H. |
| ¿Por qué el alto del cono y no el ancho? | El cono es angosto arriba y ancho abajo. El alto es mayor y da menos error. |
| ¿Cómo sabe qué dos conos son pareja? | Por la separación: 0,6 m ± 0,3 m. Elige la más cercana. Los conos de parejas cruzadas no cuentan. |
| ¿Cómo sabe que cruzó una pareja? | Por la estima: pasó el punto que está 35 cm después del centro. |
| ¿Qué hace si no ve nada? | EXPLORAR 3 s, BUSCAR una vuelta completa y otra vez EXPLORAR hacia donde dice el mapa. |
| ¿Por qué BUSCAR gira a tramos? | Girando seguido, la foto sale movida y casi no arma parejas. Quieto 0,4 s, la foto sale nítida. |
| ¿Para qué sirve ALINEAR? | En la puerta del F3-03 llegaba con 45° a 55° de inclinación y tocaba los conos. |
| ¿Qué pasa si alguien para el robot con el botón? | Pasa a ESPERA. Con el botón otra vez, sigue hacia la misma pareja. |
| ¿Por qué se detiene a 0,65 m del ArUco? | Más cerca, el ArUco sale por arriba de la foto. Después ARRIMAR avanza recto. |
| ¿Cómo sabe que llegó? | Los IR lo frenan frente a la pared, o recorre 0,45 m en ARRIMAR. |

## 9. La versión de hoy

La versión de la presentación es la de `Versiones_presentacion/2_solo_B/`. Respecto a la corrida del 30 nov tiene:

- ALINEAR se corre hasta pasar el eje (antes paraba 4 cm antes).
- `--corregir`: ya alineado, mira quieto con la cámara y se corre al centro de la pareja.
- En ALINEAR, una vista de «un cono entero y un pedazo» ya no cambia el centro (en la corrida del 30 nov lo corrió ~16 cm).
- `--corregir` usa la separación medida de los conos (50 o 66 cm), no 66 cm fija.
- Cada corrida guarda su carpeta con el CSV, las fotos, la copia de la terminal y el informe en PDF.

```
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

En la Pi: `navegacion.py` `99eebd01` y `parejas.py` `968fba76`. Si `--corregir` hace algo raro, se quita del comando. Si choca mucho con los conos, se usa la versión 3.

## 10. La máquina de estados con `--corregir`

**Idea general.** `--corregir` no agrega estados. Los estados y las transiciones son los mismos del diagrama de la sección 6: CONOS → ALINEAR → CONOS. Lo nuevo pasa **dentro de ALINEAR**. Antes, el robot se corría de lado hasta donde la estima decía que estaba el eje y cruzaba. Ahora, después de correrse, se queda quieto, mira los conos con la cámara y, si el centro de la pareja no le queda enfrente, se vuelve a correr de lado. Son las fases 4 (verificar) y 5 (corregir) del diagrama.

![Fases de ALINEAR con --corregir](alinear_con_corregir.png)

| | Corrida del 30 nov (sin `--corregir`) | Versión de hoy (con `--corregir`) |
|---|---|---|
| Fases de ALINEAR | mirar, girar, lado, salir | mirar, girar, lado, **verificar, corregir**, salir |
| Hasta dónde se corre de lado | paraba 4 cm antes del eje | hasta llegar al eje o pasarlo |
| Quién dice que ya está centrado | solo la estima | la estima y después la cámara |
| Si la cámara ve un solo cono | no se usaba | el centro está a media separación del cono: 25 cm con conos a 50 cm, 33 cm con conos a 66 cm |
| Cuánto corrige | no corregía | 2 veces como máximo, hasta 30 cm cada vez |
| Al terminar | vuelve a CONOS y cruza por el eje | igual |

**Cómo encuentra el centro la cámara** (`centroVisto()`, líneas 841–867):

1. Durante los 0,5 s quieto guarda dónde ve los conos en cada foto.
2. Si en una foto ve dos conos separados como la pareja (±25 cm), el centro es el punto medio entre los dos.
3. Si solo ve un cono, el centro está a media separación de ese cono, del lado donde ALINEAR esperaba la pareja.
4. Con varias fotos, toma el valor del medio, para que una foto mala no mueva el centro.

Ejemplo: después de correrse de lado, la cámara solo ve el cono izquierdo, 30 cm a la izquierda del robot. Al mirar, ALINEAR midió una separación de 50 cm, así que el centro puede estar en 30 − 25 = 5 cm o en 30 + 25 = 55 cm. Escoge 5 cm porque es lo más cerca de donde lo esperaba. Como 5 cm es 3 cm o más, se corre 5 cm a la izquierda y vuelve a verificar.

> **NOTA:** Si se quita `--corregir` del comando, ALINEAR funciona como el 30 nov: después de la fase «lado» va directo a «salir» (la línea gris punteada del diagrama).

> **Para decir:** «Los estados no cambian; cambia lo que pasa adentro de ALINEAR». «Con `--corregir`, el robot no confía solo en la estima: se queda quieto, mira con la cámara y, si el centro está a 3 cm o más, se vuelve a correr de lado». «Si solo ve un cono, usa la separación que midió al alinearse».
