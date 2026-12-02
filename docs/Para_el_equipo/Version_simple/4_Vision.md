# 4. Visión: conos, parejas y ArUco

Archivos: `Navegacion/vision.py` y `Navegacion/parejas.py`. No se usa IA: color, forma y la distancia entre los conos.

## En corto

1. Foto de 640 × 480. La cámara va de cabeza y se voltea en la misma cámara.
2. Máscara del color del cono en HSV, y limpieza.
3. Cada mancha pasa por filtros de área, forma y bordes. Con su alto en píxeles sale la distancia (d = f · H / h) y con su columna, el ángulo.
4. Dos conos a 0,6 ± 0,3 m uno del otro forman una pareja. El robot va a su punto medio.
5. El ArUco lo detecta OpenCV. Con su alto sale la distancia, con su centro el ángulo y con la diferencia de alto entre sus bordes, si el robot está de frente.

## La cámara

`vision.py`, líneas 44–47:
```python
        config = self.cam.create_preview_configuration(
            main={"size": (ANCHO, ALTO), "format": "RGB888"},   # sale en orden BGR, como usa OpenCV
            raw={"size": (1640, 1232)},                         # todo el sensor, achicado a 640x480
            transform=Transform(hflip=1, vflip=1))              # camara de cabeza en el chasis
```

- Cámara de 8 MP (IMX219). Usa todo el sensor y lo achica a 640 × 480; el campo de visión horizontal es de ~62°.

## La máscara

`vision.py`, líneas 64–71:
```python
def mascaraConos(img):
    """Blanco = color de cono. 27 nov: aparte para poder verla con navegacion.py --ver."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mascara = cv2.inRange(hsv, (H_MIN, S_MIN, V_MIN), (H_MAX, 255, 255))
    mascara |= cv2.inRange(hsv, (H_ROJO_MIN, S_MIN, V_MIN), (180, 255, 255))   # 27 nov: el otro extremo del rojo
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel)   # quita puntitos
    # 27 nov: un brillo vertical partia el cono en dos (F3-03, mirando hacia adentro): se rellenan huecos de hasta 6 px
    return cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((1, 7), np.uint8))
```

- HSV separa el color (H), qué tan vivo es (S) y el brillo (V): el naranja se reconoce aunque cambie un poco la luz.
- Rangos (líneas 20–23): H de 0 a 10 y de 170 a 180 (el rojo está en los dos extremos de la escala), S ≥ 185 y V ≥ 80. Cada número salió de una prueba: con S ≥ 185 quedan fuera el cartón y el reflejo del piso; con H ≤ 10, los bancos de madera.
- La apertura de 3 × 3 quita puntitos sueltos. El cierre de 1 × 7 une un cono partido por un brillo vertical.

## Los conos

`vision.py`, líneas 86–99:
```python
        if area >= AREA_MIN:
            ...
            anchos = (mascara[y:y + h, x:x + w] > 0).sum(axis=1)
            iMax = int(anchos.argmax())
            hc = iMax + 1 + int(np.nonzero(anchos[iMax:] >= 0.85 * anchos[iMax])[0][-1])
            ...
            if hc >= 0.8 * w and y + hc < ALTO - 2 and x > 1 and x + w < ANCHO - 2:
                cx = x + w / 2
                conos.append({"cx": cx, "alto": hc, "caja": (x, y, w, hc),
                              "d": F_PX * H_CONO_M / hc,     # d = f * H / h (camara estenopeica), distancia hacia adelante
                              "ang": angulo(cx)})
                continue
```

Cada mancha (contorno de la máscara) pasa cuatro filtros:

1. **Área** de al menos 300 px (`AREA_MIN`, línea 24). Las más chicas son ruido o un pedazo.
2. **Alto sin el reflejo:** el reflejo del piso se pega debajo del cono. Como el cono es más ancho en la base y el reflejo es más angosto, el alto se corta en la última fila con al menos el 85 % del ancho máximo.
3. **Forma:** alto ≥ 0,8 × ancho.
4. **Bordes:** no puede tocar el borde de abajo ni los de los lados. Un cono cortado da mal la distancia y el centro.

## Distancia y ángulo

- **Distancia** (línea 97), con el modelo de cámara estenopeica: d = f · H / h, con f = 516 px (`F_PX`, línea 16, medida) y H = 0,24 m (`H_CONO_M`, línea 19). Ejemplo: a 1,5 m el cono se ve de 516 · 0,24 / 1,5 ≈ 83 px (medido: 80 px). Es la distancia hacia adelante, no en línea recta.
- **Ángulo** (positivo a la izquierda):

`vision.py`, líneas 59–61:
```python
def angulo(cx):
    """Angulo en grados de una columna de la imagen (+ izquierda)."""
    return math.degrees(math.atan((ANCHO / 2 - cx) / F_PX))
```

## Las parejas

`parejas.py`, líneas 12–30:
```python
def posicion(d, ang):
    # d es la profundidad desde la cámara, no la distancia en línea recta.
    return X_CAM_M + d, d * math.tan(math.radians(ang))


def candidatas(conos):
    puntos = [posicion(c["d"], c["ang"]) for c in conos]
    for (x1, y1), (x2, y2) in combinations(puntos, 2):
        separacion = math.hypot(x1 - x2, y1 - y2)
        if abs(separacion - SEP_PAREJA_M) > TOL_SEP_M:
            continue
        x, y = (x1 + x2) / 2, (y1 + y2) / 2
        yield {"x": x, "y": y, "d": math.hypot(x, y), "ang": math.degrees(math.atan2(y, x)),
               "linea": math.degrees(math.atan2(y2 - y1, x2 - x1)),
               "sobreEje": min(y1, y2) <= 0 <= max(y1, y2), "sep": separacion}   # 1 dic: sep para --corregir


def buscarPareja(conos):
    return min(candidatas(conos), key=lambda p: p["d"], default=None)
```

- `posicion()`: cada cono en el marco del robot. x = 0,08 + d, porque la cámara está 8 cm delante del centro (línea 7); y = d · tan(ángulo).
- `candidatas()`: prueba cada par de conos. Si están separados 0,6 ± 0,3 m (en el F3-03 se midieron 66 cm; líneas 8–9), el centro de la pareja es el punto medio. `linea` es el ángulo de la línea entre los dos conos; lo usa ALINEAR.
- `buscarPareja()`: si hay varias, la más cercana.
- En `--seguir` no cuentan los conos a menos de 0,8 m del centro de una pareja ya cruzada (`elegirPareja()` y `yaCruzada()`, `navegacion.py`, líneas 635–648).

## Pedazos

- Lo naranja de al menos 60 px que no pasa como cono entero (tapado o muy lejos) se guarda aparte como «pedazo», solo con su ángulo (`vision.py`, líneas 100–102).
- Con `--mapa`, si un pedazo está hacia donde el mapa dice que va la siguiente pareja, el robot avanza 1 m hacia él y vuelve a mirar (documento 5).

## El ArUco

`vision.py`, líneas 115–124:
```python
        p = esquinas[k].reshape(4, 2)        # sup-izq, sup-der, inf-der, inf-izq
        hIzq = np.linalg.norm(p[3] - p[0])   # alto del borde izquierdo en px
        hDer = np.linalg.norm(p[2] - p[1])
        alto = (hIzq + hDer) / 2
        return {"id": int(idm), "esquinas": p,
                "d": F_PX * TAM_ARUCO_M / alto,
                "ang": angulo(p[:, 0].mean()),
                # si el robot esta a la izquierda del eje del ArUco, el borde izquierdo
                # queda mas cerca y se ve mas alto: asim > 0
                "asim": (hIzq - hDer) / (hIzq + hDer)}
```

- Diccionario `DICT_ARUCO_ORIGINAL`, ID 1 y cuadro de 10 cm (líneas 29–31). Las esquinas se calculan a subpíxel (línea 35); con píxeles enteros la asimetría salía a saltos.
- Distancia: igual que con los conos, d = f · 0,10 / alto promedio de los bordes izquierdo y derecho.
- Asimetría: asim = (hIzq − hDer) / (hIzq + hDer). Con el robot de frente vale ~0. CENTRAR la usa para saber si el robot está corrido (documento 5).

## Si el profe pregunta

- **¿Por qué no IA?** En la clase del 27 oct se habló del costo de los datos anotados, del cálculo y de que es una caja negra. Con color, forma y separación alcanza, y cada regla se puede explicar.
- **¿Cómo se midió f?** Con el cono a distancias conocidas: f = h · D / H. Dio 516 px; la teórica (530) daba las distancias ~4 % largas.
- **¿Qué tan exacta es la distancia?** En el F3-03, la pareja medida con cinta a ~1,5 m dio 1,52 m.
- **¿Y si cambia la luz?** Se calibra el color con `Vision/calibrar_naranja.py`.
