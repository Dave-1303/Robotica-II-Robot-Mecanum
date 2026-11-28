# 3. Máquina de estados del proyecto

Archivos (carpeta `Navegacion/`, corren en la Raspberry Pi 4):

- **`navegacion.py`** (753 líneas): la máquina de estados, la posición por estima, la comunicación con la IdeaBoard y el registro.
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

## El ciclo principal: `main()` (líneas 633–749)

Diez veces por segundo (`T_CICLO = 0.1`, línea 45):

1. Lee lo que llegó por el USB de la IdeaBoard (línea 669).
2. Si llegó una matriz nueva, calcula los estímulos para DEAMBULAR y MIEDO (líneas 671–673). Desde el 27 nov, el frente es el más cercano de esa matriz y la anterior (líneas 674–678; ver MIEDO).
3. Toma una foto y busca conos y la pareja; el ArUco lo busca solo en el último tramo (líneas 680–690). Con `--seguir`, los conos de las parejas ya cruzadas no cuentan y el ArUco se busca en todos los estados menos CONOS.
4. La máquina de estados decide qué hacer: `maq.paso()` (línea 692).
5. Manda `vx,vy,w`; solo si cambió o cada 0,5 s (línea 694; función `mandar`, líneas 582–589).
6. Actualiza la posición por estima con las velocidades medidas (líneas 696–705).
7. Con `--ver`, muestra la imagen de la cámara en una ventana (líneas 711–714).
8. Escribe una fila en el registro y guarda una foto si cambió de estado (líneas 716–733).

## Los estados

Hay dos modos:

- **`--seguir`, el de la presentación.** No usa la ruta: va a la pareja más cercana que no ha cruzado, la cruza y busca la siguiente girando en su lugar (estado BUSCAR), hasta que ve el ArUco. Lo propuso David y se acordó en la reunión del 27 nov.
- **Ruta, de respaldo** (sin `--seguir`). Sigue los puntos del croquis por estima y solo acepta la pareja que está donde dice la ruta.

Los dos usan los mismos MIEDO y ACOPLAR, la misma seguridad y el mismo ciclo principal. Cambian DEAMBULAR y CONOS, y BUSCAR solo existe en `--seguir`.

### Modo `--seguir` (el de la presentación)

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> DEAMBULAR: boton (HABILITADO) y primera matriz
    DEAMBULAR --> CONOS: ve una pareja no cruzada a menos de 4,5 m
    BUSCAR --> CONOS: ve una pareja no cruzada a menos de 4,5 m
    CONOS --> BUSCAR: la cruzo
    CONOS --> DEAMBULAR: la perdio mas de 2 s (a mas de 1 m)
    CONOS --> MIEDO: obstaculo antes de la pareja
    DEAMBULAR --> MIEDO: frente a menos de 50 cm
    MIEDO --> DEAMBULAR: frente a mas de 60 cm, o 3 s girando con al menos 50 cm
    DEAMBULAR --> BUSCAR: 3 s sin ver parejas
    BUSCAR --> DEAMBULAR: una vuelta (13 s) sin ver nada
    DEAMBULAR --> ACOPLAR: no ve parejas y ve el ArUco a menos de 3 m
    BUSCAR --> ACOPLAR: no ve parejas y ve el ArUco a menos de 3 m
    ACOPLAR --> DEAMBULAR: pierde el ArUco mas de 2 s
    ACOPLAR --> LLEGO: alineado 5 ciclos seguidos
```

Igual que en el otro modo, **desde cualquier estado**, si la Teensy se detiene (botón, IR o falla), pasa a ESPERA y manda 0,0,0. Si estaba en CONOS, recuerda dónde estaba la pareja para buscarla de ese lado al volver (líneas 253–258).

| Estado | Qué hace | Entra cuando | Sale cuando | Líneas |
|---|---|---|---|---|
| **ESPERA** | Quieto | Al empezar, o si la Teensy se detiene | La Teensy dice `ESTADO,HABILITADO` y ya llegó una matriz | 253–268 |
| **DEAMBULAR** | Braitenberg 3b (Tarea 8). Si antes vio otra pareja, gira hacia donde la vio | Viene de ESPERA, MIEDO, CONOS (si perdió la pareja), BUSCAR o ACOPLAR | Ve una pareja → CONOS; obstáculo → MIEDO; ve el ArUco → ACOPLAR; 3 s sin ver nada → BUSCAR | 407–416 y 461–467 |
| **BUSCAR** | Gira en su lugar a 30 °/s hacia donde vio otra pareja por última vez; si no vio ninguna, a la izquierda | Cruzó una pareja, o pasó 3 s en DEAMBULAR sin ver nada | Ve una pareja → CONOS; ve el ArUco → ACOPLAR; una vuelta sin ver nada → DEAMBULAR, hacia donde iba al cruzar la última pareja | 378–381, 417–428 y 468–469 |
| **MIEDO** | Igual que en el modo ruta | Algo en el camino a menos de 50 cm | Libre a más de 60 cm, o 3 s girando con al menos 50 cm | 429–435 y 470–472 |
| **CONOS** | Va al centro de la pareja y la cruza. No corrige la estima. Si ve otra pareja, la recuerda para después | Ve una pareja no cruzada a menos de 4,5 m y todavía no ha cruzado `N_PAREJAS` | La cruzó → BUSCAR; la perdió más de 2 s a más de 1 m → DEAMBULAR; obstáculo antes de la pareja → MIEDO | 370–376, 436–453 y 473–476 |
| **ACOPLAR** | Igual que en el modo ruta | No ve ninguna pareja y ve el ArUco a menos de 3 m. Después de la última pareja ya no busca parejas | 5 ciclos seguidos alineado → LLEGÓ; si lo pierde más de 2 s → DEAMBULAR | 454–459 y 477–478 (`acoplar`, 345–359) |
| **LLEGÓ** | Quieto | Se acopló. En este modo no hay llegada por estima | — | 259–260 |

Cómo hace cada cosa, y qué evita que se devuelva por una pareja ya cruzada, está en «Modo `--seguir`, en detalle», más abajo.

### Modo ruta (respaldo)

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> DEAMBULAR: boton (HABILITADO) y primera matriz
    DEAMBULAR --> MIEDO: frente a menos de 50 cm
    MIEDO --> DEAMBULAR: frente a mas de 60 cm, o 3 s girando con al menos 50 cm
    DEAMBULAR --> CONOS: ve la pareja esperada a menos de 2,5 m
    CONOS --> DEAMBULAR: la cruzo (siguiente punto) o la perdio
    CONOS --> MIEDO: obstaculo antes de la pareja
    DEAMBULAR --> ACOPLAR: ultimo tramo y ve el ArUco a menos de 3 m
    ACOPLAR --> DEAMBULAR: pierde el ArUco mas de 2 s
    ACOPLAR --> LLEGO: alineado 5 ciclos seguidos
    DEAMBULAR --> LLEGO: llega a la base por estima sin ver el ArUco
```

Además, **desde cualquier estado**, si la Teensy se detiene (botón, IR o falla), la máquina pasa a ESPERA y manda 0,0,0. Al volver a habilitarla, sigue con el mismo punto de la ruta (líneas 253–258).

| Estado | Qué hace | Entra cuando | Sale cuando | Líneas |
|---|---|---|---|---|
| **ESPERA** | Quieto. La primera vez, la estima arranca en el Inicio (0, 0, 0°). | Al empezar, o si la Teensy se detiene | La Teensy dice `ESTADO,HABILITADO` y ya llegó una matriz | 253–268 |
| **DEAMBULAR** | Avanza con Braitenberg 3b (se aleja suave de los obstáculos) **y** gira hacia el siguiente punto de la ruta | Viene de ESPERA, MIEDO, CONOS o ACOPLAR | Ver la tabla de transiciones | 276–291 y 326–332 |
| **MIEDO** | Gira en su sitio a ~29 °/s, en un sentido que decide al entrar | Algo en el camino a menos de 50 cm (antes 40) | Camino libre a más de 60 cm, o 3 s girando con al menos 50 cm | 292–298 y 333–335 |
| **CONOS** | Va al centro de la pareja con la cámara y la cruza; de cerca corrige la estima | Ve la pareja que toca, a menos de 2,5 m y cerca de donde dice la ruta | La cruzó, o la perdió más de 2 s estando a más de 1 m | 299–317 y 336–340 |
| **ACOPLAR** | Se centra con el ArUco y se acerca hasta 0,65 m (desde el 27 nov sin moverse de lado) | Último tramo y ve el ArUco a menos de 3 m | 5 ciclos seguidos alineado → LLEGÓ; si lo pierde más de 2 s → DEAMBULAR | 318–323 y 345–359 |
| **LLEGÓ** | Quieto | Se acopló, o llegó a la base por estima | — | 259–260 |

MIEDO y ACOPLAR son iguales en los dos modos. DEAMBULAR y CONOS se explican aquí para el modo ruta; lo que cambia con `--seguir` está en «Modo `--seguir`, en detalle».

### DEAMBULAR, en detalle

- **Parte de la Tarea 8** (`comportamientos.py`, líneas 73–79). Braitenberg 3b, cruzado e inhibitorio:
  - cada lado tiene una «rueda virtual»: `vIzq = 150 − 120·sDer` y `vDer = 150 − 120·sIzq` (mm/s);
  - `s` es el estímulo de cada lado: 0 si lo más cercano está a 100 cm o más, 1 si está a 50 cm o menos. Se multiplica por sin(ángulo), así lo que está justo al costado no cuenta (`calcularEstimulos`, líneas 51–78);
  - de las dos ruedas se saca `vx = (vIzq + vDer)/2` y `w = (vDer − vIzq)/360 mm`, pasado a grados/s.
- **Parte nueva: ir hacia el siguiente punto** (`navegacion.py`, líneas 328–331).
  - Se calcula cuánto le falta girar para mirar al punto (`errorRumbo`, líneas 189–192) y se suma un giro de 1 °/s por cada grado de error, máximo 40 °/s.
  - Si el punto no está al frente, avanza menos: `vx · cos(error)`. Con 90° o más de error, gira sin avanzar.
  - Al salir de MIEDO, durante 2 s no apunta al punto (`T_SIN_DESTINO_S`, línea 72), para que primero se aleje del obstáculo, como en la Tarea 8.
- **Transiciones** (líneas 276–291), en este orden:
  1. algo en el camino a menos de 50 cm → MIEDO;
  2. el punto actual es de conos y ve la pareja esperada → CONOS;
  3. el punto actual es la base y ve el ArUco a menos de 3 m → ACOPLAR;
  4. llegó al punto por estima (a menos de 20 cm, o ya lo pasó) → siguiente punto (`alcanzado`, líneas 194–200).

### MIEDO, en detalle

Es el de la Tarea 8, igual (`comportamientos.py`, líneas 82–91):

- **«En el camino»** quiere decir dentro de una franja del ancho del robot más 5 cm de cada lado (±18 cm), mirando hacia adelante (`comportamientos.py`, líneas 54–59). Así una caja al lado no lo hace frenar.
- **Sentido de giro** (se decide al entrar, `elegirSentidoMiedo`):
  - si un lado tiene claramente más estímulo (diferencia ≥ 0,3), gira hacia el otro (Braitenberg 2a);
  - si los dos lados están parejos, gira hacia la mitad con más espacio libre.
- Gira en su sitio a ~29 °/s (`vx = 0`), siempre hacia el mismo lado hasta salir.
- Se queda al menos 0,7 s (una pasada de la matriz). Después de 3 s girando (~90°) se conforma con 50 cm libres, para no dar vueltas en las esquinas.
- **Cambio del 27 nov (umbrales y frente):** entra con menos de **50 cm** y sale con más de **60** (antes 40 y 50; `comportamientos.py`, líneas 25–28). En las pruebas con cajas se vio que el frente sale bien **una matriz sí y otra no**: en uno de los dos sentidos del barrido lo que mide el ToF no cae en la franja del camino. Entonces el frente se revisa bien cada ~1,4 s, y en ese rato el robot avanza 10–15 cm; con 40 cm entraba a MIEDO con la caja a 27–30 cm. Además, el frente que se usa es **el más cercano de las dos últimas matrices** (`navegacion.py`, líneas 671–678), para que no salga de MIEDO con la pasada que no ve la caja (eso daba MIEDO repetidos y zigzag). Con las lecturas reales de esas pruebas, ahora habría entrado a 41 y 49 cm. Falta probarlo en el robot, y la causa de fondo está en Percepción (documento 5).

### CONOS, en detalle

- **Entrar** (líneas 280–284): la pareja tiene que estar a menos de 2,5 m (más lejos la distancia no es confiable) y a menos de 2 m de donde la ruta dice que está (`parejaEsperada`, líneas 210–215). Así no se confunde con la pareja siguiente.
- **Hacia dónde va:** a un punto 35 cm **después** del centro de la pareja, para que al girar después los conos ya queden atrás (`puntoDeCruce`, líneas 234–240).
- **Cómo se mueve** (líneas 336–340):
  - si ve la pareja, apunta con la cámara: `w = 1,5 × ángulo` de la pareja;
  - si ya no la ve (de cerca los conos se salen de la imagen), sigue por estima;
  - va a 150 mm/s, y a 100 mm/s con la pareja a menos de 1 m.
- **Corrige la estima** con la pareja a menos de 1,5 m (líneas 305–306; ver «Cómo se ubica el robot»).
- **MIEDO dentro de CONOS** (líneas 308–313): solo si el obstáculo está **antes** de la pareja. Los conos mismos no lo disparan: el hueco de la puerta (~37 cm entre las bases de los conos) es casi igual a la franja de MIEDO (36 cm).
- **Salir:**
  - cruzó (llegó al punto de cruce o lo pasó) → siguiente punto (líneas 316–317);
  - la perdió más de 2 s y la última vez estaba a más de 1 m → DEAMBULAR (líneas 314–315). Si la vio a menos de 1 m, la cruza aunque la pierda.

### ACOPLAR, en detalle (`acoplar`, líneas 345–359)

- `w` centra el ArUco en la imagen: 1 °/s por grado, máximo 20 °/s.
- `vx` se acerca hasta que la cámara queda a 0,65 m del ArUco (`D_ACOPLE_M`, línea 90; antes 0,30): 300 mm/s por metro de error, máximo 100 mm/s. El ArUco del F3-03 llega hasta 24,5 cm del piso; con fotos de la cámara del robot a 0,8, 0,7, 0,6 y 0,5 m, se detecta hasta ~0,58 m (con 1–2 cm de error en la distancia) y a 0,5 m ya sale cortado por arriba. Si se acercara más, lo perdería y volvería a DEAMBULAR.
- `vy` lo enderezaba de lado con la asimetría de los bordes (líneas 352–353). **Plan B (27 nov):** como de lado el robot no arranca, `VY_AR_MAX = 0` (línea 97; antes 60), así que `vy` siempre es 0 (documento 1).
- Si está alineado (distancia ±3 cm y ángulo ±3°) durante 5 ciclos seguidos → LLEGÓ. La asimetría ya no se pide: `TOL_ASIM = 1.0` (línea 99; antes 0,01), porque sin moverse de lado no se puede corregir.
- Si deja de ver el ArUco, se queda quieto; si pasan más de 2 s, vuelve a DEAMBULAR.

## Cómo se ubica el robot («el mapeo»)

No se arma un mapa de obstáculos. Lo que hay es una **ruta de puntos con coordenadas**, la **posición por estima** y **correcciones con los hitos** (parejas de conos y ArUco). Es lo que permite la sección 8 del enunciado: si ve un cono puede corregir la orientación, y al cruzar una pareja puede reiniciar su posición con el croquis.

### 1. La ruta (`RUTA`, líneas 52–61)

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

**Son aproximados:** el croquis no está a escala, solo sirven sus cotas. Hay que medirlos en el TEC. Para probar en la casa está `RUTA_CASA` (líneas 64–67): una pareja a 1,5 m y la base a 3 m.

### 2. La estima (clase `Estima`, líneas 127–144)

- La Teensy manda cada 50 ms las velocidades del robot calculadas con los encoders (`vx_est`, `vy_est`, `w_est`).
- `mover()` (líneas 134–139) las va sumando: con el rumbo a mitad del paso, convierte la velocidad del robot a coordenadas del Inicio y la multiplica por el tiempo.
- Si no llegan velocidades medidas, usa lo que se mandó (líneas 704–705).
- **Error medido en el robot (27 nov, pasillo de la casa, 2,8 m con una pareja de por medio):** la estima dijo 2,84 m y −12,6°; con cinta dio ~2,8 m y en una foto desde arriba el robot quedó girado ~11–12°. O sea, unos 4 cm y 1°. Es aproximado (la cinta se midió a ojo y la pareja corrigió la estima en el camino). En la simulación se había probado con 3–5 % de error en distancia y 0,2–0,5 °/s en el giro. El error se acumula con la distancia, y por eso hacen falta las correcciones.

### 3. Corrección con las parejas (`corregirConPareja`, líneas 217–232)

Solo con la pareja a menos de 1,5 m (de lejos la distancia es menos precisa):

- **Rumbo:**
  - se supone que la línea entre los dos conos es perpendicular al tramo por el que llega el robot (`lineaPareja`, líneas 202–208); si no lo es, se pone su ángulo como cuarto valor en `RUTA`;
  - la cámara mide el ángulo de esa línea visto desde el robot;
  - la diferencia entre los dos da hacia dónde mira el robot;
  - si eso difiere más de 45° de la estima, no se usa la pareja (ni para el rumbo ni para la posición).
  - **Desde el 27 nov el rumbo ya no se corrige** (`K_CORR_TH = 0`, línea 85; antes 0,3). En el F3-03 el piso brilla, y el reflejo justo debajo de un cono sale tan rojo como el cono, así que se pega a su base: ese cono parece unos 11 cm más cerca que el otro y la línea entre los dos sale torcida ~10°. Corregir el rumbo con eso lo desviaba. El rumbo por encoders se desvió solo ~1° en 2,8 m en la casa, y en CONOS el robot se guía por la cámara, no por la estima. Para volver a usarlo, se pone `K_CORR_TH` en 0,3.
- **Posición** (se sigue corrigiendo): el centro de la pareja está donde dice la ruta. Restando lo que mide la cámara (girado al marco del Inicio), sale dónde está el robot. La distancia al centro de la pareja es el promedio de los dos conos, así que se afecta poco por el reflejo.
- La corrección no se aplica de golpe: en cada foto la estima se acerca un 30 % a lo que dice la pareja (`K_CORR = 0.3`, línea 85). Así una foto mala no la desordena.

### Otras opciones de mapeo (para discutir)

- **Mapa de obstáculos en cuadrícula** (guardar la matriz de la IdeaBoard en un mapa): necesita saber muy bien la posición, gasta más CPU y no hace falta para una ruta fija. Hoy la matriz solo se usa para reaccionar (DEAMBULAR y MIEDO).
- **Solo la secuencia de parejas, sin coordenadas:** más simple, pero el robot no sabría hacia dónde buscar la siguiente pareja ni cuándo girar en las esquinas. Desde el 27 nov se puede probar con `--seguir`, que busca la pareja siguiente girando en su lugar (ver la sección que sigue).

## Modo `--seguir`, en detalle

En la primera corrida en el F3-03, desde la pareja de la puerta, el robot sí veía la pareja siguiente, pero como no estaba donde decía la ruta, la ignoró. La ruta real todavía no se ha medido, así que David propuso no usar las coordenadas: el robot va a la pareja más cercana que ve, la cruza y busca otra, hasta encontrar el ArUco. Se corre con `--seguir`; sin esa opción todo funciona igual que antes.

El código está en `pasoSeguir` y sus funciones (líneas 361–479), con las constantes en las líneas 102–112. En `main()` (líneas 683–690) se quitan los conos de las parejas ya cruzadas antes de buscar la pareja.

- **DEAMBULAR:** el de la Tarea 8. Si antes vio otra pareja, gira hacia donde la vio. Si en 3 s no ve nada, pasa a BUSCAR (`T_AVANZAR_S`).
- **BUSCAR (nuevo):** gira en su lugar a 30 °/s (`W_BUSCAR`, casi lo mismo que MIEDO) hacia el lado donde vio otra pareja por última vez; si no vio ninguna, a la izquierda. Si en una vuelta (13 s) no ve nada, vuelve a DEAMBULAR, apuntando a un punto 3 m después de la última pareja, en la dirección en que la cruzó. Como siempre se mueve, no se queda quieto más de 1 minuto.
- **CONOS:** igual que antes, pero sin corregir la estima (no hay croquis). Acepta parejas hasta 4,5 m (`D_SEGUIR_M`; en el F3-03 se vieron a 3,4–4,3 m). Si en el camino ve otra pareja a más de 1 m de la que sigue, la recuerda para después. Al cruzar guarda dónde quedó la pareja y pasa a BUSCAR.
- **MIEDO y ACOPLAR:** iguales.

Para que no se devuelva por una pareja que ya cruzó:

- **Parejas cruzadas:** la estima guarda el centro de cada pareja cruzada, y los conos a menos de 0,8 m de esos centros no cuentan (`R_CRUZADA_M`).
- **Cuántas parejas hay:** después de cruzar `N_PAREJAS` (5 en el croquis; desde la puerta del F3-03 son 3, con `--parejas 3`) ya no busca parejas, solo el ArUco. En la simulación esto hizo falta: con una estima mucho peor que la medida (8 % en distancia y 1 °/s de deriva), sin este límite el robot volvía a cruzar parejas viejas después de la última.
- **Primero la pareja:** en CONOS no se busca el ArUco, así que no se salta la última pareja por ir a la base.

Simulación en la PC (27 nov; sin obstáculos ni paredes, cámara de ±31°): con las 3 parejas del laboratorio las cruzó en orden y acopló en unos 2 min; con la ruta completa del croquis (5 parejas, con la esquina del pasillo) también, en unos 3,3 min, incluso con la estima mala. Falta probarlo en el robot.

### Lo que se decidió en la reunión (27 nov)

En la reunión con César se llegó a lo mismo: con la ruta y sus coordenadas el robot llegaba a donde «deberían estar» los conos, no los encontraba ahí y se iba a buscarlos a otro lado. Es mejor que no sepa dónde están, que reconozca las parejas (par 1, par 2, par 3), pase entre ellas y al final acople con el ArUco. También se habló de que DEAMBULAR, después de cruzar, solo gire buscando, que es lo que hace BUSCAR. Por eso **`--seguir` es el modo para la presentación**; la ruta con coordenadas queda de respaldo.

En la reunión también se dijo que la salida es **desde el pasillo, donde están los conos**, y no desde el aula. Hay que confirmarlo y contar cuántas parejas quedan desde ahí, porque ese número va en `--parejas`.

### Primera prueba en el robot (27 nov, 16:06, `nav_20261127_160639`)

Se puso el robot frente a la pareja de la puerta del F3-03, a ~1,15 m, con `--seguir --parejas 3`. No pasó de la primera pareja:

1. Antes de arrancar ya veía la pareja (1,14 m, −7°), pero solo a ratos: muchas veces salía `conos=2 par=-`, o sea que veía los dos conos y no los aceptaba como pareja.
2. Al arrancar entró a CONOS y la pareja volvió a desaparecer por 2 s. Como estaba a más de 1 m, salió con «se perdio la pareja».
3. Tomó otra pareja a 3,52 m, giró a la derecha y la perdió. Después entró a MIEDO por algo a 48 cm (posiblemente el marco de la puerta) y quedó mirando hacia atrás.
4. BUSCAR sí funcionó: girando volvió a encontrar la pareja de la puerta, pero ya llegaba de lado.
5. El IR 1 lo frenó tres veces cerca de los conos (`INTERRUMPIDO,IR,1`). Al inicio estaban activos los dos (`ESTADO,DETENIDO,IR,3`).

### Lo que falta, en orden

1. **Ver por qué la pareja aparece y desaparece.** Revisar las fotos de ese registro (cada cono sale con su distancia) o correrlo quieto con `--ver` frente a la pareja. Si los dos conos salen con distancias muy distintas, la separación queda fuera de 0,30–0,90 m y no se acepta la pareja.
2. **Comprometerse a cruzar desde más lejos.** Hoy, si pierde la pareja a más de 1 m, la abandona (`D_COMPROMISO_M = 1.0` y `T_PERDIDA_S = 2.0`, líneas 81–82). Propuesta: en `--seguir`, desde 1,5 m, seguir hacia el centro por la estima. Sin hacer.
3. **Ajustar el IR 1** (pin 22 de la Teensy) para que no frene al pasar junto a los conos ni vea el piso brillante del F3-03.
4. **Confirmar la salida y el número de parejas** para `--parejas`.
5. **Batería.** Con la LiPo y el PowerBoost a los motores les llegan ~3 V y salen fallas de locomoción (`PWM_ALTO_SIN_ENCODER`, `SENTIDO_ENCODER`). El plan de 7,4 V está en el documento 1. Antes de cambiarla hay que preguntarle al profe (le dijo a César que dejara la batería que él dio) y quitar los puentes VMS–5V de los drivers.
6. **Correr la ruta completa con `--seguir`** y guardar los registros y fotos para el informe y el video.

## Seguridad

- Si la Teensy se detiene (botón, IR o falla), la Pi pasa a ESPERA y manda 0,0,0 (líneas 253–258).
- Los IR de la Teensy frenan el robot por sí solos si algo queda a pocos centímetros, aunque la Pi siga mandando.
- Al terminar (Ctrl+C, `pkill` o si se cae el SSH) siempre manda 0,0,0 (líneas 645–647 y 740–743).
- Con `--seco` hace todo, pero no mueve los motores (línea 584).
- **Ojo al arrancar:** si la Teensy ya estaba habilitada de antes, el programa arranca solo en cuanto llega la primera matriz, sin esperar el pulsador. Antes de correrlo, revisar que diga `ESTADO,DETENIDO,...` (LED naranja de la Teensy apagado); si no, apretar el pulsador una vez.

## Cómo se corre y qué guarda

```bash
cd ~/Navegacion
python3 navegacion.py --seco --casa   # prueba sin motores, con la ruta corta de la casa
python3 navegacion.py --casa          # ruta corta, moviéndose
python3 navegacion.py                 # ruta del TEC
python3 navegacion.py --casa --ver    # igual, mostrando la cámara (desde la Terminal del VNC)
python3 navegacion.py --seguir --parejas 3              # sin ruta: de pareja en pareja (desde la puerta del F3-03)
python3 navegacion.py --seco --seguir --parejas 3 --ver # lo mismo sin motores y con la cámara
```

- Se arranca con el **pulsador del robot** (el de arranque y paro). **El botón blanco de la Teensy no**: ese es para grabar programas y deja la Teensy en «modo de grabar».
- `--ver` abre una ventana con lo que ve la cámara (líneas 29–30 y 635–637). Hay que correrlo desde la Terminal del escritorio de la Pi por VNC; por SSH sale con un aviso. Con la ventana, los ciclos tardan 11–40 ms. En la presentación se corre sin `--ver` y con el VNC cerrado.
- No abrir miniterm en `/dev/ttyUSB0` mientras corre `navegacion.py`: los dos leen el mismo puerto y sale `SerialException ... multiple access on port`.
- Guarda `registros/nav_<fecha>.csv` con una fila por ciclo: tiempo, estado, punto, x, y, rumbo, comando, distancia al frente, estímulos, conos, pareja, ArUco, ms por ciclo y avisos (líneas 598–625).
- También guarda una foto en cada cambio de estado, con lo que vio (máximo 60).

## Qué está probado y qué no

- **Probado en la Pi:** la visión (documento 2) y la conexión Pi → IdeaBoard → Teensy (`prueba_ideaboard.py`).
- **Probado en el robot (27 nov, pasillo de la casa; detalle en el documento 5):**
  - `--seco --casa`: los estados cambian bien (ESPERA → DEAMBULAR → CONOS), el pulsador lo detiene y lo vuelve a arrancar, y cada ciclo tarda 6–13 ms (11–40 con `--ver`);
  - `--casa` con una pareja: hace todo el recorrido (CONOS, cruza, DEAMBULAR, LLEGÓ por estima);
  - `--casa` con tres cajas (una tapando el camino antes de la pareja, otra después y otra a un lado): las esquivó sin tocarlas y llegó, pero frente a la segunda hizo zigzag (por eso el cambio de MIEDO de arriba).
- **Probado solo en simulación** (`simulacion_navegacion.py`, un programa en la PC de David que no está en el repo; usa el croquis, obstáculos y error en la estima):
  - en 6 de 6 corridas cruzó las 5 parejas a menos de 3 cm del centro y se acopló en unos 4 minutos;
  - en casos más difíciles apareció lo siguiente:
    - con 0,5 °/s de error en el giro, pasa a menos de 15 cm de un cono de las parejas 3 y 5;
    - con −3 % en distancia y −0,5 °/s, se pierde después de la pareja 3;
    - sin paredes, termina lejos de la base.
- **Falta probar en el robot:**
  - [x] `--seco --casa`: que cambien los estados y que cada ciclo tarde menos de 100 ms.
  - [x] `--casa` en el pasillo con una pareja (sin ArUco) y con cajas.
  - [ ] El cambio de MIEDO (50/60 cm y el frente de dos matrices).
  - [x] ACOPLAR con el ArUco real (27 nov, F3-03: LLEGÓ a 0,64 m del ArUco, 1,6°).
  - [ ] `--seguir` desde la puerta del F3-03: primera prueba el 27 nov, no pasó de la primera pareja (ver la sección de `--seguir`).
  - [ ] La ruta del TEC, con las medidas reales.

## Pendientes y cosas para decidir

- **Plan B:** hecho el 27 nov (ACOPLAR sin `vy`).
- **Velocidades mínimas.** DEAMBULAR puede bajar hasta 30 mm/s cerca de obstáculos (en las pruebas con cajas bajó a 37–62 mm/s), y ACOPLAR también va muy lento al final. Hacia adelante, por debajo de ~80 mm/s las ruedas se paran a ratos (documento 1). Propuesta: si `vx` sale entre 0 y 80, mandar 80 o mandar 0. Sin hacer.
- **ESCAPE** (estaba en el diagrama de César): no está programado. Hoy el reflejo de seguridad lo hacen los IR de la Teensy.
- **Medir la ruta en el TEC** y poner los puntos reales en `RUTA`. Con `--seguir` ya no hace falta para la presentación (solo saber cuántas parejas hay); sirve si se quiere usar la ruta de respaldo. En el F3-03 ya están los conos, las cajas de obstáculos y el ArUco de la presentación, así que se puede probar ahí antes del 2 dic.
