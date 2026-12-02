# Vision del proyecto (25 nov): conos naranja, parejas de conos y ArUco
# Camara v2 (IMX219) montada de cabeza: se voltea 180 en la misma camara (sin gastar CPU).
# Angulos: + = a la izquierda del robot, - = a la derecha (como w en la Teensy).
# Posiciones en el marco del robot: x hacia adelante, y hacia la izquierda, en metros.

import math
import time

import cv2
import numpy as np
from parejas import buscarPareja, posicion

ANCHO, ALTO = 640, 480

# ---- Camara (prueba de distancias, 25 nov) ----
F_PX = 516.0            # distancia focal en px a 640 de ancho (~62 grados). 27 nov: era 530 (teorica); 516 medida el 25 nov, y en el F3-03 con 530 la pareja salia ~4 % lejos

# ---- Conos ----
H_CONO_M = 0.24         # 9.5 pulgadas = 24 cm. 26 nov: son los conos del profe, los mismos de la presentacion
H_MIN, H_MAX = 0, 10    # 23 nov: 0-20 (calibrar_naranja.py). 27 nov: 20 -> 10, los bancos de madera del F3-03 (H 10-21) pasaban como cono; los conos dan H 0-3
H_ROJO_MIN = 170        # 27 nov: con la luz del F3-03 la base del cono sale roja (H 177-179); el rojo esta en 0 y en 180
S_MIN, V_MIN = 185, 80  # 25 nov: S 120 -> 170, una caja de carton (S ~125) pasaba como cono; los conos dan S >= 195
                        # 27 nov: 170 -> 185, el reflejo del piso del F3-03 junto a la base (S <= ~175) se pegaba al cono
AREA_MIN = 300          # px, para no tomar puntitos sueltos como cono
AREA_PEDAZO = 60        # 28 nov: px; lo naranja que no pasa como cono entero (tapado por las patas de los bancos
                        # o muy lejos) se devuelve aparte como pedazo, solo con su angulo

# ---- ArUco de la base (27 nov: medido en el F3-03, hoja pegada en la pared con el texto "ID 1") ----
DICCIONARIO = cv2.aruco.DICT_ARUCO_ORIGINAL   # 27 nov: era DICT_4X4_50; con 4x4 no lo detecta
ID_BASE = 1                              # 27 nov: era None (cualquiera)
TAM_ARUCO_M = 0.10                       # lado del cuadro negro, 10 x 10 cm (27 nov: era 0.15). Borde de abajo a 14.5 cm del piso

kernel = np.ones((3, 3), np.uint8)   # 25 nov: con 5x5 se borraba la punta del cono a 2.5 m (5-7 px de ancho)
_parametros = cv2.aruco.DetectorParameters()
_parametros.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX   # 30 nov: esquinas a subpixel; con esquinas
detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(DICCIONARIO), _parametros)  # enteras asim sale a saltos


class Camara:
    def __init__(self):
        from picamera2 import Picamera2
        from libcamera import Transform
        self.cam = Picamera2()
        config = self.cam.create_preview_configuration(
            main={"size": (ANCHO, ALTO), "format": "RGB888"},   # sale en orden BGR, como usa OpenCV
            raw={"size": (1640, 1232)},                         # todo el sensor, achicado a 640x480
            transform=Transform(hflip=1, vflip=1))              # camara de cabeza en el chasis
        self.cam.configure(config)
        self.cam.start()
        time.sleep(1)   # que se ajuste la exposicion

    def foto(self):
        return self.cam.capture_array()

    def cerrar(self):
        self.cam.stop()


def angulo(cx):
    """Angulo en grados de una columna de la imagen (+ izquierda)."""
    return math.degrees(math.atan((ANCHO / 2 - cx) / F_PX))


def mascaraConos(img):
    """Blanco = color de cono. 27 nov: aparte para poder verla con navegacion.py --ver."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mascara = cv2.inRange(hsv, (H_MIN, S_MIN, V_MIN), (H_MAX, 255, 255))
    mascara |= cv2.inRange(hsv, (H_ROJO_MIN, S_MIN, V_MIN), (180, 255, 255))   # 27 nov: el otro extremo del rojo
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel)   # quita puntitos
    # 27 nov: un brillo vertical partia el cono en dos (F3-03, mirando hacia adentro): se rellenan huecos de hasta 6 px
    return cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((1, 7), np.uint8))


def buscarConos(img, mascara=None, pedazos=None):
    """Lista de conos: cx, alto (px), d (m hacia adelante desde la camara), ang (grados).
    28 nov: si se pasa una lista en pedazos, ahi agrega lo naranja que no paso como cono entero (cx, caja, ang)."""
    if mascara is None:
        mascara = mascaraConos(img)
    contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    conos = []
    for c in contornos:
        area = cv2.contourArea(c)
        if area < AREA_PEDAZO:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if area >= AREA_MIN:
            # 27 nov: en el F3-03 el reflejo del piso se pega abajo del cono. El cono es mas ancho en su base,
            # asi que el alto se corta en la ultima fila que tenga al menos el 85 % del ancho maximo (70 % dejaba reflejo de cerca)
            anchos = (mascara[y:y + h, x:x + w] > 0).sum(axis=1)
            iMax = int(anchos.argmax())
            hc = iMax + 1 + int(np.nonzero(anchos[iMax:] >= 0.85 * anchos[iMax])[0][-1])
            # un cono es mas alto que ancho; cortado abajo el alto no sirve para la distancia;
            # 27 nov: cortado a un lado (pareja a ~0.5 m) pierde la punta y el centro se corre
            if hc >= 0.8 * w and y + hc < ALTO - 2 and x > 1 and x + w < ANCHO - 2:
                cx = x + w / 2
                conos.append({"cx": cx, "alto": hc, "caja": (x, y, w, hc),
                              "d": F_PX * H_CONO_M / hc,     # d = f * H / h (camara estenopeica), distancia hacia adelante
                              "ang": angulo(cx)})
                continue
        if pedazos is not None and y + h < ALTO - 2:   # 28 nov: cortado abajo = muy cerca, no se usa
            cx = x + w / 2
            pedazos.append({"cx": cx, "caja": (x, y, w, h), "ang": angulo(cx)})
    return conos


def buscarAruco(img):
    """ArUco de la base: d (m), ang (grados) y asim (0 = de frente). None si no se ve."""
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    esquinas, ids, _ = detector.detectMarkers(gris)
    if ids is None:
        return None
    for k, idm in enumerate(ids.flatten()):
        if ID_BASE is not None and idm != ID_BASE:
            continue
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
    return None


def dibujar(img, conos, pareja, aruco, texto, pedazos=()):
    """Copia de la imagen con lo detectado, para guardar fotos del recorrido."""
    out = img.copy()
    for p in pedazos:                    # 28 nov: pedazos en amarillo
        x, y, w, h = p["caja"]
        cv2.rectangle(out, (x, y), (x + w, y + h), (0, 255, 255), 1)
    for c in conos:
        x, y, w, h = c["caja"]
        cv2.rectangle(out, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.putText(out, f"{c['d']:.2f}m", (x, max(y - 5, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    if pareja is not None:
        cxp = int(ANCHO / 2 - F_PX * math.tan(math.radians(pareja["ang"])))
        cv2.line(out, (cxp, 0), (cxp, ALTO), (255, 0, 0), 2)
    if aruco is not None:
        cv2.polylines(out, [aruco["esquinas"].astype(np.int32)], True, (0, 0, 255), 2)
    cv2.putText(out, texto, (5, ALTO - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return out
