# 4. Visión: conos, parejas y ArUco

**Capítulo 4 del documento MT9005-PF-MC · Revisión 1 · 1 dic 2026**
Archivos de código: `Navegacion/vision.py` (md5 `9ec51b30`) y `Navegacion/parejas.py` (md5 `968fba76`). La elección de la pareja está en `Navegacion/navegacion.py` (md5 `75e5f5e7`).

## 4.1 Objetivo

Después de este capítulo, usted puede explicar:

- cómo la Pi encuentra los conos naranja en una foto;
- cómo la Pi calcula la distancia y el ángulo de cada cono;
- cómo la Pi forma una pareja con dos conos;
- cómo la Pi mide la distancia, el ángulo y la asimetría del ArUco.

## 4.2 Términos de este capítulo

| Término | Significado en este manual |
|---|---|
| OpenCV (`cv2`) | La biblioteca de visión por computadora. |
| NumPy (`np`) | La biblioteca de arreglos de números. Una imagen es un arreglo de NumPy. |
| Foto | Una imagen de 640 × 480 píxeles de la cámara. |
| Píxel (px) | Un punto de la imagen. La columna 0 está a la izquierda y la fila 0 está arriba. |
| `cx` | La columna del centro de un objeto en la foto. La columna 320 es el centro de la foto. |
| BGR | El formato de color de OpenCV: azul, verde y rojo. |
| HSV | Otro formato de color. H = matiz (el color), S = saturación (qué tan fuerte es el color), V = brillo. En OpenCV, H va de 0 a 180. |
| Máscara | Una imagen en blanco y negro. Blanco = el píxel tiene el color de un cono. |
| Mancha | Un grupo de píxeles blancos juntos en la máscara. |
| Apertura | Una operación de la máscara que borra los puntos blancos pequeños. |
| Cierre | Una operación de la máscara que llena los huecos negros pequeños. |
| Kernel | La ventana de píxeles de la apertura o del cierre. Ejemplo: 3 × 3. |
| Contorno | El borde de una mancha. OpenCV lo encuentra con `findContours`. |
| Área | El número de píxeles dentro de un contorno. |
| Caja | El rectángulo que encierra una mancha: `x, y` (esquina de arriba a la izquierda), ancho `w` y alto `h`. |
| Reflejo | El brillo naranja del piso debajo del cono. Hace que la mancha parezca más alta. |
| Pedazo | Una mancha naranja que no pasa como cono entero. Solo tiene ángulo, sin distancia. |
| Distancia focal (`F_PX`) | Un número de la cámara, en píxeles: 516 px (medido). Relaciona el tamaño real con el tamaño en la foto. |
| Profundidad (`d`) | La distancia hacia adelante, desde la cámara hasta el objeto. No es la distancia en línea recta. |
| Ángulo | El ángulo de un objeto desde el eje de la cámara. Positivo = a la izquierda. |
| Pareja | Dos conos separados ~0,6 m. El robot pasa por el centro de la pareja. |
| Candidata | Una posible pareja: dos conos con la separación correcta. |
| ArUco | Un cuadro negro y blanco con un código. Cada código tiene un número (ID). La base tiene el ID 1. |
| Esquinas del ArUco | Los cuatro puntos del cuadro en la foto. |
| Asimetría (`asim`) | La diferencia entre el alto del borde izquierdo y el del borde derecho del ArUco, dividida entre la suma. |

## 4.3 Descripción general

**Idea general.** El robot reconoce los conos sin IA: usa el color, la forma y la distancia entre conos. El proceso tiene cinco pasos.

1. **Color.** La Pi pasa la foto a HSV. En HSV, el color (H) está separado del brillo (V). Por eso el naranja del cono es naranja con luz fuerte y con luz débil.
2. **Máscara.** La Pi marca en blanco cada píxel con el color del cono. Después limpia la máscara: borra los puntos sueltos y llena los huecos pequeños.
3. **Forma.** La Pi busca las manchas blancas. Una mancha es un cono solo si es grande, más alta que ancha y está completa en la foto.
4. **Distancia y ángulo.** Un cono mide 24 cm. Si se ve más pequeño en la foto, está más lejos. La columna del cono da el ángulo.
5. **Pareja.** Con la distancia y el ángulo, la Pi ubica cada cono en el piso. Dos conos a ~0,6 m forman una pareja. La Pi elige la pareja más cercana.

El ArUco tiene su propio proceso. La Pi pasa la foto a gris, y el detector de OpenCV encuentra el cuadro y su ID. El tamaño del cuadro da la distancia. La forma del cuadro da la asimetría: si el robot lo mira de lado, un borde se ve más alto.

```
foto ─► HSV ─► máscara ─► limpiar ─► contornos ─► filtros de forma ─► conos (d, ángulo)
                                                                          │
                                                                          ▼
                                                 posición (x, y) ─► parejas a 0,6 m ─► la más cercana

foto ─► gris ─► detector ArUco ─► esquinas ─► d, ángulo y asimetría
```

## 4.4 El código, bloque por bloque

### 4.4.1 La cámara

**Idea general.** La cámara está montada de cabeza en el chasis. La Pi le pide a la cámara la foto volteada 180°. Así el programa no gasta tiempo en voltear cada foto.

La cámara usa todo el sensor y lo achica a 640 × 480. Así la foto tiene el campo de visión más ancho: ~62°.

`Navegacion/vision.py`, líneas 43–50:
```python
  43  self.cam = Picamera2()
  44  config = self.cam.create_preview_configuration(
  45      main={"size": (ANCHO, ALTO), "format": "RGB888"},   # sale en orden BGR, como usa OpenCV
  46      raw={"size": (1640, 1232)},                         # todo el sensor, achicado a 640x480
  47      transform=Transform(hflip=1, vflip=1))              # camara de cabeza en el chasis
  48  self.cam.configure(config)
  49  self.cam.start()
  50  time.sleep(1)   # que se ajuste la exposicion
```

| Línea | Qué hace |
|---|---|
| 43 | Abre la cámara. |
| 44–45 | Pide fotos de 640 × 480 píxeles, en el orden de colores de OpenCV (BGR). |
| 46 | Usa todo el sensor (1640 × 1232) y lo achica. |
| 47 | Voltea la foto en horizontal y en vertical: 180°. |
| 49–50 | Arranca la cámara y espera 1 s para que la exposición se ajuste. |

### 4.4.2 La máscara de color: `mascaraConos()`

**Idea general.** El cono es naranja, y su base se ve roja con la luz del F3-03. En HSV, el rojo está en los dos extremos de H: cerca de 0 y cerca de 180. Por eso la máscara usa dos rangos de H.

La saturación mínima (S ≥ 185) deja fuera los colores débiles. Una caja de cartón (S ≈ 125) y el reflejo del piso (S ≤ 175) quedan fuera. El brillo mínimo (V ≥ 80) deja fuera las sombras.

Después, la Pi limpia la máscara. La apertura borra los puntos blancos sueltos. El cierre llena los huecos de hasta 6 píxeles de ancho. Un brillo vertical del cono hacía un hueco y partía el cono en dos manchas.

`Navegacion/vision.py`, líneas 64–71:
```python
  64  def mascaraConos(img):
  65      """Blanco = color de cono. 27 nov: aparte para poder verla con navegacion.py --ver."""
  66      hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
  67      mascara = cv2.inRange(hsv, (H_MIN, S_MIN, V_MIN), (H_MAX, 255, 255))
  68      mascara |= cv2.inRange(hsv, (H_ROJO_MIN, S_MIN, V_MIN), (180, 255, 255))   # 27 nov: el otro extremo del rojo
  69      mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel)   # quita puntitos
  70      # 27 nov: un brillo vertical partia el cono en dos (F3-03, mirando hacia adentro): se rellenan huecos de hasta 6 px
  71      return cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((1, 7), np.uint8))
```

| Línea | Qué hace |
|---|---|
| 66 | Pasa la foto de BGR a HSV. |
| 67 | Marca en blanco los píxeles con H de 0 a 10, S ≥ 185 y V ≥ 80 (el naranja). |
| 68 | Agrega los píxeles con H de 170 a 180 (el rojo de la base). `\|=` junta las dos máscaras. |
| 69 | Apertura con un kernel de 3 × 3: borra los puntos blancos pequeños. |
| 71 | Cierre con un kernel de 1 × 7: llena los huecos horizontales de hasta 6 píxeles. |

Los valores de esta tabla son ejemplos para practicar. Los rangos reales están en los comentarios de las líneas 20–23.

| Píxel (ejemplo) | H | S | V | ¿Blanco? |
|---|---|---|---|---|
| Cono | 5 | 220 | 180 | Sí |
| Base roja del cono | 178 | 200 | 120 | Sí (segundo rango) |
| Caja de cartón | 15 | 125 | 150 | No: H > 10 y S < 185 |
| Banco de madera | 15 | 190 | 120 | No: H > 10 |

Los umbrales salen de las pruebas con `Vision/calibrar_naranja.py` y de las fotos del F3-03.

### 4.4.3 Buscar los conos: `buscarConos()`

**Idea general.** Cada mancha blanca de la máscara puede ser un cono. La Pi revisa cada mancha con cuatro filtros:

1. **Tamaño.** Una mancha de menos de 300 px es muy pequeña para un cono.
2. **Reflejo.** El cono es más ancho en la base. El reflejo del piso, debajo de la base, es más angosto. Por eso la Pi corta el alto en la última fila que tiene el 85 % del ancho máximo.
3. **Forma.** Un cono es más alto que ancho: el alto tiene que ser al menos 0,8 veces el ancho.
4. **Completo.** Si la mancha toca el borde de abajo o un costado de la foto, el cono está cortado. El alto o el centro de un cono cortado no sirven.

Una mancha que pasa los filtros es un cono: la Pi calcula su distancia y su ángulo. Una mancha naranja que no pasa, pero tiene 60 px o más, queda como pedazo, solo con su ángulo.

`Navegacion/vision.py`, líneas 79–103:
```python
  79  contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
  80  conos = []
  81  for c in contornos:
  82      area = cv2.contourArea(c)
  83      if area < AREA_PEDAZO:
  84          continue
  85      x, y, w, h = cv2.boundingRect(c)
  86      if area >= AREA_MIN:
  87          # 27 nov: en el F3-03 el reflejo del piso se pega abajo del cono. El cono es mas ancho en su base,
  88          # asi que el alto se corta en la ultima fila que tenga al menos el 85 % del ancho maximo (70 % dejaba reflejo de cerca)
  89          anchos = (mascara[y:y + h, x:x + w] > 0).sum(axis=1)
  90          iMax = int(anchos.argmax())
  91          hc = iMax + 1 + int(np.nonzero(anchos[iMax:] >= 0.85 * anchos[iMax])[0][-1])
  92          # un cono es mas alto que ancho; cortado abajo el alto no sirve para la distancia;
  93          # 27 nov: cortado a un lado (pareja a ~0.5 m) pierde la punta y el centro se corre
  94          if hc >= 0.8 * w and y + hc < ALTO - 2 and x > 1 and x + w < ANCHO - 2:
  95              cx = x + w / 2
  96              conos.append({"cx": cx, "alto": hc, "caja": (x, y, w, hc),
  97                            "d": F_PX * H_CONO_M / hc,     # d = f * H / h (camara estenopeica), distancia hacia adelante
  98                            "ang": angulo(cx)})
  99              continue
 100      if pedazos is not None and y + h < ALTO - 2:   # 28 nov: cortado abajo = muy cerca, no se usa
 101          cx = x + w / 2
 102          pedazos.append({"cx": cx, "caja": (x, y, w, h), "ang": angulo(cx)})
 103  return conos
```

| Línea | Qué hace |
|---|---|
| 79 | Busca los contornos externos de las manchas blancas. |
| 82–84 | Si la mancha tiene menos de 60 px, no la usa. |
| 85 | Calcula la caja de la mancha: `x, y, w, h`. |
| 86 | Si la mancha tiene 300 px o más, puede ser un cono entero. |
| 89 | Cuenta los píxeles blancos de cada fila de la caja: el ancho de cada fila. |
| 90 | `iMax`: la fila más ancha (la base del cono). |
| 91 | `hc`: el alto del cono, hasta la última fila con el 85 % del ancho máximo. Las filas del reflejo quedan fuera. |
| 94 | Filtro de forma y de cono completo: alto ≥ 0,8 · ancho, no toca el borde de abajo ni los costados. |
| 95–98 | Guarda el cono: centro `cx`, alto, caja, distancia `d` y ángulo. |
| 100–102 | Si no es un cono entero y no toca el borde de abajo, lo guarda como pedazo. |

Ejemplo del corte del reflejo. Los anchos de las filas, de arriba hacia abajo, son:

```
fila:   0   1   2  …  58  59  60  61  62  63
ancho:  2   3   4  …  29  30  27  18  12   6
                           ▲ máximo (30)
85 % de 30 = 25,5   →   la última fila con 25,5 o más es la 60   →   hc = 61 filas
```

Las filas 61, 62 y 63 son el reflejo: no cuentan en el alto.

### 4.4.4 Distancia y ángulo de un cono

**Idea general.** La cámara funciona como una cámara estenopeica (pinhole). Un objeto de alto real H, a la distancia d, se ve en la foto con un alto h = f · H / d. Si la Pi conoce H (24 cm) y mide h en píxeles, puede calcular d.

El ángulo sale de la columna. El centro de la foto (columna 320) es el eje de la cámara. Un cono a la izquierda del centro tiene un ángulo positivo.

`Navegacion/vision.py`, líneas 59–61:
```python
  59  def angulo(cx):
  60      """Angulo en grados de una columna de la imagen (+ izquierda)."""
  61      return math.degrees(math.atan((ANCHO / 2 - cx) / F_PX))
```

| Línea | Qué hace |
|---|---|
| 61 | Ángulo = atan((320 − cx) / 516), en grados. |

La distancia está en la línea 97: `d = F_PX * H_CONO_M / hc`.

```
d   = f · H / h      = 516 · 0,24 / h          (m)
ang = atan((320 − cx) / f)                     (grados, + = izquierda)
```

| Cono en la foto | Cálculo | Resultado |
|---|---|---|
| hc = 62 px | d = 516 · 0,24 / 62 | 2,00 m |
| hc = 124 px | d = 516 · 0,24 / 124 | 1,00 m (el doble de alto, la mitad de distancia) |
| cx = 200 | ang = atan(120 / 516) | +13,1° (a la izquierda) |
| cx = 320 | ang = atan(0) | 0° (al frente) |

- `F_PX` = 516 px es un valor medido el 25 nov. El valor teórico (530) daba las parejas ~4 % más lejos (línea 16).
- `d` es la profundidad: la distancia hacia adelante, no la distancia en línea recta.

### 4.4.5 Las parejas: `parejas.py`

**Idea general.** La Pi ya tiene la distancia y el ángulo de cada cono. Con esos dos valores, ubica cada cono en el piso, en el marco del robot.

Después prueba todas las combinaciones de dos conos. Si la separación de dos conos es de 0,6 m ± 0,3 m, los dos forman una candidata. La candidata guarda su centro, su distancia, su ángulo y la dirección de la línea entre los conos.

Al final, la Pi elige la candidata más cercana. El robot va hacia el centro de esa pareja.

`Navegacion/parejas.py`, líneas 7–30:
```python
   7  X_CAM_M = 0.08          # desplazamiento de la cámara desde el centro del robot
   8  SEP_PAREJA_M = 0.60     # en el F3-03 se midieron 66 cm
   9  TOL_SEP_M = 0.30
  10
  11
  12  def posicion(d, ang):
  13      # d es la profundidad desde la cámara, no la distancia en línea recta.
  14      return X_CAM_M + d, d * math.tan(math.radians(ang))
  15
  16
  17  def candidatas(conos):
  18      puntos = [posicion(c["d"], c["ang"]) for c in conos]
  19      for (x1, y1), (x2, y2) in combinations(puntos, 2):
  20          separacion = math.hypot(x1 - x2, y1 - y2)
  21          if abs(separacion - SEP_PAREJA_M) > TOL_SEP_M:
  22              continue
  23          x, y = (x1 + x2) / 2, (y1 + y2) / 2
  24          yield {"x": x, "y": y, "d": math.hypot(x, y), "ang": math.degrees(math.atan2(y, x)),
  25                 "linea": math.degrees(math.atan2(y2 - y1, x2 - x1)),
  26                 "sobreEje": min(y1, y2) <= 0 <= max(y1, y2), "sep": separacion}   # 1 dic: sep para --corregir
  27
  28
  29  def buscarPareja(conos):
  30      return min(candidatas(conos), key=lambda p: p["d"], default=None)
```

| Línea | Qué hace |
|---|---|
| 7 | La cámara está 8 cm adelante del centro del robot. |
| 8–9 | La separación de una pareja: 0,60 m, con una tolerancia de ±0,30 m. |
| 14 | Posición del cono: x = 0,08 + d, y = d · tan(ángulo). |
| 18 | Calcula la posición de cada cono. |
| 19 | Prueba cada combinación de dos conos. |
| 20–22 | Calcula la separación. Si no está entre 0,3 y 0,9 m, descarta la combinación. |
| 23 | El centro de la pareja: el punto medio de los dos conos. |
| 24 | Guarda el centro, la distancia al centro y el ángulo al centro. |
| 25 | `linea`: la dirección de la línea entre los dos conos. ALINEAR la usa (capítulo 5). |
| 26 | `sobreEje`: verdadero si el eje del robot pasa entre los dos conos. `sep`: la separación medida (1 dic; `--corregir` la usa). |
| 30 | Devuelve la candidata más cercana, o `None` si no hay candidatas. |

**Ejemplo.** La Pi ve tres conos:

| Cono | d | ángulo | x = 0,08 + d | y = d · tan(ángulo) |
|---|---|---|---|---|
| A | 2,00 m | +8,5° | 2,08 m | +0,30 m |
| B | 2,00 m | −8,5° | 2,08 m | −0,30 m |
| C | 4,00 m | +2,0° | 4,08 m | +0,14 m |

- A y B: separación 0,60 m. Es una candidata, con centro en (2,08; 0).
- A y C: separación 2,0 m. No es una candidata.
- B y C: separación 2,05 m. No es una candidata.

La pareja es A–B: el robot va al frente, a 2,08 m.

### 4.4.6 Elegir la pareja en la navegación

**Idea general.** Después de cruzar una pareja, la cámara puede ver todavía uno de sus conos. Ese cono no debe formar una pareja nueva. Por eso la Pi descarta los conos que están cerca de una pareja ya cruzada.

Para esto, la Pi usa la estima (capítulo 1). Pasa cada cono al marco del inicio y lo compara con los centros de las parejas cruzadas. Un cono a menos de 0,8 m de un centro cruzado no cuenta.

`Navegacion/navegacion.py`, líneas 635–648:
```python
 635  def yaCruzada(self, xr, yr):
 636      """Un cono (x, y en el marco del robot) cerca del centro de una pareja ya cruzada."""
 637      gx, gy = self.estima.aGlobal(xr, yr)
 638      return any(math.hypot(gx - cx, gy - cy) < R_CRUZADA_M for cx, cy in self.cruzadas)
 639
 640  def enSalida(self):
 641      return self.seguir and self.salida is not None and len(self.cruzadas) < min(2, self.nParejas)
 642
 643  def elegirPareja(self, conos):
 644      if not self.seguir:
 645          return buscarPareja(conos)
 646      libres = [c for c in conos if not self.yaCruzada(*posicion(c["d"], c["ang"]))]
 647      if not self.enSalida():
 648          return buscarPareja(libres)
```

| Línea | Qué hace |
|---|---|
| 637 | Pasa el cono al marco del inicio con la estima. |
| 638 | Verdadero si el cono está a menos de 0,8 m del centro de una pareja cruzada (`R_CRUZADA_M`, línea 166). |
| 644–645 | Sin `--seguir`, elige la pareja más cercana con todos los conos. |
| 646 | Con `--seguir`, quita los conos de las parejas cruzadas. |
| 647–648 | Elige la pareja más cercana con los conos que quedan. |

> **NOTA:** Las líneas 650–681 son para la opción `--salida`. La presentación no usa `--salida`.

### 4.4.7 El ArUco: `buscarAruco()`

**Idea general.** El ArUco es un cuadro de 10 cm × 10 cm en la pared de la base. El detector de OpenCV encuentra el cuadro, lee su código y da sus cuatro esquinas.

Con las esquinas, la Pi calcula tres valores:

- **Distancia:** con el alto promedio del cuadro, igual que con los conos: d = f · 0,10 / alto.
- **Ángulo:** con la columna del centro del cuadro.
- **Asimetría:** si el robot está a la izquierda del eje del ArUco, el borde izquierdo está más cerca y se ve más alto. La asimetría es positiva. Si el robot está en el eje, la asimetría es casi 0.

CENTRAR usa la asimetría para correr el robot de lado hasta el eje del ArUco (capítulo 5).

`Navegacion/vision.py`, líneas 106–125:
```python
 106  def buscarAruco(img):
 107      """ArUco de la base: d (m), ang (grados) y asim (0 = de frente). None si no se ve."""
 108      gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
 109      esquinas, ids, _ = detector.detectMarkers(gris)
 110      if ids is None:
 111          return None
 112      for k, idm in enumerate(ids.flatten()):
 113          if ID_BASE is not None and idm != ID_BASE:
 114              continue
 115          p = esquinas[k].reshape(4, 2)        # sup-izq, sup-der, inf-der, inf-izq
 116          hIzq = np.linalg.norm(p[3] - p[0])   # alto del borde izquierdo en px
 117          hDer = np.linalg.norm(p[2] - p[1])
 118          alto = (hIzq + hDer) / 2
 119          return {"id": int(idm), "esquinas": p,
 120                  "d": F_PX * TAM_ARUCO_M / alto,
 121                  "ang": angulo(p[:, 0].mean()),
 122                  # si el robot esta a la izquierda del eje del ArUco, el borde izquierdo
 123                  # queda mas cerca y se ve mas alto: asim > 0
 124                  "asim": (hIzq - hDer) / (hIzq + hDer)}
 125      return None
```

| Línea | Qué hace |
|---|---|
| 108 | Pasa la foto a gris. El detector no necesita los colores. |
| 109 | Busca los ArUco: da las esquinas y el ID de cada uno. |
| 110–111 | Si no hay ArUco, devuelve `None`. |
| 113–114 | Si el ID no es 1, pasa al ArUco siguiente. |
| 115 | Las cuatro esquinas: arriba a la izquierda, arriba a la derecha, abajo a la derecha y abajo a la izquierda. |
| 116–117 | El alto del borde izquierdo y el alto del borde derecho, en píxeles. |
| 118 | El alto promedio. |
| 120 | Distancia: 516 · 0,10 / alto. |
| 121 | Ángulo: con la columna promedio de las cuatro esquinas. |
| 124 | Asimetría: (hIzq − hDer) / (hIzq + hDer). |

```
d    = 516 · 0,10 / alto
asim = (hIzq − hDer) / (hIzq + hDer)
```

| Caso | hIzq | hDer | d | asim | Qué dice |
|---|---|---|---|---|---|
| De frente | 40 px | 40 px | 1,29 m | 0 | El robot está en el eje del ArUco. |
| Robot a la izquierda | 41 px | 39 px | 1,29 m | +0,025 | El robot tiene que correrse a la derecha. |

- El diccionario del ArUco es `DICT_ARUCO_ORIGINAL` (línea 29). Con `DICT_4X4_50`, la Pi no lo detectaba.
- La línea 35 pide las esquinas con precisión de subpíxel. Con esquinas enteras, la asimetría cambiaba a saltos.

> **NOTA:** `dibujar()` (líneas 128–145) dibuja los conos, la pareja y el ArUco sobre una copia de la foto. El registro guarda esas fotos en cada cambio de estado (capítulo 1).

## 4.5 Procedimiento: cómo explicar el capítulo 4

1. Muestre el diagrama de la sección 4.3.
2. Diga: «No usamos IA: los conos se reconocen por el color, la forma y la separación».
3. Abra `vision.py` en la línea 64 (`mascaraConos`).
4. Diga: «En HSV separamos el color del brillo. El naranja y el rojo de la base dan la máscara».
5. Abra la línea 79. Diga: «Cada mancha pasa por filtros de tamaño, reflejo, forma y borde».
6. Abra la línea 97. Diga: «La distancia sale del modelo estenopeico: d = f · H / h».
7. Abra la línea 61. Diga: «El ángulo sale de la columna del cono».
8. Abra `parejas.py` en la línea 17.
9. Diga: «Dos conos a 0,6 m ± 0,3 m forman una pareja. Elegimos la más cercana».

> **PRECAUCIÓN:** No diga que la distancia de los conos es en línea recta. Es la profundidad, hacia adelante.

10. Abra `vision.py` en la línea 106. Diga: «El ArUco da la distancia, el ángulo y la asimetría».

## 4.6 Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué HSV y no BGR? | En HSV, el color (H) está separado del brillo (V). Con más o menos luz, el naranja sigue con el mismo H. |
| ¿Cómo se eligieron los umbrales? | Con `calibrar_naranja.py` y con fotos del F3-03. Los bancos (H 10–21), el cartón (S ≈ 125) y el reflejo (S ≤ 175) quedaron fuera. |
| ¿Por qué el alto y no el ancho para la distancia? | El cono es angosto arriba y ancho abajo: el ancho cambia con la fila. El alto es mayor y da menos error. |
| ¿Cómo se midió la distancia focal? | Con conos a distancias conocidas, el 25 nov: f = 516 px. El valor teórico (530) daba ~4 % más lejos. |
| ¿Qué pasa con un cono tapado? | No pasa como cono entero. Queda como pedazo, solo con su ángulo. La máquina de estados lo puede usar con el mapa (capítulo 5). |
| ¿Cómo sabe qué dos conos son pareja? | Por la separación: 0,6 m ± 0,3 m. Con varias candidatas, elige la más cercana. Los conos de parejas cruzadas no cuentan. |
| ¿Para qué sirve la asimetría del ArUco? | Dice si el robot está a un lado del eje del ArUco. CENTRAR la usa para correrse de lado hasta el eje. |
| ¿Cuánto tarda el procesamiento? | De 5 a 8 ms por foto. El ciclo de la Pi es de 100 ms. |
