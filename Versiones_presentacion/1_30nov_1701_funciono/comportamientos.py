# Comportamientos de la Tarea 8 pasados a Python (25 nov)
# Mismos numeros y la misma logica que Percepcion/Comportamiento.ino (version del video, 10 nov).
# Matriz de la IdeaBoard: {angulo: distancia_cm}, 0 = derecha, 90 = frente, 180 = izquierda, 999 = libre.
#   DEAMBULAR = Braitenberg 3b: cruzado e inhibitorio. Mas estimulo, mas lento; se aleja suave.
#   MIEDO     = Braitenberg 2a: gira en su sitio alejandose; el sentido se decide al entrar.

import math

LIBRE_CM = 999

# Estimulo: 0 a D_LEJOS_CM o mas lejos, 1 a D_CERCA_CM o mas cerca
D_LEJOS_CM = 100
D_CERCA_CM = 50

# Velocidades de cada lado (mm/s): v = V_MAX - K * s del otro lado
V_MAX_MM_S = 150
K_MM_S = 120
ANCHO_MM = 360          # la Teensy usa l + w = 180 mm: la diferencia entre lados es 360 * w

# MIEDO: v = K_MIEDO * s del mismo lado
K_MIEDO_MM_S = 180      # ~29 grados/s
DIF_CLARA = 0.3         # si un lado tiene esto mas de estimulo, el obstaculo esta claro de ese lado

# Transiciones DEAMBULAR <-> MIEDO, con histeresis (cm), mirando solo la franja del camino
# 27 nov: era 40 y 50. El frente se ve bien una matriz si y otra no (cada 1.4 s), y en ese rato
# el robot avanza ~10-15 cm: con 40 entraba a MIEDO con la caja a 27-30 cm
D_MIEDO_ENTRA_CM = 50
D_MIEDO_SALE_CM = 60
MEDIO_ANCHO_CM = 18     # mitad del ancho del robot (26.5 cm en los Sharp) + ~5 cm de margen
T_MIN_ESTADO_S = 0.7    # ~una pasada minimo en cada estado
T_MIEDO_MAX_S = 3.0     # despues de ~90 grados se conforma con 40 cm libres


class Estimulos:
    def __init__(self):
        self.sIzq = 0.0                 # estimulo del lado izquierdo (angulos > 90)
        self.sDer = 0.0                 # estimulo del lado derecho (angulos < 90)
        self.distFrente = LIBRE_CM      # cm libres hacia adelante dentro de la franja del camino
        self.libreIzq = 0.0             # suma de distancias libres de cada mitad (para desempatar MIEDO)
        self.libreDer = 0.0
        self.cercaIzq = LIBRE_CM        # 30 nov: lo mas cerca en los costados (135-180 izq, 0-45 der), para --lado
        self.cercaDer = LIBRE_CM
        self.puntos = []                # 30 nov: (angulo, cm) de todo lo que se vio, para ALINEAR


def calcularEstimulos(matriz):
    e = Estimulos()
    for ang, d in matriz.items():
        dLim = min(d, D_LEJOS_CM)       # 999 = libre cuenta como D_LEJOS_CM
        if ang > 90:
            e.libreIzq += dLim
        elif ang < 90:
            e.libreDer += dLim
        if d >= LIBRE_CM:
            continue
        e.puntos.append((ang, d))
        if ang >= 135:
            e.cercaIzq = min(e.cercaIzq, d)
        elif ang <= 45:
            e.cercaDer = min(e.cercaDer, d)

        # el punto en cm hacia el costado y hacia adelante; solo cuenta si cae en la franja
        rad = math.radians(ang)
        lateral = d * math.cos(rad)
        adelante = d * math.sin(rad)
        if abs(lateral) < MEDIO_ANCHO_CM and adelante < e.distFrente:
            e.distFrente = adelante

        s = (D_LEJOS_CM - d) / (D_LEJOS_CM - D_CERCA_CM)
        s = min(max(s, 0.0), 1.0) * math.sin(rad)   # pesado por sin: al costado no estorba
        if ang > 90:
            e.sIzq = max(e.sIzq, s)
        elif ang < 90:
            e.sDer = max(e.sDer, s)
        else:                           # 90 exacto: cuenta para los dos lados
            e.sIzq = max(e.sIzq, s)
            e.sDer = max(e.sDer, s)
    return e


def deambular(e):
    """Braitenberg 3b. Devuelve (vx en mm/s, w en grados/s)."""
    vIzq = V_MAX_MM_S - K_MM_S * e.sDer
    vDer = V_MAX_MM_S - K_MM_S * e.sIzq
    vx = (vIzq + vDer) / 2
    w = math.degrees((vDer - vIzq) / ANCHO_MM)    # w positivo = gira a la izquierda
    return vx, w


def elegirSentidoMiedo(e):
    """+1 = girar a la izquierda, -1 = a la derecha. Se decide al entrar a MIEDO."""
    if abs(e.sIzq - e.sDer) >= DIF_CLARA:
        return 1 if e.sDer > e.sIzq else -1       # Braitenberg 2a: hacia la rueda lenta
    return 1 if e.libreIzq > e.libreDer else -1   # parejos: hacia la mitad mas libre


def miedo(sentido):
    """Gira en su sitio (vx = 0) para no acercarse mas."""
    return 0.0, math.degrees(sentido * K_MIEDO_MM_S / ANCHO_MM)   # ~29 grados/s
