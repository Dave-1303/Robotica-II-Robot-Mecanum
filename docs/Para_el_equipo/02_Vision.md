# 2. Visión: cómo la cámara encuentra los conos y el ArUco

Archivo: **`Navegacion/vision.py`** (143 líneas). Corre en la Raspberry Pi 4 con OpenCV 4.10. Lo usa `navegacion.py` en cada ciclo, 10 veces por segundo; cada foto se procesa en 5–8 ms.

No se usa IA para los conos. El profe (clase del 27 oct) habló del costo de los datos anotados, del cálculo y de que es una caja negra. En su lugar se usan filtros sencillos: el color, la forma (más alto que ancho) y que los conos de una pareja estén a 50 cm.

## La cámara

- Cámara de **8 MP (IMX219)** con filtro infrarrojo, así que el naranja se ve bien. La de 5 MP (sin filtro) queda de repuesto.
- Va **de cabeza** en el chasis. Se voltea en la misma cámara, sin gastar CPU: `Transform(hflip=1, vflip=1)` (línea 44).
- Usa todo el sensor (1640×1232) y lo achica a **640×480** (líneas 41–43). El campo horizontal es de unos 62°.
- La clase `Camara` (líneas 36–53) prende la cámara; `foto()` devuelve una imagen lista para OpenCV.
- Constantes medidas el 25 nov:
  - `F_PX = 530`: distancia focal en píxeles (línea 15);
  - `X_CAM_M = 0.08`: la cámara está 8 cm adelante del centro del robot (línea 16).

## Conos: `buscarConos()` (líneas 61–80)

Paso a paso:

1. **Pasa la imagen a HSV** (línea 63). HSV separa el color (H), qué tan vivo es (S) y el brillo (V). Así el naranja se reconoce aunque cambie un poco la luz.
2. **Máscara del naranja** (línea 64): queda en blanco lo que tiene H entre 0 y 20, S ≥ 170 y V ≥ 80 (líneas 20–21).
   - S empezó en 120, pero una caja de cartón café (S ≈ 125) pasaba como cono. Los conos dan S ≥ 195, así que se subió a 170.
3. **Quita puntitos sueltos** con una «apertura» de 3×3 píxeles (línea 65; el tamaño está en la línea 31). Con 5×5 se borraba la punta del cono a 2,5 m.
4. **Busca las manchas** (contornos, línea 66) y descarta (líneas 69–75):
   - las de menos de 300 píxeles de área (`AREA_MIN`, línea 22);
   - las que no son más altas que anchas (un cono cumple alto ≥ 0,8 × ancho);
   - las que tocan el borde de abajo de la imagen, porque cortadas no sirven para medir la distancia.
5. De cada cono guarda el centro `cx`, el alto en píxeles, la caja, la distancia `d` y el ángulo `ang` (líneas 76–79).

### Distancia (línea 78)

Se usa el modelo de cámara estenopeica: un objeto de alto real H, a una distancia d, se ve con un alto h en píxeles:

> d = f · H / h

- f = `F_PX` = 530 px;
- H = `H_CONO_M` = 0,24 m, el alto de los conos (9,5 pulgadas). Son los conos del profe, prestados: los mismos de la presentación.

Ejemplo: a 1,5 m, un cono de 24 cm se ve de 530 · 0,24 / 1,5 ≈ 85 px. Medido: 80 px.

Es la distancia **hacia adelante**, no en línea recta. En la prueba, un cono a 1,5 m y 50 cm hacia el lado midió el mismo alto que uno de frente.

### Ángulo: `angulo()` (líneas 56–58)

> ang = atan((320 − cx) / f)

320 es el centro de la imagen. El ángulo es positivo a la izquierda y negativo a la derecha, igual que `w` en la Teensy.

### Posición respecto al robot: `posicion()` (líneas 83–87)

> x = 0,08 + d   (hacia adelante, desde el centro del robot)
> y = d · tan(ang)   (hacia la izquierda)

## Parejas: `buscarPareja()` (líneas 90–104)

1. Prueba todas las combinaciones de dos conos (líneas 93–94).
2. Acepta las que están separadas 50 cm ± 20 cm (líneas 97–98; constantes en las líneas 23–24). Según el enunciado, las parejas son de 50 cm.
3. Se queda con la pareja más cercana (línea 101).
4. Devuelve (líneas 102–103):
   - el centro de la pareja (`x`, `y`), su distancia `d` y su ángulo `ang`;
   - `linea`: el ángulo de la línea entre los dos conos. La máquina de estados lo usa para corregir hacia dónde mira el robot (documento 3).

## ArUco de la base: `buscarAruco()` (líneas 107–126)

- **Diccionario 4×4** (`DICT_4X4_50`, línea 27), porque la Figura 1 del enunciado es 4×4.
- `ID_BASE = None` acepta cualquier ID (línea 28). `TAM_ARUCO_M = 0.15` es el lado del cuadro negro (línea 29). Las dos cosas hay que confirmarlas con el ArUco que está en el F3-03.
- Lo detecta OpenCV en blanco y negro, con `detectMarkers` (líneas 109–110).
- **Distancia** (línea 121): igual que con los conos, usando el alto promedio de los bordes izquierdo y derecho del ArUco.
- **Ángulo** (línea 122): el del centro del ArUco en la imagen.
- **Asimetría** (línea 125):

  > asim = (hIzq − hDer) / (hIzq + hDer)

  Si el robot está a la izquierda del eje del ArUco, el borde izquierdo queda más cerca y se ve más alto, así que asim > 0. Con asim = 0 el robot está de frente.

## Fotos del recorrido: `dibujar()` (líneas 129–143)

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

## Lo que falta

- [ ] Revisar el naranja con la luz del laboratorio y del pasillo usando `Vision/calibrar_naranja.py` (con la barra de S en 170).
- [ ] ArUco: **todavía no se ha probado con la cámara.** El que se va a usar está en el F3-03 (correo del profe):
  - tomarle fotos con la cámara del robot, a varias distancias y con la luz del laboratorio (el profe dijo que depende un poco de la luz);
  - medir el lado del cuadro negro (`TAM_ARUCO_M`) y ver qué ID detecta (`ID_BASE`);
  - si con 4×4 no lo detecta, probar otros diccionarios sobre las mismas fotos.
