# 2. Visión: cómo la cámara encuentra los conos y el ArUco

Archivo: **`Navegacion/vision.py`** (143 líneas). Corre en la Raspberry Pi 4 con OpenCV 4.10. Lo usa `navegacion.py` en cada ciclo, 10 veces por segundo; cada foto se procesa en 5–8 ms.

No se usa IA para los conos. El profe (clase del 27 oct) habló del costo de los datos anotados, del cálculo y de que es una caja negra. En su lugar se usan filtros sencillos: el color, la forma (más alto que ancho) y que los conos de una pareja estén a 50 cm.

## La cámara

- Cámara de **8 MP (IMX219)** con filtro infrarrojo, así que el naranja se ve bien. La de 5 MP (sin filtro) queda de repuesto.
- Va **de cabeza** en el chasis. Se voltea en la misma cámara, sin gastar CPU: `Transform(hflip=1, vflip=1)` (línea 46).
- Usa todo el sensor (1640×1232) y lo achica a **640×480** (líneas 43–45). El campo horizontal es de unos 62°.
- La clase `Camara` (líneas 38–55) prende la cámara; `foto()` devuelve una imagen lista para OpenCV.
- Constantes medidas el 25 nov:
  - `F_PX = 516`: distancia focal en píxeles (línea 15). Hasta el 27 nov era 530, el valor teórico; 516 es lo que se midió el 25 nov, y en el F3-03, con la pareja a ~1,5 m medidos con cinta, 530 daba 1,56 m y 516 da 1,52 m;
  - `X_CAM_M = 0.08` en `Navegacion/parejas.py` sitúa la cámara 8 cm por delante del centro del robot.

## Conos: `mascaraConos()` y `buscarConos()` (líneas 63–98)

Paso a paso. Los pasos 1 a 3 están en `mascaraConos()` (líneas 63–70), que se separó el 27 nov para poder ver la máscara con `--ver`:

1. **Pasa la imagen a HSV** (línea 65). HSV separa el color (H), qué tan vivo es (S) y el brillo (V). Así el naranja se reconoce aunque cambie un poco la luz.
2. **Máscara del naranja** (líneas 66–67): queda en blanco lo que tiene H entre 0 y 10 **o entre 170 y 180**, con S ≥ 185 y V ≥ 80 (líneas 20–23).
   - **27 nov: H 0–20 → 0–10.** Los bancos de madera del F3-03 (H 10–21, S 116–200) pasaban como conos: dos patas salían como «conos» a ~2,6 m. En todas las capturas del 27 nov, de la casa y del TEC, los conos dan H entre −5 y +3 (o sea 175–180 y 0–3): con esta cámara se ven rojos, no naranjas. Con 0–10 los bancos desaparecen y las parejas cambian 0–3 cm.
   - S empezó en 120, pero una caja de cartón café (S ≈ 125) pasaba como cono. Los conos dan S ≥ 195, así que se subió a 170.
   - **27 nov, en el F3-03:** se subió a 185. Con 170, pedacitos del reflejo del piso pegados a la base (S hasta ~175) hacían ver un cono 11 píxeles más alto que el otro (1,18 m contra 1,31 m, estando a la misma distancia). El cuerpo del cono da S 226–255 en el laboratorio y ≥ 195 en la casa.
   - **El rango 170–180 se agregó el 27 nov, en el F3-03.** Con esa luz (contraluz de la puerta de vidrio y piso brillante) los conos se ven rojos: el cuerpo da H 0–2 y la base, más oscura, H 177–179. En OpenCV el rojo está en los dos extremos de la escala (cerca de 0 y cerca de 180). Con solo 0–20, la base entraba y salía de la máscara de un cuadro a otro: la distancia saltaba entre 1,72 y 2,05 m y la pareja se perdía en 1 de cada 4 cuadros. El reflejo del piso no entra (S 105–168).
3. **Quita puntitos sueltos** con una «apertura» de 3×3 píxeles (línea 68; el tamaño está en la línea 33). Con 5×5 se borraba la punta del cono a 2,5 m. **Después rellena rayas verticales** de hasta 6 píxeles con un «cierre» horizontal de 7 píxeles (líneas 69–70, agregado el 27 nov): mirando hacia adentro del aula, la luz hacía un brillo vertical sobre cada cono que lo partía en dos en la máscara, y un cono salía como dos. Con el cierre vuelve a salir uno, y en las demás capturas no cambió nada (con 9 píxeles ya cambiaba una).
4. **Busca las manchas** (contornos, línea 77). **Antes de los filtros, corta cada mancha en la base del cono** (líneas 83–87, agregado el 27 nov): busca la fila más ancha y deja el alto hasta la última fila que tenga al menos el 85 % de ese ancho (primero se probó con 70 %, pero con el robot a ~1,2 m el reflejo pegado a la base llega a ~65 % del ancho del cono y quedaba un pedazo). En el F3-03 el piso brilla y el reflejo justo debajo de un cono sale tan rojo y tan vivo como el cono (S 171–183), así que por color no se puede quitar; pero el cono es más ancho en su base y el reflejo es más angosto. Con 7 capturas (5 del laboratorio y 2 de la casa), los dos conos de una pareja quedan a 7 cm o menos uno del otro (antes, hasta 26 cm), la línea entre ellos queda a 2–9° de lo esperado (antes ~10–20°) y en la casa, sin reflejo, casi no cambia nada.

   Después descarta (líneas 80–93):
   - las de menos de 300 píxeles de área (`AREA_MIN`, línea 24);
   - las que no son más altas que anchas (un cono cumple alto ≥ 0,8 × ancho);
   - las que tocan el borde de abajo de la imagen, porque cortadas no sirven para medir la distancia;
   - **las que tocan el borde izquierdo o derecho** (líneas 92–93, agregado el 27 nov). Con la pareja a unos 0,5 m, cada cono queda a ~265 píxeles del centro y mide ~120 de ancho, así que se sale por el lado. Un cono cortado pierde la punta: se ve más bajito, parece más lejos y su centro se corre. En la primera corrida en la casa eso hizo que la distancia a la pareja **subiera** mientras el robot se acercaba, y la estima se corrió 8 cm hacia atrás y 12° de rumbo. Con esta regla los conos se dejan de usar a ~0,7 m del centro del robot y el robot cruza la pareja por estima (documento 3).
5. De cada cono guarda el centro `cx`, el alto en píxeles, la caja, la distancia `d` y el ángulo `ang` (líneas 94–97).

### Pedazos de cono (28 nov)

Desde el 28 nov, `buscarConos(img, mascara, pedazos)` también devuelve, en la lista `pedazos`, lo naranja que no pasa como cono entero:

- manchas de al menos 60 px (`AREA_PEDAZO`) que son chicas (menos de 300 px), más anchas que altas o cortadas por un lado;
- las cortadas abajo no se usan, porque están muy cerca.

De cada pedazo solo se guarda el ángulo, porque el alto no sirve para la distancia. En las fotos del F3-03 son conos tapados por las patas de los bancos de madera o conos lejanos que salen muy chicos. El reflejo del piso debajo de un cono también sale como pedazo, pero no molesta: queda en la misma dirección que el cono. Con `--ver` y en las fotos del registro salen en un recuadro amarillo. Cómo los usa la navegación (solo con `--mapa`) está en el documento 7. Los conos enteros salen igual que antes: se comparó en las 484 fotos de los registros.

### Distancia (línea 96)

Se usa el modelo de cámara estenopeica: un objeto de alto real H, a una distancia d, se ve con un alto h en píxeles:

> d = f · H / h

- f = `F_PX` = 516 px (antes 530);
- H = `H_CONO_M` = 0,24 m, el alto de los conos (9,5 pulgadas). Son los conos del profe, prestados: los mismos de la presentación.

Ejemplo: a 1,5 m, un cono de 24 cm se ve de 516 · 0,24 / 1,5 ≈ 83 px. Medido: 80 px. (La tabla de abajo es del 25 nov y usa 530.)

Es la distancia **hacia adelante**, no en línea recta. En la prueba, un cono a 1,5 m y 50 cm hacia el lado midió el mismo alto que uno de frente.

### Ángulo: `angulo()` (líneas 58–60)

> ang = atan((320 − cx) / f)

320 es el centro de la imagen. El ángulo es positivo a la izquierda y negativo a la derecha, igual que `w` en la Teensy.

### Posición respecto al robot: `posicion()` (líneas 101–105)

> x = 0,08 + d   (hacia adelante, desde el centro del robot)
> y = d · tan(ang)   (hacia la izquierda)

## Geometría de parejas en `Navegacion/parejas.py`

1. `candidatas()` prueba todas las combinaciones de dos conos.
2. Acepta las que están separadas entre 30 y 90 cm (`SEP_PAREJA_M` y `TOL_SEP_M`). El enunciado dice 50 cm, pero el 27 nov, en el F3-03, unos compañeros pusieron parejas a 66 cm y no se sabe cómo las va a poner el profe. Con el rango de antes (30–70 cm) esa pareja pasaba raspando: con la luz del laboratorio la cámara la medía en 0,69–0,74 m.
3. `buscarPareja()` elige la más cercana en la navegación habitual. Con una salida en espejo, `Maquina.elegirPareja()` compara las candidatas según la puerta y el lado del desvío. [Criterios de la salida normal y por lluvia](06_Cambios_maquina_de_estados.md#salida-normal-y-salida-por-lluvia)
4. Cada candidata incluye estos datos.
   - el centro de la pareja (`x`, `y`), su distancia `d` y su ángulo `ang`;
   - `linea`: el ángulo de la línea entre los dos conos. La máquina de estados lo usa para corregir hacia dónde mira el robot (documento 3).

## ArUco de la base: `buscarAruco()` (líneas 125–144)

- **Diccionario `DICT_ARUCO_ORIGINAL`** (línea 29). Al principio se puso 4×4 (`DICT_4X4_50`) por la Figura 1 del enunciado, pero el ArUco del F3-03 (una hoja pegada en la pared con el texto «ID 1») no sale con 4×4, 5×5, 6×6, 7×7 ni AprilTag: con OpenCV solo se detecta como `DICT_ARUCO_ORIGINAL`, ID 1 (27 nov, foto del celular).
- `ID_BASE = 1` (línea 30): solo acepta ese ArUco. `TAM_ARUCO_M = 0.10` (línea 31): el cuadro negro mide 10 × 10 cm (la hoja mide 21,5 × 15). El borde de abajo del cuadro está a 14,5 cm del piso, así que el de arriba queda a 24,5 cm; por eso el robot se detiene más lejos (documento 3, ACOPLAR). Probado con la cámara del robot (27 nov): a ~1,5 m lo detecta en 40 de 40 fotos (1,54–1,56 m, 1,5°); en fotos a 0,8, 0,7 y 0,6 m da 0,79, 0,69 y 0,58 m; a 0,5 m ya no, porque el cuadro sale cortado por arriba.
- Lo detecta OpenCV en blanco y negro, con `detectMarkers` (líneas 127–128).
- **Distancia** (línea 139): igual que con los conos, usando el alto promedio de los bordes izquierdo y derecho del ArUco.
- **Ángulo** (línea 140): el del centro del ArUco en la imagen.
- **Asimetría** (línea 143):

  > asim = (hIzq − hDer) / (hIzq + hDer)

  Si el robot está a la izquierda del eje del ArUco, el borde izquierdo queda más cerca y se ve más alto, así que asim > 0. Con asim = 0 el robot está de frente.

### Esquinas a subpíxel y lo que mide de verdad la asimetría (30 nov)

Con `prueba_aruco.py` (el robot quieto a ~0,7 m del ArUco del F3-03, 30 fotos por posición) se vio:

- **Con las esquinas en píxeles enteros la asimetría no sirve:** sale a saltos (0,0071; 0,0074; 0,0056; 0,0262 en posiciones que deberían dar valores parejos). Por eso `vision.py` ahora detecta las esquinas a **subpíxel** (`CORNER_REFINE_SUBPIX` en el detector). Así cada posición varía solo ±0,0003.
- **Lo que mide es el ángulo entre el robot y la pared, no el corrimiento.** Con el robot corrido pero paralelo a la pared, los dos bordes quedan a la misma distancia de la cámara y la asimetría no cambia. Solo cambia cuando el robot gira para mirar al centro del ArUco, que es lo que hace ACOPLAR. La relación medida es:

  > asim − (−0,0013) ≈ 0,064 · sen β / d

  donde β es el ángulo entre el frente del robot y la perpendicular a la pared, y d la distancia al ArUco. Con β y el ángulo del ArUco en la imagen se calcula cuánto está corrido el robot del eje: ±2–3 cm a 0,7 m.
- CENTRAR (`--centrar`, documento 8) usa esto: frente al ArUco gira de frente a la pared y se corre de lado hasta el eje. En el F3-03 dejó el robot a 2–3 cm del eje en todas las corridas.
- A la derecha del ArUco del F3-03 hay una cerca de hierro amarilla. CENTRAR revisa la matriz y no se corre de lado si hay algo cerca que no sea la pared.

### Los conos de la foto para `--corregir` (30 nov)

En cada ciclo `main()` le pasa a la máquina de estados todos los conos de la foto (`maq.conosVistos`), no solo la pareja. Así, después de alinearse, ALINEAR puede ver si quedó en el centro aunque solo se vea un cono: con un solo cono, el centro de la pareja está a 33 cm de él (documento 8).

## Fotos del recorrido: `dibujar()` (líneas 147–161)

Hace una copia de la imagen con las cajas de los conos, la línea al centro de la pareja y el borde del ArUco. `navegacion.py` guarda una foto en cada cambio de estado; sirven para revisar después qué vio el robot.

## Lo que se probó (25 nov, en la casa)

Distancias con un cono de 24 cm:

| Distancia real (m) | 0,5 | 1,0 | 1,5 | 2,0 | 2,5 | 3,0 | 3,5 |
|---|---|---|---|---|---|---|---|
| Alto medido (px) | 274 | 130 | 80 | 60 | 41 | 40 | 31 |
| Alto teórico 530·0,24/d (px) | 254 | 127 | 85 | 64 | 51 | 42 | 36 |

- Pareja a 1,5 m: la encontró, con 0,51 m de separación.
- Pareja a 2,5 m: la encontró en 10 de 10 fotos; marcó los conos a 2,60–2,71 m (de 4 a 8 % de más).
- Desde 2,5 m la punta del cono a veces se separa en la máscara y la distancia falla. Por eso la navegación solo usa parejas a menos de 2,5 m. A 3,5–4 m deja de ver los conos.

**Pruebas en el pasillo de la casa (27 nov), con el robot andando:**

- La pareja a ~1,5 m sale estable: 1,51–1,66 m según dónde se ponga el robot, con un ángulo de −3° a 0°.
- Antes de la regla de los conos cortados, la pareja se seguía «viendo» hasta 0,50 m y daba distancias falsas. Con la regla, la pareja se ve parejo hasta 0,70 m (la distancia baja igual que lo que avanza el robot) y después desaparece limpia.
- Una caja delante de la pareja puede tapar un cono. Entonces la cámara ve uno solo y no hay pareja; el robot sigue por estima hasta que la vuelve a ver o pasa el punto.

**Ver lo que ve la cámara:** `navegacion.py --ver` abre una ventana con la misma imagen de las fotos del registro (recuadro verde y distancia de cada cono, línea azul en el centro de la pareja, contorno rojo del ArUco y el estado). Desde el 27 nov abre también una segunda ventana, «mascara», en blanco y negro: blanco es lo que el programa toma como color de cono. Sirve para ver si el cono sale entero, si se cuela el reflejo del piso o si algo más del lugar pasa como cono. Se corre desde la Terminal del escritorio por VNC; en la presentación se corre sin `--ver` (documento 3).

## Lo que falta

- [ ] Revisar el naranja con la luz del laboratorio y del pasillo usando `Vision/calibrar_naranja.py` (con la barra de S en 170).
- [x] ArUco probado con la cámara del robot en el F3-03 (27 y 28 nov). Desde el 28 nov se toma desde 4 m (antes 3): se veía a 3,2–3,5 m y se ignoraba. Lo que quedaba de la lista original:
  - tomarle fotos con la cámara del robot, a varias distancias y con la luz del laboratorio (el profe dijo que depende un poco de la luz);
  - medir el lado del cuadro negro (`TAM_ARUCO_M`) y ver qué ID detecta (`ID_BASE`);
  - si con 4×4 no lo detecta, probar otros diccionarios sobre las mismas fotos.
