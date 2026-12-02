"""Geometría de las puertas en el marco del robot. x hacia delante, y hacia la izquierda."""

import math
from itertools import combinations


X_CAM_M = 0.08          # desplazamiento de la cámara desde el centro del robot
SEP_PAREJA_M = 0.60     # en el F3-03 se midieron 66 cm
TOL_SEP_M = 0.30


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
               "sobreEje": min(y1, y2) <= 0 <= max(y1, y2),
               "sep": separacion}       # 1 dic: separacion medida (para --corregir con 50 o 66 cm)


def buscarPareja(conos):
    return min(candidatas(conos), key=lambda p: p["d"], default=None)
