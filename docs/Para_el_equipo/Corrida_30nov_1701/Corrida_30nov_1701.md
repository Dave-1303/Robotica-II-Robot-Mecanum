# La corrida del 30 nov a las 17:01, paso a paso

Esta es la última corrida del 30 nov en el F3-03, la que salió perfecta: cruzó las cinco parejas y se estacionó frente al ArUco en **220 s**. El documento sigue la corrida de principio a fin. Usa el registro `nav_20261130_170135.csv` y las 30 fotos que el robot guardó, una en cada cambio de estado.

Sirve para contestar cuando el profe pregunte «¿y aquí qué estaba haciendo?»: cada paso dice qué vio el robot, a qué estado pasó, qué regla del código lo hizo cambiar y qué decir.

## El comando

```bash
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --centrar --rapido
```

El registro no guarda el comando. Este sale de la tabla de corridas del [documento 9](../09_Cambios_y_pruebas_del_30nov.md): todas las corridas de la tarde usaron `--seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista`, y esta agregó `--alinear --centrar --rapido`.

> **Ojo con la versión.** Esta corrida usó el código de las 17:01 (respaldo en `Proyecto/Respaldos/2026-11-30_1701_exito/`). La versión final del 1 dic tiene dos cosas más: `--corregir` (después de ALINEAR mira quieto y corrige con la cámara) y el arreglo del centro en ALINEAR. Los estados y las reglas son los mismos. Los números de línea de este documento son de la versión final, la del [manual STE](../Version_STE/0_LEEME.md).

## Cómo leer las fotos

Cada foto es lo que vio la cámara en el ciclo en que cambió el estado. La Pi dibuja encima lo que detectó (`vision.dibujar()`, `vision.py` líneas 128–145):

| Marca | Qué es |
|---|---|
| Rectángulo **verde** con un número | Un cono entero. El número es su distancia en metros. |
| Rectángulo **amarillo** | Un pedazo: algo naranja que no pasó como cono entero (tapado, cortado o muy lejos). Solo tiene ángulo. |
| Línea vertical **azul** | La pareja elegida: la columna de su centro. |
| Contorno **rojo** de un cuadro | El ArUco. |
| Texto abajo a la izquierda | El estado nuevo y la pareja que sigue (`P1` = la primera). |

## El recorrido

![Recorrido de la corrida según la estima](recorrido.png)

El dibujo es la **estima** del robot (capítulo 1 del manual), no una medida con cinta: es donde el robot creía estar. Los círculos con número son las fotos. Los círculos grises son las parejas del mapa `pista`: el robot no pasa exactamente por ellas, porque el mapa es solo una guía y la cámara decide.

## Resumen: todos los cambios de estado

El tiempo cuenta desde que se apretó el botón (el programa arrancó 43 s antes).

| t (s) | Foto | Cambio | Motivo que escribió el robot |
|---|---|---|---|
| 0,0 | F01 | ESPERA → EXPLORAR → CONOS | Teensy habilitada; pareja 1 a 3,12 m |
| 1,9 | F02 | CONOS → ESPERA | La Teensy se detuvo: `FALLA,PWM_ALTO_SIN_ENCODER,1` |
| 3,4 | F03 | ESPERA → IR_HACIA_PAREJA → CONOS | Botón otra vez; pareja 1 a 3,16 m |
| 26,0 | F04 | CONOS → BUSCAR | Cruzó la pareja 1; gira a la derecha |
| 28,4 | F05 | BUSCAR → IR_HACIA_PAREJA | Un pedazo a −29°, hacia donde dice el mapa |
| 30,4 | F06 | IR_HACIA_PAREJA → CONOS | Pareja 2 a 4,40 m (cono entero y pedazo) |
| 32,6 | F07 | CONOS → IR_HACIA_PAREJA | Pareja perdida |
| 34,0 | F08 | IR_HACIA_PAREJA → CONOS | Pareja 2 a 4,29 m (cono entero y pedazo) |
| 62,9 | F09 | CONOS → BUSCAR | Cruzó la pareja 2; gira a la izquierda |
| 64,8 | F10 | BUSCAR → CONOS | Pareja 3 a 2,61 m (cono entero y pedazo) |
| 70,8 | F11 | CONOS → ALINEAR | Pareja 3 a 1,30 m y +45° de la perpendicular |
| 84,8 | F12 | ALINEAR → CONOS | Alineada: de frente a la pareja, a +4 cm del eje |
| 95,5 | F13 | CONOS → BUSCAR | Cruzó la pareja 3; gira a la izquierda |
| 97,9 | F14 | BUSCAR → IR_HACIA_PAREJA | Un cono suelto a 4,42 m |
| 99,1 | F15 | IR_HACIA_PAREJA → CONOS | Pareja 4 a 3,95 m (cono entero y pedazo) |
| 126,8 | F16 | CONOS → BUSCAR | Cruzó la pareja 4; gira a la derecha |
| 126,9 | F17 | BUSCAR → IR_HACIA_PAREJA | Un pedazo a −31°, hacia donde dice el mapa |
| 132,3 | F18 | IR_HACIA_PAREJA → IR_HACIA_PAREJA | Un cono suelto a 3,02 m |
| 139,5 | F19 | IR_HACIA_PAREJA → MIEDO | Frente a 49 cm |
| 144,5 | F20 | MIEDO → IR_HACIA_PAREJA | Frente libre |
| 151,7 | F21 | IR_HACIA_PAREJA → MIEDO | Frente a 38 cm |
| 154,6 | F22 | MIEDO → IR_HACIA_PAREJA | Frente libre |
| 159,0 | F23 | IR_HACIA_PAREJA → CONOS | Pareja 5 a 1,88 m (cono entero y pedazo) |
| 163,1 | F24 | CONOS → ALINEAR | Pareja 5 a 1,29 m y −38° de la perpendicular |
| 181,7 | F25 | ALINEAR → CONOS | Alineada avanzando y girando, a −7 cm del eje |
| 191,1 | F26 | CONOS → BUSCAR | Cruzó la pareja 5; gira a la derecha |
| 191,2 | F27 | BUSCAR → ACOPLAR | ArUco 1 a 3,55 m |
| 211,8 | F28 | ACOPLAR → CENTRAR | ArUco alineado a 0,65 m |
| 214,7 | F29 | CENTRAR → ARRIMAR | Centrado frente al ArUco (+3 cm del eje) |
| 220,1 | F30 | ARRIMAR → LLEGO | Recorrió 0,45 m después de alinearse |

**En qué se fue el tiempo (220 s):**

| Estado | Tiempo | Qué hacía |
|---|---|---|
| CONOS | 114 s (52 %) | Ir a las parejas y cruzarlas |
| ALINEAR | 32 s | Acomodarse en la puerta (pareja 3) y en la pareja 5 |
| IR_HACIA_PAREJA | 29 s | Ir hacia pedazos, conos sueltos y la pareja perdida |
| ACOPLAR | 21 s | Acercarse al ArUco desde 3,55 m |
| MIEDO | 8 s | Dos cajas antes de la pareja 5 |
| BUSCAR | 7 s | Girar después de cada pareja |
| ARRIMAR y CENTRAR | 8 s | Estacionarse |
| ESPERA | 1,5 s | La parada por la falla del arranque |

Cada ciclo de la Pi tardó en promedio 38 ms y como máximo 81 ms: siempre cupo en los 100 ms del ciclo.

---

## Paso 1. El arranque y una falla de la Teensy (F01–F03)

| F01 · CONOS | F02 · ESPERA | F03 · CONOS |
|---|---|---|
| ![F01](fotos/nav_20261130_170135_01.jpg) | ![F02](fotos/nav_20261130_170135_02.jpg) | ![F03](fotos/nav_20261130_170135_03.jpg) |

**Qué pasó.** El robot arrancó ~3,1 m antes de la pareja de la rampa, mirándola. Al apretar el botón, en un mismo ciclo pasó de ESPERA a EXPLORAR y de EXPLORAR a CONOS: ya veía la pareja 1 (conos a 3,10 y 2,95 m; la línea azul es su centro).

A los 1,9 s, la Teensy se detuvo sola con `FALLA,PWM_ALTO_SIN_ENCODER,1`: la rueda 1 (delantera izquierda) tenía PWM alto y su encoder casi no contaba. La Pi pasó a ESPERA (F02). Se apretó el botón otra vez 1,5 s después, y el robot siguió hacia la misma pareja (F03).

**Por qué (el código).**
- La protección de la Teensy: PWM ≥ 327 y menos de 2 cuentas por periodo durante más de 0,75 s (`Locomocion_Final.ino`, líneas 243–253; manual, capítulo 2, sección 2.4.8).
- Teensy detenida → ESPERA, y la pareja queda recordada en `otra` (`paso()`, líneas 482–490).
- Al volver: con una pareja recordada, `retomarAvance()` elige IR_HACIA_PAREJA (líneas 328–338). En el mismo ciclo la vio y pasó a CONOS.

**Para el profe:** «Si la Teensy se detiene por el botón, un IR o una protección, el robot pasa a ESPERA y recuerda la pareja. Con el botón sigue donde iba».

> La falla salió una sola vez, en el arranque, con la rueda quieta. En las otras corridas de la tarde del 30 nov no aparece ninguna `FALLA`.

## Paso 2. La pareja 1 (F04)

![F04](fotos/nav_20261130_170135_04.jpg)

**Qué pasó.** En CONOS fue derecho a la pareja 1: 3,37 m en 22,6 s, con la velocidad de `--rapido` (180 mm/s). Al pasar 35 cm después del centro, la contó como cruzada y pasó a BUSCAR, girando a la **derecha**: es el primer lado de `--giros der,izq,izq,der,der`. En F04 ya no hay conos: se ve el pasillo y otro robot.

**Por qué (el código).**
- En CONOS: w = 1,5 · ángulo de la pareja y vx = v · cos(ángulo) (líneas 1281–1285).
- Cruzó cuando pasó el punto de cruce: el producto punto se volvió positivo (`cruzo()`, líneas 471–475).
- El lado de BUSCAR sale de `--giros` (`entrarBuscar()`, líneas 933–934).

**Para el profe:** «El punto de cruce está 35 cm después del centro de la pareja. Así, cuando gira para buscar la siguiente, los conos ya quedaron atrás».

## Paso 3. La pareja 2: un pedazo, la pareja y una pérdida (F05–F09)

| F05 · IR_HACIA_PAREJA | F06 · CONOS |
|---|---|
| ![F05](fotos/nav_20261130_170135_05.jpg) | ![F06](fotos/nav_20261130_170135_06.jpg) |
| **F07 · IR_HACIA_PAREJA** | **F08 · CONOS** |
| ![F07](fotos/nav_20261130_170135_07.jpg) | ![F08](fotos/nav_20261130_170135_08.jpg) |

**Qué pasó.**
- **F05:** mientras giraba, vio un pedazo de cono a −29° (a la derecha, en el borde de la foto). Estaba hacia donde el mapa dice que va la pareja 2. Dejó de girar y avanzó 1 m hacia él.
- **F06:** ya vio la pareja 2 a 4,40 m: un cono entero (verde, a la derecha) y uno como pedazo (amarillo). La línea azul está entre los dos. En la misma foto hay detecciones falsas: algo rojo en la camisa de una persona y el logo de Red Bull. No forman pareja: su separación no es de ~0,6 m y no están donde dice el mapa.
- **F07:** durante 2 s no armó la pareja (los dos conos salían como pedazos). Como estaba a más de 1 m, volvió a IR_HACIA_PAREJA hacia el último centro.
- **F08:** la volvió a ver a 4,29 m y siguió en CONOS: 4,56 m en 28,9 s por el pasillo, hasta cruzarla. Después, BUSCAR a la **izquierda** (F09).

**Por qué (el código).**
- Pedazo hacia el mapa: el pedazo más alineado con la pareja siguiente del mapa, a menos de 30° (`pedazoHaciaMapa()`, líneas 999–1006; `irHaciaPedazo()`, líneas 1008–1015).
- Cono entero y pedazo como pareja: solo si el centro queda a menos de 1,5 m de donde dice el mapa (`parejaConPedazo()`, líneas 982–997).
- Pareja perdida: más de 2 s sin verla y a más de 1 m → IR_HACIA_PAREJA (líneas 1232–1237).

**Para el profe:** «La cámara también detecta cosas rojas que no son conos, pero una pareja necesita dos conos a 0,6 m ± 0,3 m. Con un cono tapado, el mapa ayuda a confirmar que el pedazo es de la pareja que sigue».

## Paso 4. La pareja 3, la puerta del F3-03: ALINEAR (F09–F13)

| F09 · BUSCAR | F10 · CONOS |
|---|---|
| ![F09](fotos/nav_20261130_170135_09.jpg) | ![F10](fotos/nav_20261130_170135_10.jpg) |
| **F11 · ALINEAR** | **F12 · CONOS** |
| ![F11](fotos/nav_20261130_170135_11.jpg) | ![F12](fotos/nav_20261130_170135_12.jpg) |

**Qué pasó.**
- **F10:** a los 1,9 s de girar vio la pareja de la puerta a 2,61 m (un cono entero y un pedazo cortado por el borde) y pasó a CONOS.
- **F11:** a 1,30 m vio la pareja entera, pero muy de lado: un cono a 0,98 m y el otro a 1,49 m. El eje de la pareja estaba a +45° del frente del robot. Se detuvo a alinearse.
- **ALINEAR, 13,9 s:** miró quieto 0,8 s; giró ~50° a 20 °/s hasta quedar paralelo al eje; se corrió de lado a la **derecha** 0,92 m a 120 mm/s (vx = 0, vy = −120). En el lado, `w` solo mantenía el rumbo.
- **F12:** terminó «de frente a la pareja, a +4 cm del eje». Los dos conos se ven casi a la misma distancia (0,86 y 0,92 m): está derecho frente a la puerta. Volvió a CONOS y cruzó recto. Después, BUSCAR a la **izquierda** (F13).

**Por qué (el código).**
- Entra a ALINEAR con la pareja a 1,3 m o menos y más de 15° de inclinación (líneas 1224–1227).
- Las fases mirar, girar y lado (`alinear()`, líneas 773–831). El movimiento de lado es la ventaja del mecanum: vy sin girar.

> **Lo que se vio en esta corrida y se arregló el 1 dic:** mientras giraba, la cámara armó la pareja con «un cono entero y un pedazo», y esa vista corrió el centro ~16 cm a la izquierda. El robot quedó ~8 cm a la izquierda del centro real (para la estima, +4 cm). Pasó bien porque, al correrse, volvió a ver los dos conos y el centro se arregló. En la versión final esa vista ya no cambia el centro, y `--corregir` confirma con la cámara antes de cruzar (documento 9).

**Para el profe:** «En la puerta, el robot llegaba con 45° de inclinación y las ruedas tocaban los conos. ALINEAR gira paralelo al eje de la pareja y se corre de lado hasta el eje. Es el movimiento del mecanum».

## Paso 5. La pareja 4: un cono suelto (F13–F16)

| F13 · BUSCAR | F14 · IR_HACIA_PAREJA |
|---|---|
| ![F13](fotos/nav_20261130_170135_13.jpg) | ![F14](fotos/nav_20261130_170135_14.jpg) |
| **F15 · CONOS** | **F16 · BUSCAR** |
| ![F15](fotos/nav_20261130_170135_15.jpg) | ![F16](fotos/nav_20261130_170135_16.jpg) |

**Qué pasó.**
- **F14:** girando dentro del laboratorio vio un solo cono entero a 4,42 m (el otro estaba muy lejos o tapado). Fue hacia un punto 0,6 m antes de ese cono, para ver la pareja de más cerca.
- **F15:** 1,2 s después ya vio la pareja 4 a 3,95 m: un cono entero y un pedazo, porque la pierna de una persona tapaba parte del otro cono.
- CONOS: 4,33 m en 27,7 s hasta cruzarla. Después, BUSCAR a la **derecha** (F16): adelante hay una caja.

**Por qué (el código).**
- Cono suelto: el cono más cercano entre 0,9 y 4,5 m que no es de una pareja cruzada (`conoSuelto()`, líneas 949–964; `irHaciaCono()`, líneas 966–973).

**Para el profe:** «Con un solo cono, el robot no adivina dónde está el otro: se acerca para verlo. La pareja la confirma siempre la cámara».

## Paso 6. La pareja 5: dos cajas, MIEDO y ALINEAR con una caja cerca (F17–F25)

| F17 · IR_HACIA_PAREJA | F18 · IR_HACIA_PAREJA |
|---|---|
| ![F17](fotos/nav_20261130_170135_17.jpg) | ![F18](fotos/nav_20261130_170135_18.jpg) |
| **F19 · MIEDO** | **F20 · IR_HACIA_PAREJA** |
| ![F19](fotos/nav_20261130_170135_19.jpg) | ![F20](fotos/nav_20261130_170135_20.jpg) |
| **F21 · MIEDO** | **F22 · IR_HACIA_PAREJA** |
| ![F21](fotos/nav_20261130_170135_21.jpg) | ![F22](fotos/nav_20261130_170135_22.jpg) |

**Qué pasó.**
- **F17:** apenas entró a BUSCAR vio un pedazo a −31° (un cono detrás de la caja) y fue hacia él.
- **F18:** yendo al pedazo, vio un cono entero a 3,02 m entre las dos cajas y cambió de objetivo: va hacia el cono. El estado no cambia (IR_HACIA_PAREJA → IR_HACIA_PAREJA), solo el objetivo.
- **F19, MIEDO:** una caja quedó a 49 cm al frente. Los dos lados tenían estímulo 1,00, así que el sentido lo decidió la mitad más libre: giró a la derecha en su sitio.
- **F20:** a los 5 s el frente estaba libre (más de 60 cm) y volvió a IR_HACIA_PAREJA hacia el cono recordado.
- **F21, MIEDO otra vez:** la otra caja, a la izquierda, a 38 cm. Estímulo izquierdo 0,91 y derecho 0: giró a la derecha, lejos de la caja (Braitenberg 2a).
- **F22:** frente libre a los 2,9 s; siguió hacia el cono (se ve un pedazo en el borde izquierdo).

**Por qué (el código).**
- Un cono entero gana a un pedazo (líneas 1181–1182).
- Entra a MIEDO si el frente libre baja de 50 cm (líneas 1175–1176). Sale con más de 60 cm (líneas 393–394): la histéresis.
- El sentido de MIEDO: si un lado tiene 0,3 o más de estímulo que el otro, gira al lado contrario; si no, hacia la mitad más libre (`comportamientos.py`, líneas 90–94).

| F23 · CONOS | F24 · ALINEAR | F25 · CONOS |
|---|---|---|
| ![F23](fotos/nav_20261130_170135_23.jpg) | ![F24](fotos/nav_20261130_170135_24.jpg) | ![F25](fotos/nav_20261130_170135_25.jpg) |

- **F23:** vio la pareja 5 a 1,88 m (un cono entero y un pedazo en el borde izquierdo) y pasó a CONOS.
- **F24, ALINEAR:** a 1,29 m, los conos a 1,41 y 1,01 m: estaba inclinado −38°. Al mirar quieto, la matriz vio una caja a 0,33 m, así que **no se corrió de lado** (de lado no ve los costados). En vez de eso fue a un punto del eje 0,8 m antes de la pareja, avanzando y girando, y ahí giró hasta quedar paralelo al eje: 18,5 s.
- **F25:** terminó a −7 cm del eje. Los conos se ven a 0,75 y 0,76 m: está derecho. Al fondo ya se ve el ArUco (contorno rojo pequeño), pero en CONOS la pareja va primero. Cruzó la pareja 5.

**Por qué (el código).**
- La caja a menos de 0,8 m que no es un cono de la pareja (`cajaCerca()`, líneas 755–764) lleva a la fase «ir» (líneas 791–814).

**Para el profe:** «Ante un obstáculo, el robot usa MIEDO de la Tarea 8: gira en su sitio hasta tener el frente libre. Y si al alinearse hay una caja al lado, no se corre de lado: llega al eje avanzando y girando».

## Paso 7. El ArUco: ACOPLAR, CENTRAR y ARRIMAR (F26–F30)

| F26 · BUSCAR | F27 · ACOPLAR |
|---|---|
| ![F26](fotos/nav_20261130_170135_26.jpg) | ![F27](fotos/nav_20261130_170135_27.jpg) |
| **F28 · CENTRAR** | **F29 · ARRIMAR** |
| ![F28](fotos/nav_20261130_170135_28.jpg) | ![F29](fotos/nav_20261130_170135_29.jpg) |

**Qué pasó.**
- **F26 → F27:** al cruzar la pareja 5 pasó a BUSCAR. En el ciclo siguiente (0,1 s) vio el ArUco a 3,55 m y pasó a ACOPLAR. En F26 el ArUco se ve, pero no está marcado: en ese ciclo el estado todavía era CONOS, y en CONOS la Pi no busca el ArUco.
- **ACOPLAR, 20,6 s:** se acercó de 3,55 m a 0,65 m con dos controles proporcionales: la distancia (vx, hasta 150 mm/s) y el ángulo del ArUco en la foto (w).
- **F28, CENTRAR:** alineado 5 ciclos seguidos a 0,65 m. Quieto 0,8 s, midió la asimetría (+0,0088) y calculó que estaba **+10 cm** a la izquierda del eje y a +6° de la perpendicular a la pared. Giró ~7° a 10 °/s y se corrió ~8 cm a la derecha.
- **F29, ARRIMAR:** «centrado frente al ArUco (+3 cm del eje)». Avanzó recto a 100 mm/s, con el ArUco centrado.
- **F30, LLEGO:** se detuvo al recorrer 0,45 m según la estima. Los IR no llegaron a frenarlo antes.

![F30 · LLEGO](fotos/nav_20261130_170135_30.jpg)

**Por qué (el código).**
- En CONOS no se busca el ArUco: la pareja va primero (`navegacion.py`, línea 1543).
- BUSCAR → ACOPLAR con el ArUco a menos de 4 m (líneas 1128–1129 y 1203–1204).
- ACOPLAR: vx = K · (d − 0,65) y w = 1 · ángulo (`acoplar()`, líneas 601–605). Alineado: ±3 cm y ±3°, 5 ciclos seguidos (líneas 609–615).
- CENTRAR: sin β = (asim + 0,0013) · d / 0,064 (líneas 1080–1081). Con β y la posición del ArUco calcula cuánto está corrido (línea 1085).
- ARRIMAR: para con los IR o a los 0,45 m (líneas 622–629 y 483–485).

**Para el profe:** «A 0,65 m el ArUco casi sale de la foto. Antes de arrimar, la asimetría del ArUco dice si el robot está corrido del eje, y el robot se corre de lado hasta el eje. Después avanza recto hasta la pared».

> 14 s después de LLEGO, un IR marcó algo (`INTERRUMPIDO,IR,2`). El robot ya estaba quieto: no cambió nada.

---

## Otros avisos del registro

- `AVISO,TOF_I2C` salió 4 veces (a los 10, 33, 40 y 221 s). Es un error de comunicación del ToF con la IdeaBoard. La IdeaBoard lo vuelve a iniciar cada 3 s y mientras tanto sigue con los Sharp (`Percepcion.ino`, líneas 318–344). No afectó la corrida.
- `ERR,FORMATO` antes del botón: la Teensy recibió una línea que no entendió mientras todo arrancaba. La Teensy no cambia la velocidad con una línea así.

## Lo que muestra esta corrida, en corto

1. **La cámara decide:** todas las parejas se confirmaron con la cámara. El mapa solo ayudó a aceptar pedazos y a elegir hacia dónde ir.
2. **Pistas de menos a más:** pedazo → cono suelto → pareja. El robot se acerca a lo que ve hasta confirmar la pareja.
3. **La Tarea 8 sigue viva:** MIEDO resolvió las dos cajas antes de la pareja 5.
4. **El mecanum se usa donde sirve:** ALINEAR en la puerta (0,92 m de lado) y CENTRAR frente al ArUco (8 cm). Con una caja al lado, no se corre de lado.
5. **Seguridad:** una protección de la Teensy paró el robot al arranque, y el robot siguió donde iba después del botón.
