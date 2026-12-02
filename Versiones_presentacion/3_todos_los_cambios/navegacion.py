# Navegacion del proyecto (25 nov): maquina de estados en la Raspberry Pi 4
# Parte de la Tarea 8 (DEAMBULAR y MIEDO, en comportamientos.py) y le agrega la ruta del croquis,
# las parejas de conos y el ArUco de la base (vision.py).
#
# Modo ruta (sin --seguir, queda de respaldo):
#   ESPERA -> AVANZAR_RUTA -> CONOS -> AVANZAR_RUTA (siguiente punto)
#             AVANZAR_RUTA -> BUSCAR (puerta sin confirmar o avance sin progreso)
#             AVANZAR_RUTA o BUSCAR -> ACOPLAR -> LLEGO
# Modo --seguir (27 nov, el de la presentacion): no usa la ruta, va de pareja en pareja. Ver pasoSeguir().
#   ESPERA -> EXPLORAR -> BUSCAR (3 s sin referencia) -> EXPLORAR (vuelta sin deteccion)
#             EXPLORAR -> IR_HACIA_PAREJA (posicion recordada) -> CONOS o BUSCAR
#             BUSCAR -> IR_HACIA_PAREJA (28 nov: apenas ve una pareja lejana deja de girar)
#             28 nov: con --mapa, un pedazo de cono hacia la siguiente pareja -> IR_HACIA_PAREJA (avanza 1 m y mira)
#             Al confirmar una pareja -> CONOS -> BUSCAR (la cruzo)
#             Al detectar la base sin pareja candidata -> ACOPLAR -> LLEGO
#   ESPERA    = quieto hasta que la Teensy diga HABILITADO (boton). Tambien si se detiene en el camino.
#   En los tres estados de avance, MIEDO interrumpe por obstaculo y luego retoma el objetivo.
#   MIEDO     = el de la Tarea 8, igual
#   ALINEAR   = 30 nov, con --alinear: si llega muy inclinado a la pareja, se detiene, gira hasta quedar
#               perpendicular a la linea de los conos, se corre de lado hasta el eje y vuelve a CONOS
#   ESQUIVAR  = 30 nov, con --lado: ante un obstaculo al frente se corre de lado (sigue mirando la pareja);
#               si el costado esta ocupado o ya se corrio 45 cm sin despejar, gira como en MIEDO
#   BUSCAR    = gira en su lugar para recuperar una referencia visual
#   CONOS     = va al centro de la pareja que ve la camara y la cruza. En modo ruta, de cerca corrige la estima
#               (rumbo y posicion) con donde el croquis dice que esta la pareja (seccion 8 del enunciado)
#   ACOPLAR   = se centra (w) y se acerca (vx) al ArUco (27 nov: sin vy, plan B)
#               30 nov: con un obstaculo antes de la pared del ArUco, ESQUIVAR o MIEDO (antes iba derecho)
#   CENTRAR   = 30 nov, con --centrar: alineado a 0.65 m, mide con la asimetria del ArUco si esta corrido del eje;
#               si lo esta, gira hasta quedar perpendicular a la pared y se corre de lado hasta el eje -> ARRIMAR
#   ARRIMAR   = 28 nov: alineado a 0.65 m sigue derecho hasta que lo frenan los IR (o recorre D_ARRIMAR_M) -> LLEGO
#   LLEGO     = quieto
# En ARRIMAR no se entra a MIEDO, y en CONOS y ACOPLAR (30 nov) solo si el obstaculo esta antes de la pareja
# o de la pared: los conos y la pared de la base tambien salen en la matriz. Ahi guia la camara y los IR de la Teensy quedan de seguridad.
#
# Entra por el USB de la IdeaBoard: la matriz (#matriz) y las velocidades medidas de la Teensy (telemetria 2).
# Sale: "vx,vy,w" (mm/s, mm/s, grados/s); la IdeaBoard se lo pasa a la Teensy.
# Correr por SSH:  python3 navegacion.py         (con --seco hace todo pero no mueve los motores;
#                                                 con --casa usa la ruta corta de prueba RUTA_CASA)
# 27 nov: con --ver abre una ventana con lo que ve la camara. Correrlo desde la Terminal del escritorio
#         (por VNC), no por SSH. En la presentacion se corre sin --ver.
# 27 nov: con --seguir --parejas N va de pareja en pareja (N = parejas del recorrido; si no se pone, 5).
# --seguir --salida normal|lluvia: puerta frontal y primer desvio a la derecha|izquierda.
#   28 nov: si en T_ESPERAR_PUERTA_S no ve la puerta frontal, arranca igual (como --seguir) hasta cruzar la primera.
# Se detiene con Ctrl+C, con el boton de la Teensy o si se cae el SSH. Siempre termina mandando 0,0,0.
# Guarda un registro .csv y fotos de cada cambio de estado en la carpeta registros/.

import argparse
import csv
import glob
import math
import os
import signal
import sys
import time

import comportamientos
from comportamientos import (calcularEstimulos, deambular, miedo, elegirSentidoMiedo,
                             D_MIEDO_ENTRA_CM, D_MIEDO_SALE_CM, T_MIN_ESTADO_S, T_MIEDO_MAX_S)
from parejas import buscarPareja, candidatas, posicion, X_CAM_M, SEP_PAREJA_M

T_CICLO = 0.1           # s, 10 ciclos por segundo

# ---- Ruta: croquis del enunciado (p. 4). APROXIMADA: ajustar con lo medido en el TEC ----
# El robot arranca en el Inicio mirando hacia la salida del aula.
# x = metros hacia adelante desde el Inicio, y = metros hacia la izquierda (negativo = derecha)
# En las parejas se supone que la linea entre los dos conos es perpendicular al tramo que llega.
# Si una pareja esta a otro angulo, se pone como cuarto valor (grados de la linea entre conos).
RUTA = [
    (2.8, 0.0, "conos"),    # P1 conos de la salida del aula
    (3.2, 0.0, "punto"),    # P2 esquina del pasillo (gira a la derecha)
    (3.2, -4.2, "conos"),   # P3 conos sobre el obstaculo fijo
    (3.2, -6.5, "punto"),   # P4 frente a la puerta
    (4.7, -6.5, "conos"),   # P5 conos de la puerta del F3-03
    (7.7, -3.9, "conos"),   # P6 pareja en diagonal
    (11.6, -2.5, "conos"),  # P7 pareja del pasillo entre mesas
    (15.0, -2.7, "base"),   # P8 base con el ArUco
]
# Ruta corta para probar en el pasillo de la casa (python3 navegacion.py --casa):
# una pareja de conos recta adelante y el ArUco pegado en la pared del fondo. Ajustar a lo que mida el pasillo.
RUTA_CASA = [
    (1.5, 0.0, "conos"),
    (3.0, 0.0, "base"),
]
R_LLEGADA_M = 0.20      # a esta distancia del punto (o si ya lo paso) se da por alcanzado
K_RUMBO = 1.0           # grados/s de giro por cada grado de error hacia el punto
W_DESTINO_MAX = 40      # grados/s
W_MAX = 45              # grados/s, limite total
# 30 nov: --lado (David): ante un obstaculo, primero correrse de lado en vez de girar (la camara no pierde la pareja)
V_LADO = 100            # mm/s de lado (Teensy 30nov_lado_b: de 80 a 120 va parejo)
D_LADO_LIBRE_CM = 30    # el costado tiene que estar libre al menos esto (los Sharp de los lados ven hasta 35 cm)
D_LADO_MIN_M = 0.15     # se corre al menos esto antes de volver a avanzar
D_LADO_MAX_M = 0.45     # si ya se corrio esto y el frente sigue tapado, gira como siempre (MIEDO)
T_LADO_MAX_S = 6.0
ANG_LADO_OBJETIVO = 10  # grados: con el objetivo mas de lado que esto, se corre hacia ese lado
T_PASAR_LADO_S = 0.8    # despues de correrse, en CONOS sigue derecho esto antes de volver a apuntar (sim: 0 s 18/20 y 12 roces de cono; 0.8 s 19/20 y 7; 1.5 s 20/20 y 19)
# 30 nov (David, --alinear): en la puerta del F3-03 llego inclinado y las ruedas tocaron los conos
D_ALINEAR_M = 1.3       # se alinea con la pareja a esta distancia o menos
ANG_ALINEAR = 15        # grados entre el frente y la perpendicular a la linea de los conos para alinearse
T_MIRAR_ALINEAR_S = 0.8 # quieto, promedia la pareja este tiempo (la linea entre conos sale con ruido)
TOL_GIRO_ALINEAR = 3    # grados
TOL_LADO_ALINEAR_M = 0.0   # 30 nov: era 0.04 (se detenia 4 cm antes del eje, siempre del mismo lado): ahora hasta pasarlo
# 30 nov (David, --corregir): alineada, quieto mira los conos con la camara y se corre al centro de la pareja
T_VERIFICAR_S = 0.5     # mira quieto este tiempo
SEP_CONOS_M = 0.66      # separacion medida en el F3-03 (centro a centro). 1 dic: solo si no se midio en ALINEAR
D_CORREGIR_MIN_M = 0.03 # corrido menos que esto: no corrige
D_CORREGIR_MAX_M = 0.30 # como mucho se corre esto por vez
N_CORREGIR = 2          # veces que corrige como maximo (despues de cada una vuelve a mirar)
# 1 dic (David): confirma con los DOS conos (de frente: a casi la misma distancia, o sea de altura parecida, y a la
# separacion medida). Si ve uno o ninguno (de cerca se salen de la foto), retrocede un tramo y vuelve a mirar
D_RETRO_VER_M = 0.10    # tramo hacia atras
N_RETRO_VER = 3         # tramos como maximo (30 cm)
DIF_PROF_MAX_M = 0.15   # diferencia maxima de distancia entre los dos conos de la pareja
# 30 nov (--centrar): prueba_aruco.py en el F3-03 a ~0.7 m. Con esquinas a subpixel, asim - ASIM_CERO ~ K_ASIM_M * sen(beta) / d,
# beta = angulo entre el frente y la perpendicular a la pared (+ = el robot esta a la izquierda del eje). K medido 0.056-0.074
ASIM_CERO = -0.0013     # asim con el robot centrado y de frente
K_ASIM_M = 0.064
T_MIRAR_CENTRAR_S = 0.8 # quieto, promedia la asimetria
D_CENTRAR_MIN_M = 0.05  # corrido menos que esto: arrima como antes
TOL_LADO_CENTRAR_M = 0.03
D_OBST_CENTRAR_M = 0.6  # algo que no es la pared a menos de esto: no se corre de lado (a la derecha del ArUco hay una cerca)
T_CENTRAR_MAX_S = 12.0
T_ALINEAR_MAX_S = 20.0  # 30 nov: era 12, luego 15; en la puerta (+45 grados, ~0.95 m de lado) se acabo a los 15 s
D_CAJA_ALINEAR_M = 0.8  # 30 nov (David): algo que no es cono a menos de esto: no se corre de lado (no ve los costados)
R_CONO_ALINEAR_M = 0.25 # un punto de la matriz a menos de esto de un cono de la pareja es el cono
D_PREVIA_ALINEAR_M = 0.8  # con caja cerca va a este punto del eje antes de la pareja, avanzando de frente
# 1 dic (David): con caja cerca, antes de moverse gira a mirar el camino al eje con los sensores de enfrente
D_PREVIA_MIN_M = 0.7    # mas cerca de la pareja no hay lugar para ir al eje (la camara ya no ve los dos conos)
N_MATRICES_REVISAR = 3  # quieto mirando el camino, espera estas matrices nuevas (el frente sale bien una si y otra no)
MARGEN_CAMINO_CM = 20   # el camino tiene que estar libre hasta el punto del eje y esto mas
T_IR_EJE_MAX_S = 30.0   # ir al eje de frente tarda mas (dos giros, mirar el camino y avanzar): sim a 54 grados ~20 s
# Si no puede ir al eje, cruza como viene solo si cabe: (separacion - base) * cos(inclinacion) >= ancho + 2 * margen
ANCHO_ROBOT_M = 0.265   # en los Sharp (en las ruedas 23.5 cm, medido por David)
BASE_CONO_M = 0.14      # ancho de la base del cono (aprox.: falta medirlo)
MARGEN_CONO_M = 0.02    # por lado
ANG_CABE_MAX = 35       # y nunca con mas inclinacion que esto (sim: a 54 grados el marco de la puerta lo asustaba)
# 1 dic (David): si no cabe, no se queda quieto: mira a la pareja, retrocede por donde vino y vuelve a mirar
D_RETRO_M = 0.15        # cuanto retrocede cada vez (por donde acaba de pasar: atras no tiene sensores)
N_RETRO = 2             # veces por pareja (en el F3-03, ~25-30 cm detras de la puerta hay un desnivel)
V_RETRO = 80            # mm/s hacia atras
T_SIN_DESTINO_S = 2.0   # al salir de MIEDO avanza como en la Tarea 8 antes de volver a apuntar al punto
D_PROGRESO_M = 0.10     # reduccion minima de distancia estimada al objetivo
T_SIN_PROGRESO_S = 8.0  # incluye margen para girar hacia un objetivo que quedo atras

# ---- CONOS ----
D_VER_CONOS_M = 2.5     # mas lejos la pareja se ve muy chica
TOL_CONOS_M = 2.0       # la pareja vista tiene que estar a menos de esto de donde dice el croquis
V_CONOS = 150           # mm/s
V_CONOS_CERCA = 100     # mm/s, con la pareja a menos de 1 m
K_CONOS = 1.5           # grados/s por grado de error
PASAR_M = 0.35          # cuanto sigue despues del centro de la pareja (que los conos queden atras al girar)
D_COMPROMISO_M = 1.0    # vista mas cerca que esto, la cruza aunque la pierda (de cerca los conos salen de la imagen)
T_PERDIDA_S = 2.0       # tiempo para recuperar la referencia antes de dejar el seguimiento visual
CORREGIR_CON_CONOS = True
D_CORREGIR_M = 1.5      # solo se corrige con la pareja cerca (de lejos la distancia es menos precisa)
K_CORR, K_CORR_TH = 0.3, 0.0   # posicion y rumbo: cuanto se acerca la estima a la pareja en cada cuadro (0 a 1). 27 nov: rumbo era 0.3; en el F3-03 el reflejo del piso tuerce ~10 grados la linea entre conos
TOL_TH_CORR = 45        # si el rumbo de la pareja difiere mas que esto, no se usa

# ---- ACOPLAR ----
D_VER_ARUCO_M = 4.0     # 28 nov: era 3.0; en el F3-03 lo vio a 3.2-3.5 m y lo ignoraba
T_PERDIDA_ARUCO_S = 4.0 # 28 nov: si lo pierde, gira hacia donde lo vio antes de rendirse (era 3.0)
W_VOLVER_ARUCO = 20     # 28 nov: grados/s al volver hacia el ArUco (a 45 se paso de largo y no lo vio)
ANG_GIRAR_ARUCO = 12    # 28 nov: con el ArUco mas de lado que esto, primero gira sin avanzar
T_HUECO_ARUCO_S = 0.3   # 30 nov: si falta en una o dos fotos sigue con el ultimo comando (parando, las ruedas
                        # tardan ~0.7 s en volver a arrancar: en la casa avanzo a ~60 mm/s en vez de 100)
D_ACOPLE_M = 0.65       # distancia final camara-ArUco. 27 nov: era 0.30; en el F3-03 mas cerca de ~0.58 m el ArUco se sale por arriba de la imagen
K_AR_VX = 300           # mm/s por metro de error
V_AR_MAX = 100          # mm/s
K_AR_W = 1.0            # grados/s por grado
W_AR_MAX = 20           # grados/s
D_LATERAL_M = 0.8       # de cerca la perspectiva ya se nota: ahi se corrige de lado
K_AR_VY = 2000          # mm/s por unidad de asimetria
VY_AR_MAX = 0           # mm/s. 27 nov plan B: de lado no arranca (era 60)
SIGNO_VY = 1            # +1 si vy positivo mueve el robot a la izquierda (30 nov: confirmado con prueba_lado.py)
TOL_D_M, TOL_ANG, TOL_ASIM = 0.03, 3.0, 1.0   # 27 nov plan B: sin vy no se corrige la asimetria (era 0.01)
N_ALINEADO = 5          # ciclos seguidos alineado para darlo por acoplado
# 28 nov: ARRIMAR. Despues de alinearse a 0.65 m sigue derecho hasta la pared (de mas cerca el ArUco se sale de
# la imagen). Lo frenan los IR de la Teensy; si no lo frenan, para al recorrer D_ARRIMAR_M por estima
V_ARRIMAR = 100         # mm/s (mas lento las ruedas se paran a ratos)
D_ARRIMAR_M = 0.45      # maximo a recorrer. Ajustar con lo que se mida entre el frente del robot y la pared en LLEGO

# ---- SEGUIR (27 nov, python3 navegacion.py --seguir) ----
D_SEGUIR_M = 4.5        # parejas mas lejos solo se recuerdan (hacia donde estan). En el F3-03 se vieron a 3.4-4.3 m
TOL_MISMA_M = 1.0       # en CONOS, una pareja a menos de esto de la que va siguiendo es la misma
MARGEN_CERCA_M = 0.3    # 28 nov: en IR_HACIA_PAREJA tambien sirve una pareja hasta esto mas lejos que la recordada
R_CRUZADA_M = 0.8       # conos a menos de esto del centro de una pareja ya cruzada no cuentan
D_CRUCE_RECORDADO_M = 2.0  # 30 nov: pareja perdida en CONOS a menos de esto: al llegar a su zona cuenta como
                        # cruzada (en la casa no la conto y despues volvio hacia uno de sus conos)
W_BUSCAR = 45           # grados/s, girando en su lugar. 28 nov: era 30 (David: los giros duraban mucho)
T_MIRAR_S = 0.4         # 28 nov: girando seguido la imagen sale movida y casi no arma parejas (F3-03):
PASO_BUSCAR_DEG = 30    # mira quieto T_MIRAR_S y gira este angulo (medido con la estima), y repite.
T_TRAMO_MAX_S = 2.5     # por tiempo cada tramo giraba solo ~10 grados (las ruedas tardan ~0.5 s en arrancar)
T_VUELTA_S = 30.0       # tope de tiempo de una busqueda; normalmente termina al completar 360 grados
GIROS = {"izq": 1, "der": -1}   # 28 nov: --giros izq,der,...: hacia donde buscar despues de cada pareja
# 28 nov: mapa aproximado del F3-03 saliendo de la puerta (--mapa lab), con la estima de las corridas del 28 nov.
# x adelante desde el inicio, y a la izquierda. Solo guia: hacia donde buscar y avanzar; la camara decide.
# 28 nov: promedio de las corridas de 17:39 y 17:53 (antes pareja 3 en (8.6, 2.9) y base en (11.9, 1.4))
# 28 nov: "pista" = recorrido completo sin lluvia, PROVISIONAL: arranca ~2.3 m antes de la pareja de la rampa,
# mirandola. Pasillo segun el croquis (pareja 2 a la derecha, despues la puerta a la izquierda) y el laboratorio
# con lo medido (mapa lab corrido a la puerta del croquis). Corregir con el registro de la primera corrida.
MAPAS = {"lab": {"parejas": [(1.6, 0.0), (4.7, 3.1), (8.6, 3.9)], "base": (12.15, 3.25)},
         # 30 nov: pista corregida con la corrida de 15:19 (arranque ~3.1 m antes de la pareja de la rampa, mirandola);
         # la pareja 4 sale del mapa lab (en la corrida una caja tapaba un cono). Antes: (2.4, 0), (2.8, -4.2),
         # (4.3, -6.5), (7.4, -3.4), (11.3, -2.6) y base (14.8, -3.25)
         "pista": {"parejas": [(3.05, -0.23), (3.86, -5.03), (5.39, -7.02), (8.49, -3.92), (12.40, -3.28)],
                   "base": (16.04, -3.83)}}
# 28 nov: lluvia (la rampa no tiene techo). Desde la pareja 2 el recorrido es el de "pista", asi que el mapa se
# cuelga de la pareja 2 (ancla, indice 1) donde de verdad se cruzo; antes de cruzarla no hay mapa (solo --giros).
# giro = cuanto esta girado el arranque respecto al mapa pista: A = pasillo largo frente a la rampa (arranca
# mirando hacia la rampa, 180), B = pasillo a la izquierda de la rampa, en linea con la pareja 2 (90).
for _nombre, _giro in (("lluviaA", 180.0), ("lluviaB", 90.0)):
    MAPAS[_nombre] = dict(MAPAS["pista"], ancla=1, giro=_giro)
TOL_LEJANA_MAPA_M = 2.0 # 28 nov: con --mapa, una pareja lejana (mas de D_SEGUIR_M) solo sirve si esta a menos de esto
                        # de donde el mapa dice que esta la siguiente (que no se vaya a otra pareja vista de lejos)
# 28 nov: con un cono solo (sin su pareja) se acerca para ver el otro
D_CONO_SUELTO_M = 0.6   # se acerca hasta esto antes del cono
D_CONO_MIN_M = 0.9      # un cono suelto mas cerca que esto no se usa (ya deberia verse la pareja)
R_CONO_VISITADO_M = 0.5 # a un cono al que ya se acerco no vuelve
# 28 nov: pedazos de cono (tapados por las patas de los bancos o muy lejos; vision.py). Solo con --mapa
ANG_PEDAZO_MAPA = 30    # grados: el pedazo tiene que estar hacia donde el mapa dice que esta la siguiente pareja
D_PEDAZO_M = 1.0        # avanza este tramo hacia el pedazo y vuelve a mirar
N_PEDAZOS = 2           # intentos por pareja; despues no hace caso a pedazos hasta cruzar la siguiente
TOL_MAPA_PEDAZO_M = 1.5 # un cono entero y un pedazo sirven de pareja si el centro queda a menos de esto del mapa
ANG_FRENTE_SALIDA = 25  # grados desde el frente hasta el centro de la primera puerta
T_ESPERAR_PUERTA_S = 3.0  # 28 nov: si no ve la puerta frontal en este tiempo, arranca igual (David; regla del minuto)
ANG_EJE_SALIDA = 35     # desviacion maxima de la primera puerta respecto a la transversal
MARGEN_LADO_M = 0.20    # ignorar centros casi sobre el eje al elegir el desvio
EMPATE_PUERTAS_M = 0.20 # diferencia de distancia insuficiente para elegir entre dos puertas
T_AVANZAR_S = 3.0       # tiempo de EXPLORAR sin referencia antes de girar en BUSCAR
D_SEGUIR_DERECHO_M = 3.0   # si en una vuelta no vio nada, va hacia un punto a esto despues de la ultima pareja
N_PAREJAS = 5           # parejas del croquis (P1, P3, P5, P6, P7). Despues de la ultima solo busca el ArUco.
                        # Se cambia con --parejas N (desde la puerta del F3-03 son 3). Asi no se devuelve
                        # por una pareja vieja si la estima ya se desvio mucho

MAX_FOTOS = 60

# 30 nov (David, --rapido): en la corrida de 16:10 (235 s) el tiempo se fue en CONOS 133 s, IR_HACIA_PAREJA 35 s,
# ACOPLAR 30 s y ALINEAR 15 s. La Teensy limita cada rueda a 6 rad/s (180 mm/s hacia adelante).
# ARRIMAR y los umbrales de MIEDO quedan iguales.
RAPIDO = {"V_CONOS": 180, "V_CONOS_CERCA": 130, "V_AR_MAX": 150, "K_AR_VX": 450, "W_BUSCAR": 60, "V_LADO": 120}
V_DEAMBULAR_RAPIDO = 180   # comportamientos.V_MAX_MM_S (EXPLORAR e IR_HACIA_PAREJA), era 150


def aplicarRapido():
    globals().update(RAPIDO)
    comportamientos.V_MAX_MM_S = V_DEAMBULAR_RAPIDO


def limitar(v, maximo):
    return max(-maximo, min(maximo, v))


def normalizar(ang):
    """Angulo en grados entre -180 y 180."""
    return (ang + 180) % 360 - 180


# ================= ESTIMA =================
class Estima:
    """Posicion por estima: x, y en m (marco del Inicio) y th en grados (+ = izquierda)."""
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.th = 0.0

    def mover(self, vx, vy, w, dt):
        """vx, vy en mm/s (marco del robot), w en grados/s, dt en s."""
        a = math.radians(self.th + w * dt / 2)    # rumbo a la mitad del paso
        self.x += (vx * math.cos(a) - vy * math.sin(a)) * dt / 1000
        self.y += (vx * math.sin(a) + vy * math.cos(a)) * dt / 1000
        self.th = normalizar(self.th + w * dt)

    def aGlobal(self, xr, yr):
        """De un punto en el marco del robot a coordenadas del Inicio."""
        a = math.radians(self.th)
        return self.x + xr * math.cos(a) - yr * math.sin(a), self.y + xr * math.sin(a) + yr * math.cos(a)


# ================= MAQUINA DE ESTADOS =================
class Maquina:
    def __init__(self, seguir=False, salida=None):
        self.seguir = seguir          # 27 nov: --seguir
        self.salida = salida
        self.ejeSalida = None         # normal a la primera puerta, en el marco del inicio
        self.sinFrontal = False       # 28 nov: arranco sin ver la puerta frontal; la primera pareja puede estar de lado
        self.nParejas = N_PAREJAS
        self.cruzadas = []            # centros de las parejas ya cruzadas (solo en --seguir)
        self.centro = None            # centro de la pareja que va siguiendo
        self.otra = None              # donde vio otra pareja por ultima vez
        self.sentidoBuscar = 1
        self.giros = []               # 28 nov: --giros (+1 izquierda, -1 derecha), uno por pareja cruzada
        self.mapa = None              # 28 nov: --mapa (posiciones aproximadas, solo como guia)
        self.conosVisitados = []      # 28 nov: conos sueltos a los que ya se acerco
        self.yendoACono = None
        self.yendoAPedazo = False     # 28 nov: va hacia un pedazo de cono
        self.nPedazos = 0             # 28 nov: intentos con pedazos para la pareja que sigue
        self.fase, self.tFase, self.thFase = "mirar", 0.0, 0.0   # 28 nov: tramos de BUSCAR
        self.girado, self.inicioBusqueda = 0.0, None
        self.thAruco = 0.0            # 28 nov: rumbo (estima) donde se vio el ArUco por ultima vez
        self.dAruco = 99.0            # 30 nov: ultima distancia al ArUco (para no esquivar la pared)
        self.puntoAruco = None        # 30 nov: donde esta el ArUco (estima), para elegir el lado al esquivar
        self.cmdAcoplar = (0, 0, 0)   # 30 nov: ultimo comando con el ArUco a la vista
        self.estado = "ESPERA"
        self.activacion = "inicio del programa; esperando habilitacion de la Teensy y matriz"
        self.tEntrada = 0.0
        self.distReferencia = None
        self.tProgreso = 0.0
        self.punto = 0                # indice en RUTA
        self.estima = Estima()
        self.e = None                 # ultimos estimulos (llega una matriz cada 0.72 s)
        self.arrancado = False
        self.sentidoMiedo = -1
        self.lado = False             # 30 nov: --lado (ESQUIVAR en vez de MIEDO cuando se puede)
        self.sentidoLado = 1
        self.usarAlinear = False      # 30 nov: --alinear
        self.usarCentrar = False      # 30 nov: --centrar
        self.centrado = False         # 30 nov: ya se centro frente al ArUco (una vez por ACOPLAR)
        self.faseCentrar, self.tFaseCentrar, self.vistasCentrar, self.puntosCentrar = "mirar", 0.0, [], []
        self.arucoGlobal, self.ejePared = None, None
        self.alineada = False         # 30 nov: ya se alineo con la pareja que sigue (una vez por pareja)
        self.conPedazo = False        # 30 nov: la pareja que sigue se vio como cono entero y pedazo
        self.cruceAlineado = False    # 30 nov: se alineo con la pareja: cruza por el eje sin volver a apuntar
        self.usarCorregir = False     # 30 nov: --corregir
        self.conosVistos = []         # 30 nov: conos de la ultima foto (los pone main), para --corregir
        self.verVistos, self.nCorregir, self.avisoAlinear, self.signoLado = [], 0, "", 1
        self.ultimoSentido = 0        # 30 nov: hacia donde se corrio por ultima vez (+1 izquierda, -1 derecha, 0 no se corrio)
        self.corrInicio, self.corrDir, self.corrMeta = (0.0, 0.0), (0.0, 1.0), 0.0
        self.faseAlinear, self.tFaseAlinear, self.vistasAlinear, self.ejeAlinear = "mirar", 0.0, [], None
        self.puntosAlinear, self.previaAlinear = [], None   # 30 nov: lo que vio la matriz y el punto del eje
        self.sepAlinear, self.nMatrices = SEP_CONOS_M, 0   # 1 dic: separacion medida y matrices al mirar el camino
        self.nRetro, self.inicioRetro, self.nVerRetro = 0, None, 0   # 1 dic (David): veces que retrocedio y desde donde
        self.inicioLado = (0.0, 0.0)
        self.tSalidaLado = -100.0
        self.tSalidaMiedo = -100.0
        self.objetivoCruce = None     # punto un poco despues del centro de la pareja
        self.dirCruce = (1.0, 0.0)    # direccion en que la cruza
        self.dPareja = 99.0           # distancia a la que se vio la pareja la ultima vez
        self.tVisto = 0.0             # ultima vez que se vio la pareja o el ArUco
        self.nAlineado = 0
        self.avisos = []              # cambios de estado para el registro

    def cambiar(self, nuevo, t, activacion):
        anterior = self.estado
        self.estado = nuevo
        self.tEntrada = t
        self.distReferencia = None
        self.activacion = activacion
        self.avisos.append(f"{nuevo} <- {anterior} | activacion={activacion}")

    def retomarAvance(self, t, activacion):
        if self.enSalida():
            self.buscarPuertaSalida(t, activacion)
            return
        if not self.seguir:
            nuevo = "AVANZAR_RUTA"
        elif self.otra is not None:
            nuevo = "IR_HACIA_PAREJA"
        else:
            nuevo = "EXPLORAR"
        self.cambiar(nuevo, t, activacion)

    def sinProgreso(self, t, distancia):
        if self.distReferencia is None or self.distReferencia - distancia >= D_PROGRESO_M:
            self.distReferencia = distancia
            self.tProgreso = t
        return t - self.tProgreso >= T_SIN_PROGRESO_S

    def esquivarOMiedo(self, t, e, aviso):
        """30 nov: con --lado y el costado libre, ESQUIVAR (de lado); si no, MIEDO como siempre."""
        sentido = self.ladoParaEsquivar(e) if self.lado else None
        if sentido is None:
            self.sentidoMiedo = elegirSentidoMiedo(e)
            self.cambiar("MIEDO", t, aviso)
            return
        self.sentidoLado = sentido
        self.inicioLado = (self.estima.x, self.estima.y)
        self.cambiar("ESQUIVAR", t, aviso + (": se corre a la izquierda" if sentido > 0 else ": se corre a la derecha"))

    def ladoParaEsquivar(self, e):
        """30 nov: +1 izquierda, -1 derecha, o None si los dos costados estan ocupados.
        Primero el lado del objetivo si esta claramente de un lado; si no, el mas libre (como MIEDO)."""
        libre = {1: e.cercaIzq >= D_LADO_LIBRE_CM, -1: e.cercaDer >= D_LADO_LIBRE_CM}
        objetivo = {"CONOS": self.centro, "ACOPLAR": self.puntoAruco}.get(self.estado, self.otra)
        preferido = elegirSentidoMiedo(e)
        if objetivo is not None and abs(self.errorRumbo(*objetivo)) > ANG_LADO_OBJETIVO:
            preferido = 1 if self.errorRumbo(*objetivo) > 0 else -1
        for s in (preferido, -preferido):
            if libre[s]:
                return s
        return None

    def revisarEsquivar(self, t, eNuevo):
        corrido = self.distA(self.inicioLado)
        if eNuevo is not None:
            cerca = eNuevo.cercaIzq if self.sentidoLado > 0 else eNuevo.cercaDer
            if cerca < D_LADO_LIBRE_CM:                 # se tapo el costado: girar como siempre
                self.sentidoMiedo = elegirSentidoMiedo(eNuevo)
                self.cambiar("MIEDO", t, f"costado ocupado a {cerca:.0f} cm al correrse")
                return
            if eNuevo.distFrente > D_MIEDO_SALE_CM and corrido >= D_LADO_MIN_M:
                self.tSalidaMiedo = self.tSalidaLado = t   # avanza derecho un rato antes de volver a apuntar
                self.retomarAvance(t, f"frente libre ({eNuevo.distFrente:.0f} cm) tras correrse {corrido:.2f} m")
                return
        if corrido >= D_LADO_MAX_M or t - self.tEntrada > T_LADO_MAX_S:
            if self.e is not None:
                self.sentidoMiedo = elegirSentidoMiedo(self.e)
            self.cambiar("MIEDO", t, f"se corrio {corrido:.2f} m y el frente sigue tapado")

    def revisarSalidaMiedo(self, t, eNuevo):
        tEst = t - self.tEntrada
        if eNuevo is None or tEst < T_MIN_ESTADO_S:
            return

        frente = eNuevo.distFrente
        if frente > D_MIEDO_SALE_CM:
            activacion = f"frente libre ({frente:.0f} cm > {D_MIEDO_SALE_CM:g} cm)"
        elif tEst >= T_MIEDO_MAX_S and frente >= D_MIEDO_ENTRA_CM:
            activacion = (f"giro de {tEst:.1f} s y frente de "
                          f"{frente:.0f} cm (minimo {D_MIEDO_ENTRA_CM:g} cm)")
        else:
            return

        self.tSalidaMiedo = t
        self.retomarAvance(t, activacion)

    def siguientePunto(self, t, aviso):
        self.punto += 1
        if self.punto >= len(RUTA):
            self.punto = len(RUTA) - 1
            self.cambiar("LLEGO", t, aviso)
        elif self.estado != "AVANZAR_RUTA":
            self.cambiar("AVANZAR_RUTA", t, aviso)
        else:
            self.distReferencia = None
            self.avisos.append(aviso)

    def distA(self, p):
        return math.hypot(p[0] - self.estima.x, p[1] - self.estima.y)

    def errorRumbo(self, px, py):
        """Grados que le faltan para mirar hacia el punto (+ = girar a la izquierda)."""
        rumbo = math.degrees(math.atan2(py - self.estima.y, px - self.estima.x))
        return normalizar(rumbo - self.estima.th)

    def alcanzado(self):
        """El punto actual se da por alcanzado si esta cerca o si ya lo paso (visto desde el punto anterior)."""
        px, py = RUTA[self.punto][0], RUTA[self.punto][1]
        qx, qy = (RUTA[self.punto - 1][0], RUTA[self.punto - 1][1]) if self.punto > 0 else (0.0, 0.0)
        dx, dy = px - qx, py - qy
        yaPaso = (self.estima.x - px) * dx + (self.estima.y - py) * dy > 0
        return yaPaso or self.distA((px, py)) < R_LLEGADA_M

    def lineaPareja(self):
        """Angulo (grados) de la linea entre los conos de la pareja actual, segun la ruta."""
        p = RUTA[self.punto]
        if len(p) > 3:
            return p[3]
        q = RUTA[self.punto - 1] if self.punto > 0 else (0.0, 0.0)
        return math.degrees(math.atan2(p[1] - q[1], p[0] - q[0])) + 90   # perpendicular al tramo

    def parejaEsperada(self, pareja, px, py):
        """La pareja vista sirve si esta cerca y donde el croquis dice que va la siguiente."""
        if pareja is None or pareja["d"] > D_VER_CONOS_M:
            return False
        gx, gy = self.estima.aGlobal(pareja["x"], pareja["y"])
        return math.hypot(gx - px, gy - py) < TOL_CONOS_M

    def corregirConPareja(self, pareja, px, py):
        """Seccion 8: con la pareja cerca, la estima se acerca a lo que dice el croquis."""
        # rumbo: la linea entre los conos se conoce del croquis; la vista desde el robot da el rumbo
        thPareja = normalizar(self.lineaPareja() - pareja["linea"])
        if abs(normalizar(thPareja - self.estima.th)) > 90:     # la linea no tiene sentido: 0 o 180
            thPareja = normalizar(thPareja + 180)
        dif = normalizar(thPareja - self.estima.th)
        if abs(dif) > TOL_TH_CORR:
            return                                               # no cuadra: mejor no usarla
        self.estima.th = normalizar(self.estima.th + K_CORR_TH * dif)
        # posicion: el centro de la pareja esta donde dice el croquis
        a = math.radians(self.estima.th)
        xPareja = px - (pareja["x"] * math.cos(a) - pareja["y"] * math.sin(a))
        yPareja = py - (pareja["x"] * math.sin(a) + pareja["y"] * math.cos(a))
        self.estima.x += K_CORR * (xPareja - self.estima.x)
        self.estima.y += K_CORR * (yPareja - self.estima.y)

    def puntoDeCruce(self, pareja):
        """Un poco despues del centro de la pareja, en la direccion en que se acerca el robot."""
        gx, gy = self.estima.aGlobal(pareja["x"], pareja["y"])
        dx, dy = gx - self.estima.x, gy - self.estima.y
        n = math.hypot(dx, dy) or 1.0
        self.dirCruce = (dx / n, dy / n)
        return gx + PASAR_M * dx / n, gy + PASAR_M * dy / n

    def cruzo(self):
        """Ya llego al punto de cruce o lo paso."""
        ox, oy = self.objetivoCruce
        yaPaso = (self.estima.x - ox) * self.dirCruce[0] + (self.estima.y - oy) * self.dirCruce[1] > 0
        return yaPaso or self.distA(self.objetivoCruce) < 0.05

    def paso(self, t, eNuevo, pareja, aruco, habilitada, cono=None, pedazo=None):
        """Un ciclo: revisa transiciones y devuelve (vx, vy, w)."""
        if eNuevo is not None:
            self.e = eNuevo
        # Teensy detenida (boton, IR o falla): quieto; al volver a habilitarla sigue donde iba
        if not habilitada:
            if self.estado == "ARRIMAR":        # 28 nov: lo frenaron los IR frente a la pared: ya llego
                self.cambiar("LLEGO", t, "parqueado: la Teensy freno (IR) frente a la pared")
                return 0, 0, 0
            if self.estado in ("CONOS", "ALINEAR"):
                self.otra = self.centro         # --seguir: al volver, buscarla de ese lado
            if self.estado not in ("ESPERA", "LLEGO"):
                self.cambiar("ESPERA", t, "Teensy detenida")
            return 0, 0, 0
        if self.estado == "LLEGO":
            return 0, 0, 0
        if self.estado == "ESPERA":
            if self.e is None:
                return 0, 0, 0                  # todavia no llega la primera matriz
            if not self.arrancado:              # primera vez: la estima arranca en el Inicio
                self.estima = Estima()
                self.punto = 0
                self.arrancado = True
            self.retomarAvance(t, "Teensy habilitada y matriz disponible")
        if self.estado == "CENTRAR":            # 30 nov: --centrar
            return self.centrar(t, aruco, eNuevo)
        if self.estado == "ARRIMAR":            # 28 nov: igual en los dos modos
            return self.arrimar(t, aruco)
        if self.seguir:
            return self.pasoSeguir(t, eNuevo, pareja, aruco, cono, pedazo)

        px, py, tipo = RUTA[self.punto][:3]
        tEst = t - self.tEntrada

        # ---------- transiciones ----------
        if self.estado in ("AVANZAR_RUTA", "BUSCAR"):
            distancia = self.distA((px, py))
            enZonaPuerta = tipo == "conos" and distancia < R_LLEGADA_M
            if (self.estado == "AVANZAR_RUTA" and eNuevo is not None
                    and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S):
                self.sentidoMiedo = elegirSentidoMiedo(eNuevo)
                self.cambiar("MIEDO", t, f"frente a {eNuevo.distFrente:.0f} cm")
            elif tipo == "conos" and self.parejaEsperada(pareja, px, py):
                self.objetivoCruce = self.puntoDeCruce(pareja)
                self.dPareja = pareja["d"]
                self.tVisto = t
                self.cambiar("CONOS", t, f"P{self.punto + 1} a {pareja['d']:.2f} m")
            elif tipo == "base" and aruco is not None and aruco["d"] < D_VER_ARUCO_M:
                self.entrarAcoplar(t, aruco)
            elif self.estado == "BUSCAR":
                if tEst >= T_VUELTA_S:
                    if enZonaPuerta:
                        self.siguientePunto(t, f"P{self.punto + 1} omitido tras buscar sin confirmar la puerta")
                    else:
                        self.cambiar("AVANZAR_RUTA", t, f"fin de busqueda, reintentar P{self.punto + 1}")
            elif enZonaPuerta:
                self.entrarBuscar(t, f"zona de P{self.punto + 1} alcanzada sin confirmar la puerta")
            elif tipo != "conos" and self.alcanzado():
                self.siguientePunto(t, f"P{self.punto + 1} por estima")
            elif self.sinProgreso(t, distancia):
                self.entrarBuscar(t, f"{T_SIN_PROGRESO_S:g} s sin progreso estimado hacia P{self.punto + 1}")
        elif self.estado == "MIEDO":
            self.revisarSalidaMiedo(t, eNuevo)
        elif self.estado == "CONOS":
            if pareja is not None and not self.parejaEsperada(pareja, px, py):
                pareja = None                   # es otra pareja (por ejemplo, la siguiente): no sirve
            if pareja is not None:
                self.tVisto = t
                self.dPareja = pareja["d"]
                if CORREGIR_CON_CONOS and pareja["d"] < D_CORREGIR_M:
                    self.corregirConPareja(pareja, px, py)
                self.objetivoCruce = self.puntoDeCruce(pareja)
            # un obstaculo ANTES de la pareja (no los conos, que estan a la distancia de la pareja): MIEDO
            dPuerta = max(0.0, self.distA(self.objetivoCruce) - PASAR_M)    # m que faltan hasta la pareja
            if (eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S
                    and dPuerta * 100 > eNuevo.distFrente + 30):
                self.sentidoMiedo = elegirSentidoMiedo(eNuevo)
                self.cambiar("MIEDO", t, f"obstaculo a {eNuevo.distFrente:.0f} cm antes de la pareja")
            elif t - self.tVisto > T_PERDIDA_S and self.dPareja > D_COMPROMISO_M:
                self.cambiar("AVANZAR_RUTA", t, "se perdio la pareja")
            elif self.cruzo():
                self.siguientePunto(t, f"cruzo P{self.punto + 1}")
        elif self.estado == "ACOPLAR":
            if aruco is not None:
                self.tVisto = t
            elif t - self.tVisto > T_PERDIDA_ARUCO_S:
                self.cambiar("AVANZAR_RUTA", t, "se perdio el ArUco")

        # ---------- acciones ----------
        if self.estado == "AVANZAR_RUTA":
            return self.avanzar(t, RUTA[self.punto][:2])
        if self.estado == "BUSCAR":
            return 0, 0, self.sentidoBuscar * W_BUSCAR
        if self.estado == "MIEDO":
            vx, w = miedo(self.sentidoMiedo)
            return vx, 0, w
        if self.estado == "CONOS":
            # si la ve, apunta con la camara; si ya no la ve (de cerca), sigue por estima al punto de cruce
            err = pareja["ang"] if pareja is not None else self.errorRumbo(*self.objetivoCruce)
            v = V_CONOS if self.dPareja > 1.0 else V_CONOS_CERCA
            return v * max(0.0, math.cos(math.radians(err))), 0, limitar(K_CONOS * err, W_DESTINO_MAX)
        if self.estado == "ACOPLAR":
            return self.acoplar(t, aruco)
        return 0, 0, 0

    def avanzar(self, t, objetivo):
        vx, w = deambular(self.e)
        if objetivo is not None and t - self.tSalidaMiedo >= T_SIN_DESTINO_S:
            err = self.errorRumbo(*objetivo)
            w += limitar(K_RUMBO * err, W_DESTINO_MAX)
            vx *= max(0.0, math.cos(math.radians(err)))
        return vx, 0, limitar(w, W_MAX)

    def acoplar(self, t, aruco):
        if aruco is None:
            if t - self.tVisto <= T_HUECO_ARUCO_S + 0.01:   # 30 nov: falto en una foto: sigue igual
                return self.cmdAcoplar
            # 28 nov: gira solo hasta el rumbo donde lo vio y ahi espera quieto (girando la imagen sale movida)
            err = normalizar(self.thAruco - self.estima.th)
            if abs(err) > ANG_GIRAR_ARUCO / 2:
                return 0, 0, (1 if err > 0 else -1) * W_VOLVER_ARUCO
            return 0, 0, 0                      # quieto mientras lo vuelve a ver
        self.thAruco = self.estima.th + aruco["ang"]
        self.puntoAruco = self.estima.aGlobal(*posicion(aruco["d"], aruco["ang"]))
        errD = aruco["d"] - D_ACOPLE_M
        vx = max(-V_AR_MAX / 2, min(V_AR_MAX, K_AR_VX * errD))
        if abs(aruco["ang"]) > ANG_GIRAR_ARUCO:
            vx = 0.0                            # 28 nov: muy de lado: primero gira (avanzando no giraba)
        w = limitar(K_AR_W * aruco["ang"], W_AR_MAX)            # centrarlo en la imagen
        vy = 0.0
        if aruco["d"] < D_LATERAL_M:                            # asim > 0: el robot esta a la izquierda
            vy = -SIGNO_VY * limitar(K_AR_VY * aruco["asim"], VY_AR_MAX)
        alineado = abs(errD) < TOL_D_M and abs(aruco["ang"]) < TOL_ANG and abs(aruco["asim"]) < TOL_ASIM
        self.nAlineado = self.nAlineado + 1 if alineado else 0
        if self.nAlineado >= N_ALINEADO:
            self.inicioArrimar = (self.estima.x, self.estima.y)   # 28 nov: antes aqui era LLEGO
            if self.usarCentrar and not self.centrado:            # 30 nov: primero ver si esta centrado
                self.entrarCentrar(t, aruco)
                return 0, 0, 0
            self.cambiar("ARRIMAR", t, f"ArUco alineado {self.nAlineado} ciclos seguidos "
                         f"(d={aruco['d']:.2f} m, ang={aruco['ang']:.1f}, asim={aruco['asim']:.3f}), avanza hasta la pared")
            return 0, 0, 0
        self.cmdAcoplar = (vx, vy, w)
        return vx, vy, w

    def arrimar(self, t, aruco):
        """28 nov: derecho hasta la pared. Si los IR no lo frenan antes, para al recorrer D_ARRIMAR_M."""
        recorrido = self.distA(self.inicioArrimar)
        if recorrido >= D_ARRIMAR_M:
            self.cambiar("LLEGO", t, f"parqueado por estima ({recorrido:.2f} m despues de alinearse)")
            return 0, 0, 0
        w = limitar(K_AR_W * aruco["ang"], W_AR_MAX) if aruco is not None else 0   # centrado mientras lo vea
        return V_ARRIMAR, 0, w

    # ---------- 27 nov: modo --seguir (idea de David) ----------
    # Sin las coordenadas de la ruta: va a la pareja mas cercana que no ha cruzado, la cruza y gira en
    # su lugar (BUSCAR) hasta ver otra pareja o el ArUco. La pareja va primero: el ArUco no se busca en CONOS.
    # La estima solo sirve para recordar donde quedaron las parejas cruzadas y no volver a cruzarlas.
    def yaCruzada(self, xr, yr):
        """Un cono (x, y en el marco del robot) cerca del centro de una pareja ya cruzada."""
        gx, gy = self.estima.aGlobal(xr, yr)
        return any(math.hypot(gx - cx, gy - cy) < R_CRUZADA_M for cx, cy in self.cruzadas)

    def enSalida(self):
        return self.seguir and self.salida is not None and len(self.cruzadas) < min(2, self.nParejas)

    def elegirPareja(self, conos):
        if not self.seguir:
            return buscarPareja(conos)
        libres = [c for c in conos if not self.yaCruzada(*posicion(c["d"], c["ang"]))]
        if not self.enSalida():
            return buscarPareja(libres)

        opciones = []
        for p in candidatas(libres):
            if p["d"] > D_SEGUIR_M:
                continue
            gx, gy = self.estima.aGlobal(p["x"], p["y"])
            if self.cruzadas:
                cx, cy = self.cruzadas[0]
                ex, ey = self.ejeSalida
                lateral = ex * (gy - cy) - ey * (gx - cx)
                signo = -1 if self.salida == "normal" else 1
                if signo * lateral <= MARGEN_LADO_M:
                    continue
            if self.centro is not None:
                error = math.dist((gx, gy), self.centro)
                if error >= TOL_MISMA_M:
                    continue
                prioridad = (error, p["d"])
            elif not self.cruzadas and not self.sinFrontal:
                if abs(p["ang"]) > ANG_FRENTE_SALIDA or abs(p["linea"] % 180 - 90) > ANG_EJE_SALIDA:
                    continue
                prioridad = (not p["sobreEje"], p["d"])
            else:
                prioridad = (0, p["d"])
            opciones.append((prioridad, p))
        if not opciones:
            return None
        opciones.sort(key=lambda opcion: opcion[0])
        if self.centro is None and len(opciones) > 1:
            (grupo, d), (otroGrupo, otraD) = opciones[0][0], opciones[1][0]
            if grupo == otroGrupo and otraD - d <= EMPATE_PUERTAS_M:
                return None
        return opciones[0][1]

    def buscarPuertaSalida(self, t, aviso):
        if not self.cruzadas and self.sinFrontal:
            # 28 nov: ya arranco sin puerta frontal: sigue como --seguir hasta cruzar la primera
            self.cambiar("IR_HACIA_PAREJA" if self.otra is not None else "EXPLORAR", t, f"{aviso}, salida {self.salida}")
        elif not self.cruzadas:
            self.cambiar("ESPERAR_PUERTA", t, f"{aviso}, salida {self.salida}: esperar puerta frontal")
        else:
            self.sentidoBuscar = -1 if self.salida == "normal" else 1
            lado = "derecha" if self.salida == "normal" else "izquierda"
            self.cambiar("BUSCAR_SALIDA", t, f"{aviso}, salida {self.salida}: buscar a la {lado}")

    def entrarConos(self, t, pareja):
        if self.enSalida() and self.ejeSalida is None:
            rumbo = math.radians(self.estima.th + pareja["linea"] % 180 - 90)
            self.ejeSalida = (math.cos(rumbo), math.sin(rumbo))
        self.centro = self.estima.aGlobal(pareja["x"], pareja["y"])
        self.objetivoCruce = self.puntoDeCruce(pareja)
        self.dPareja = pareja["d"]
        self.conPedazo = bool(pareja.get("conPedazo"))
        self.cruceAlineado = False
        self.tVisto = t
        self.otra = None
        self.yendoACono = None
        self.yendoAPedazo = False
        aviso = f"pareja {len(self.cruzadas) + 1} a {pareja['d']:.2f} m"
        if pareja.get("conPedazo"):
            aviso += " (un cono entero y un pedazo)"
        if self.enSalida():
            aviso += f", salida {self.salida}"
        objetivo = self.objetivoMapa()
        if objetivo is not None and len(self.cruzadas) < len(self.mapa["parejas"]):
            aviso += f", a {math.dist(self.centro, objetivo):.1f} m de donde dice el mapa"   # 28 nov: donde esta
        self.cambiar("CONOS", t, aviso)

    def objetivoMapa(self):
        """28 nov: la siguiente pareja (o la base) segun el mapa aproximado; None sin --mapa."""
        if self.mapa is None:
            return None
        k = len(self.cruzadas)
        return self.enMarco(self.mapa["parejas"][k] if k < min(len(self.mapa["parejas"]), self.nParejas) else self.mapa["base"])

    def enMarco(self, p):
        """28 nov: punto del mapa en el marco de la estima. Con ancla (lluvia) el mapa se pone sobre la pareja
        ancla donde de verdad se cruzo, girado mapa["giro"] grados; antes de cruzarla devuelve None."""
        a = self.mapa.get("ancla")
        if a is None:
            return p
        if len(self.cruzadas) <= a:
            return None
        g = math.radians(self.mapa["giro"])
        dx, dy = p[0] - self.mapa["parejas"][a][0], p[1] - self.mapa["parejas"][a][1]
        cx, cy = self.cruzadas[a]
        return cx + math.cos(g) * dx - math.sin(g) * dy, cy + math.sin(g) * dx + math.cos(g) * dy

    def ejePareja(self, pareja):
        """30 nov: grados (marco del robot) de la perpendicular a la linea de los conos, hacia adelante."""
        phi = normalizar(pareja["linea"] + 90)
        return normalizar(phi + 180) if abs(phi) > 90 else phi

    def entrarAlinear(self, t, pareja):
        self.alineada = True                    # una vez por pareja
        self.faseAlinear, self.tFaseAlinear, self.vistasAlinear, self.ejeAlinear = "mirar", t, [], None
        self.ultimoSentido = 0
        self.puntosAlinear, self.previaAlinear = [], None
        self.nRetro = 0                         # 1 dic: puede retroceder N_RETRO veces con cada pareja
        self.cambiar("ALINEAR", t, f"pareja {len(self.cruzadas) + 1} a {pareja['d']:.2f} m y "
                     f"{self.ejePareja(pareja):+.0f} grados de la perpendicular: se detiene a alinearse")

    def ladoEje(self):
        """m del robot al eje de la pareja (+ = el robot esta a la izquierda del eje)."""
        a = math.radians(self.ejeAlinear)
        return -(self.estima.x - self.centro[0]) * math.sin(a) + (self.estima.y - self.centro[1]) * math.cos(a)

    def cajaCerca(self):
        # 30 nov (David): algo de la matriz que no es un cono de la pareja, a menos de D_CAJA_ALINEAR_M del robot
        a = math.radians(self.ejeAlinear)
        ux, uy = -math.sin(a), math.cos(a)      # direccion de la linea entre los conos
        r = self.sepAlinear / 2                 # 1 dic: era SEP_PAREJA_M / 2
        conos = [(self.centro[0] + s * r * ux, self.centro[1] + s * r * uy) for s in (1, -1)]
        for p in self.puntosAlinear:
            if self.distA(p) < D_CAJA_ALINEAR_M and all(math.dist(p, c) > R_CONO_ALINEAR_M for c in conos):
                return p
        return None

    def alinear(self, t, pareja, eNuevo=None):
        """30 nov (David): quieto promedia la pareja, gira hasta quedar perpendicular a la linea de los conos,
        se corre de lado hasta el eje (la estima mide cuanto) y vuelve a CONOS para cruzar derecho.
        1 dic (David): con algo cerca no se corre de lado: gira a mirar el camino y va al eje de frente."""
        tope = T_IR_EJE_MAX_S if self.previaAlinear is not None else T_ALINEAR_MAX_S   # 1 dic
        if t - self.tEntrada > tope and self.faseAlinear not in ("verificar", "corregir", "verRetro", "volver", "retroceder"):
            if self.previaAlinear is not None:    # 1 dic: yendo al eje no pasa a la fuerza
                return self.cruzarSiCabe(t, "tardo demasiado yendo al eje")
            return self.salirAlinear(t, "tardo demasiado alineandose: cruza como venia")
        if self.faseAlinear in ("verificar", "corregir", "verRetro"):
            return self.verificarConCamara(t)
        if self.faseAlinear == "volver":          # 1 dic: cabe como viene: primero mira otra vez a la pareja
            err = self.errorRumbo(*self.centro)
            if abs(err) > TOL_GIRO_ALINEAR:
                return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
            return self.salirAlinear(t, self.avisoAlinear)
        if self.faseAlinear == "retroceder":      # 1 dic (David): no cabe: mira a la pareja, retrocede y vuelve a mirar
            if self.inicioRetro is None:
                err = self.errorRumbo(*self.centro)
                if abs(err) > TOL_GIRO_ALINEAR:   # de frente a la pareja, atras queda por donde vino
                    return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
                self.inicioRetro = (self.estima.x, self.estima.y)
            if self.distA(self.inicioRetro) < D_RETRO_M:
                return -V_RETRO, 0, 0
            self.faseAlinear, self.tFaseAlinear, self.tEntrada = "mirar", t, t   # vuelve a empezar desde aqui
            self.vistasAlinear, self.puntosAlinear, self.previaAlinear = [], [], None
            return 0, 0, 0
        if self.faseAlinear == "mirar":
            if eNuevo is not None:                # 30 nov: lo que ve la matriz alrededor (cm desde el centro)
                for ang, d in eNuevo.puntos:
                    r = math.radians(ang)
                    self.puntosAlinear.append(self.estima.aGlobal(d / 100 * math.sin(r), -d / 100 * math.cos(r)))
            if pareja is not None and not pareja.get("conPedazo"):
                self.vistasAlinear.append((self.estima.aGlobal(pareja["x"], pareja["y"]),
                                           math.radians(self.estima.th + self.ejePareja(pareja)),
                                           pareja.get("sep", SEP_CONOS_M)))   # 1 dic: separacion medida
            if t - self.tFaseAlinear < T_MIRAR_ALINEAR_S:
                return 0, 0, 0
            if not self.vistasAlinear:
                return self.salirAlinear(t, "quieto no vio la pareja entera: cruza como venia")
            n = len(self.vistasAlinear)
            self.centro = (sum(v[0][0] for v in self.vistasAlinear) / n, sum(v[0][1] for v in self.vistasAlinear) / n)
            self.ejeAlinear = math.degrees(math.atan2(sum(math.sin(v[1]) for v in self.vistasAlinear),
                                                      sum(math.cos(v[1]) for v in self.vistasAlinear)))
            self.sepAlinear = sum(v[2] for v in self.vistasAlinear) / n   # 1 dic: la que se ve, 50 o 66 cm
            if abs(normalizar(self.ejeAlinear - self.estima.th)) <= ANG_ALINEAR and abs(self.ladoEje()) < 0.10:
                return self.terminarAlinear(t, f"quieto se ve casi de frente ({n} cuadros): cruza")
            caja = self.cajaCerca()
            if caja is not None:                  # 30 nov: no correrse de lado (no ve los costados)
                return self.irAlEje(t, f"caja a {self.distA(caja):.2f} m")
            self.faseAlinear, self.tFaseAlinear = "girar", t
        if self.faseAlinear == "apuntar":         # 1 dic (David): gira en su lugar hasta mirar hacia el punto del eje
            err = self.errorRumbo(*self.previaAlinear)
            if self.distA(self.previaAlinear) <= 0.10:
                self.faseAlinear, self.tFaseAlinear = "girar", t
            elif abs(err) > TOL_GIRO_ALINEAR:
                return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
            else:
                self.faseAlinear, self.tFaseAlinear, self.nMatrices = "revisar", t, 0
        if self.faseAlinear == "revisar":         # 1 dic: quieto, los sensores de enfrente revisan el camino
            if eNuevo is not None:
                self.nMatrices += 1
            if self.nMatrices < N_MATRICES_REVISAR or self.e is None:
                return 0, 0, 0
            if self.e.distFrente < self.distA(self.previaAlinear) * 100 + MARGEN_CAMINO_CM:
                return self.cruzarSiCabe(t, f"camino al eje ocupado a {self.e.distFrente:.0f} cm")
            self.faseAlinear, self.tFaseAlinear = "ir", t
        if self.faseAlinear == "ir":
            dist = self.distA(self.previaAlinear)
            if eNuevo is not None and eNuevo.distFrente < dist * 100 + 10:   # 1 dic: algo se metio en el camino
                return self.cruzarSiCabe(t, f"obstaculo a {eNuevo.distFrente:.0f} cm yendo al eje")
            if dist > 0.10:
                err = self.errorRumbo(*self.previaAlinear)
                if abs(err) > 20:                 # muy de lado: primero gira en su lugar
                    return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
                vx = min(V_ARRIMAR, 300 * dist) * math.cos(math.radians(err))
                return vx, 0, limitar(1.5 * err, W_AR_MAX)
            self.faseAlinear, self.tFaseAlinear = "girar", t
        if self.faseAlinear == "girar":
            err = normalizar(self.ejeAlinear - self.estima.th)
            if abs(err) > TOL_GIRO_ALINEAR:
                return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
            if self.previaAlinear is not None:    # 30 nov: llego al eje avanzando: ya no se corre de lado
                return self.terminarAlinear(t, f"alineada: fue al eje de frente, a {self.ladoEje() * 100:+.0f} cm del eje")
            self.faseAlinear, self.tFaseAlinear = "lado", t
            self.signoLado = 1 if self.ladoEje() > 0 else -1
        e = self.ladoEje()
        if e * self.signoLado <= TOL_LADO_ALINEAR_M:     # 30 nov: hasta llegar al eje o pasarlo un poco
            return self.terminarAlinear(t, f"alineada: de frente a la pareja, a {e * 100:+.0f} cm del eje")
        sentido = -self.signoLado               # +1 = correrse a la izquierda
        self.ultimoSentido = sentido
        if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
            return self.irAlEje(t, f"costado ocupado a {e * 100:+.0f} cm del eje")   # 1 dic: antes cruzaba asi
        w = limitar(K_AR_W * normalizar(self.ejeAlinear - self.estima.th), W_AR_MAX)   # mantener el rumbo
        return 0, sentido * SIGNO_VY * V_LADO, w

    def irAlEje(self, t, motivo):
        # 1 dic (David): sin correrse de lado. Va de frente a un punto del eje, pero antes gira a mirar el camino
        a = math.radians(self.ejeAlinear)
        u = (math.cos(a), math.sin(a))
        antes = (self.centro[0] - self.estima.x) * u[0] + (self.centro[1] - self.estima.y) * u[1]
        if antes - D_PREVIA_ALINEAR_M < 0.15 and self.cabeComoViene()[0]:   # como el 30 nov: muy cerca y cabe
            return self.cruzarSiCabe(t, f"{motivo} y muy cerca de la pareja")
        if antes < D_PREVIA_MIN_M:
            return self.cruzarSiCabe(t, f"{motivo} y muy cerca de la pareja")
        d = min(antes, D_PREVIA_ALINEAR_M)
        self.previaAlinear = (self.centro[0] - d * u[0], self.centro[1] - d * u[1])
        self.faseAlinear, self.tFaseAlinear, self.tEntrada = "apuntar", t, t   # el tope cuenta desde aqui
        self.activacion = f"{motivo}: gira a mirar el camino al eje antes de moverse"
        self.avisos.append(f"ALINEAR | {self.activacion}")
        return 0, 0, 0

    def cabeComoViene(self):
        # 1 dic: el hueco entre los conos, visto con la inclinacion con que llega, tiene que ser mas ancho que el robot
        rumbo = math.degrees(math.atan2(self.centro[1] - self.estima.y, self.centro[0] - self.estima.x))
        incl = abs(normalizar(rumbo - self.ejeAlinear))
        hueco = (self.sepAlinear - BASE_CONO_M) * math.cos(math.radians(min(incl, 89)))
        return hueco >= ANCHO_ROBOT_M + 2 * MARGEN_CONO_M and incl <= ANG_CABE_MAX, incl, hueco

    def cruzarSiCabe(self, t, motivo):
        # 1 dic: no puede ir al eje. Cruza como viene si cabe; si no cabe, retrocede y vuelve a mirar (N_RETRO veces)
        cabe, incl, hueco = self.cabeComoViene()
        if cabe:                                  # si giro a mirar el camino, primero vuelve a mirar a la pareja
            self.avisoAlinear = f"{motivo}: a {incl:.0f} grados cabe ({hueco * 100:.0f} cm), cruza como viene"
            self.faseAlinear, self.tFaseAlinear = "volver", t
            return self.alinear(t, None)
        if self.nRetro < N_RETRO:                 # 1 dic (David): no se queda quieto: retrocede y vuelve a mirar
            self.nRetro += 1
            self.inicioRetro = None
            self.activacion = (f"{motivo}: a {incl:.0f} grados no cabe ({hueco * 100:.0f} cm), "
                               f"retrocede {D_RETRO_M * 100:.0f} cm y vuelve a mirar")
            self.avisos.append(f"ALINEAR | {self.activacion}")
            self.faseAlinear, self.tFaseAlinear = "retroceder", t
            return self.alinear(t, None)
        # 1 dic (David): ya retrocedio N_RETRO veces y sigue sin caber: al final cruza como viene (como en el aula)
        self.avisoAlinear = (f"{motivo}: a {incl:.0f} grados no cabe ({hueco * 100:.0f} cm) "
                             f"y ya retrocedio {N_RETRO} veces: cruza como viene")
        self.faseAlinear, self.tFaseAlinear = "volver", t
        return self.alinear(t, None)

    def terminarAlinear(self, t, aviso):
        # alineada: con --corregir primero confirma con la camara; si no, a cruzar
        if not self.usarCorregir:
            return self.salirAlinear(t, aviso, True)
        self.avisoAlinear, self.nCorregir, self.verVistos, self.nVerRetro = aviso, 0, [], 0
        self.faseAlinear, self.tFaseAlinear = "verificar", t
        return 0, 0, 0

    def centroVisto(self):
        # 30 nov: centro de la pareja segun la camara (m a la izquierda del robot) y que vio: dos conos o uno.
        # Con un cono solo, el centro queda a media separacion de el; se elige el lado que deja el centro mas
        # cerca de donde lo estimo ALINEAR (en la puerta del F3-03 se veia solo el cono izquierdo).
        # 1 dic: la separacion es la que midio ALINEAR (sepAlinear), no los 66 cm fijos
        a = math.radians(self.estima.th)
        dx, dy = self.centro[0] - self.estima.x, self.centro[1] - self.estima.y
        yEsperado = -dx * math.sin(a) + dy * math.cos(a)
        pares, solos = [], []
        for cuadro in self.verVistos:
            pts = [p for p in cuadro if 0.3 < p[0] < 2.0 and abs(p[1]) < 1.0]
            centros = [(p[1] + q[1]) / 2 for i, p in enumerate(pts) for q in pts[i + 1:]
                       if abs(math.dist(p, q) - self.sepAlinear) < 0.25 and abs(p[0] - q[0]) < DIF_PROF_MAX_M]
            if centros:
                pares.append(min(centros, key=lambda c: abs(c - yEsperado)))
            elif pts:
                solos.append(min(pts, key=lambda p: p[0])[1])   # el cono mas cercano
        if len(pares) >= 2:
            return sorted(pares)[len(pares) // 2], "los dos conos"
        if len(solos) >= 2:
            yc = sorted(solos)[len(solos) // 2]
            opciones = (yc - self.sepAlinear / 2, yc + self.sepAlinear / 2)
            # de lado se queda corto (patina): el centro esta hacia donde se venia corriendo (sim: un cono justo
            # enfrente quedaba a la misma distancia de las dos opciones y a veces se corria al lado equivocado)
            if self.ultimoSentido:
                opciones = [c for c in opciones if c * self.ultimoSentido > -D_CORREGIR_MIN_M] or opciones
            return min(opciones, key=lambda c: abs(c - yEsperado)), "un cono"
        return None, ""

    def verificarConCamara(self, t):
        # 30 nov (--corregir): quieto mira T_VERIFICAR_S; si el centro de la pareja no esta enfrente, se corre de lado
        # esa distancia (medida con la estima) y vuelve a mirar. Como mucho N_CORREGIR veces.
        if self.faseAlinear == "verRetro":        # 1 dic (David): un tramo hacia atras, derecho por el eje
            if self.distA(self.inicioRetro) < D_RETRO_VER_M:
                return -V_RETRO, 0, limitar(K_AR_W * normalizar(self.ejeAlinear - self.estima.th), W_AR_MAX)
            self.faseAlinear, self.tFaseAlinear, self.verVistos = "verificar", t, []
            return 0, 0, 0
        if self.faseAlinear == "verificar":
            self.verVistos.append([posicion(c["d"], c["ang"]) for c in self.conosVistos])
            if t - self.tFaseAlinear < T_VERIFICAR_S:
                return 0, 0, 0
            y, como = self.centroVisto()
            if como != "los dos conos" and self.nVerRetro < N_RETRO_VER:   # 1 dic (David): no confirma con uno
                self.nVerRetro += 1
                self.inicioRetro = (self.estima.x, self.estima.y)
                self.activacion = (f"la camara ve {como or 'ningun cono'}: retrocede {D_RETRO_VER_M * 100:.0f} cm "
                                   f"para ver los dos ({self.nVerRetro} de {N_RETRO_VER})")
                self.avisos.append(f"ALINEAR | {self.activacion}")
                self.faseAlinear, self.tFaseAlinear = "verRetro", t
                return -V_RETRO, 0, 0
            if y is None:
                return self.salirAlinear(t, self.avisoAlinear + "; la camara no ve conos para confirmar", True)
            if abs(y) < D_CORREGIR_MIN_M or self.nCorregir >= N_CORREGIR:
                return self.salirAlinear(t, self.avisoAlinear + f"; la camara ve {como}: centro a {y * 100:+.0f} cm", True)
            a = math.radians(self.estima.th)
            self.corrInicio, self.corrDir = (self.estima.x, self.estima.y), (-math.sin(a), math.cos(a))
            self.corrMeta = max(-D_CORREGIR_MAX_M, min(D_CORREGIR_MAX_M, y))
            self.ultimoSentido = 1 if self.corrMeta > 0 else -1
            self.nCorregir += 1
            self.activacion = f"la camara ve {como}: centro a {y * 100:+.0f} cm, se corre {self.corrMeta * 100:+.0f} cm"
            self.avisos.append(f"ALINEAR | {self.activacion}")
            self.faseAlinear, self.tFaseAlinear = "corregir", t
        hecho = (self.estima.x - self.corrInicio[0]) * self.corrDir[0] + (self.estima.y - self.corrInicio[1]) * self.corrDir[1]
        sentido = 1 if self.corrMeta > 0 else -1     # +1 = izquierda
        if (self.corrMeta - hecho) * sentido <= 0.005:
            self.faseAlinear, self.tFaseAlinear, self.verVistos = "verificar", t, []
            return 0, 0, 0
        if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
            return self.salirAlinear(t, self.avisoAlinear + "; costado ocupado al corregir con la camara", True)
        w = limitar(K_AR_W * normalizar(self.ejeAlinear - self.estima.th), W_AR_MAX)   # mantener el rumbo
        return 0, sentido * SIGNO_VY * V_LADO, w

    def salirAlinear(self, t, aviso, alineada=False):
        # 30 nov (16:25): alineada, cruza derecho por el eje; de cerca la camara ve un cono cortado y lo desviaba
        self.cruceAlineado = alineada and self.ejeAlinear is not None
        if self.ejeAlinear is not None:         # cruzar por el eje de la pareja
            a = math.radians(self.ejeAlinear)
            self.dirCruce = (math.cos(a), math.sin(a))
            self.objetivoCruce = (self.centro[0] + PASAR_M * self.dirCruce[0], self.centro[1] + PASAR_M * self.dirCruce[1])
        self.tVisto = t
        self.cambiar("CONOS", t, aviso)
        return 0, 0, 0

    def marcarCruzada(self, t, aviso):
        """Anota la pareja actual (centro) como cruzada y pasa a buscar la siguiente."""
        self.cruzadas.append(self.centro)
        self.nPedazos = 0                       # 28 nov: intentos con pedazos de nuevo para la siguiente
        self.punto = len(self.cruzadas)         # para el registro: P = pareja que sigue
        self.centro = None
        self.alineada = False                   # 30 nov: la siguiente se puede alinear
        self.cruceAlineado = False
        if self.enSalida():
            self.buscarPuertaSalida(t, aviso)
        else:
            self.entrarBuscar(t, aviso)

    def perdidaDeCerca(self):
        """30 nov: va hacia la pareja que perdio en CONOS y la habia visto cerca (la posicion es buena)."""
        # 30 nov (15:19): con cono entero y pedazo el centro puede quedar corrido (~0.6 m en la pareja 4): no cuenta
        return (self.centro is not None and self.otra == self.centro and self.dPareja <= D_CRUCE_RECORDADO_M
                and not self.conPedazo)

    def entrarBuscar(self, t, aviso):
        # 28 nov: hacia donde gira, en orden: --giros, donde vio otra pareja, el mapa, y si no, a la izquierda
        k = len(self.cruzadas) - 1
        objetivo = self.objetivoMapa()
        if 0 <= k < len(self.giros):
            self.sentidoBuscar = self.giros[k]
        elif self.otra is not None:
            self.sentidoBuscar = -1 if self.errorRumbo(*self.otra) < 0 else 1
        elif objetivo is not None:
            self.sentidoBuscar = -1 if self.errorRumbo(*objetivo) < 0 else 1
        else:
            self.sentidoBuscar = 1
        if self.yendoACono is not None:                 # 28 nov: ya se acerco a ese cono y no vio pareja
            self.conosVisitados.append(self.yendoACono)
            self.yendoACono = None
        self.yendoAPedazo = False
        if self.estado == "IR_HACIA_PAREJA" or len(self.cruzadas) >= self.nParejas:
            self.otra = None
        self.cambiar("BUSCAR", t, aviso + (", gira a la izquierda" if self.sentidoBuscar > 0 else ", gira a la derecha"))

    def conoSuelto(self, conos):
        """28 nov: el cono mas cercano que no es de una pareja cruzada ni uno ya visitado (cuando no hay pareja)."""
        antesDeLaPrimera = self.sinFrontal and not self.cruzadas    # 28 nov: tambien antes de la primera puerta
        if not self.seguir or (self.enSalida() and not antesDeLaPrimera) or len(self.cruzadas) >= self.nParejas:
            return None
        mejor = None
        for c in conos:
            x, y = posicion(c["d"], c["ang"])
            if not (D_CONO_MIN_M <= c["d"] <= D_SEGUIR_M) or self.yaCruzada(x, y):
                continue
            g = self.estima.aGlobal(x, y)
            if any(math.dist(g, v) < R_CONO_VISITADO_M for v in self.conosVisitados):
                continue
            if mejor is None or c["d"] < mejor["d"]:
                mejor = {"d": c["d"], "g": g}
        return mejor

    def irHaciaCono(self, t, cono):
        # 28 nov: va a un punto D_CONO_SUELTO_M antes del cono; de mas cerca deberia ver los dos y confirmar la pareja
        dx, dy = cono["g"][0] - self.estima.x, cono["g"][1] - self.estima.y
        n = math.hypot(dx, dy) or 1.0
        self.otra = (cono["g"][0] - D_CONO_SUELTO_M * dx / n, cono["g"][1] - D_CONO_SUELTO_M * dy / n)
        self.yendoACono = cono["g"]
        self.yendoAPedazo = False
        self.cambiar("IR_HACIA_PAREJA", t, f"un cono suelto a {cono['d']:.2f} m: se acerca para ver la pareja")

    def siguienteMapa(self):
        """28 nov: la pareja que sigue segun el mapa (None sin --mapa, en la salida o si ya no quedan)."""
        k = len(self.cruzadas)
        if self.mapa is None or not self.seguir or self.enSalida() or k >= min(len(self.mapa["parejas"]), self.nParejas):
            return None
        return self.enMarco(self.mapa["parejas"][k])

    def parejaConPedazo(self, conos, pedazos):
        """28 nov: un cono entero y un pedazo al lado (se supone a la misma distancia) como pareja,
        solo si el centro queda cerca de donde el mapa dice que esta la siguiente."""
        objetivo = self.siguienteMapa()
        if objetivo is None or not pedazos:
            return None
        mejor = None
        for c in conos:
            if c["d"] > D_SEGUIR_M or self.yaCruzada(*posicion(c["d"], c["ang"])):
                continue
            for p in pedazos:
                for par in candidatas([c, {"d": c["d"], "ang": p["ang"]}]):
                    if math.dist(self.estima.aGlobal(par["x"], par["y"]), objetivo) < TOL_MAPA_PEDAZO_M:
                        if mejor is None or par["d"] < mejor["d"]:
                            mejor = dict(par, conPedazo=True)
        return mejor

    def pedazoHaciaMapa(self, pedazos):
        """28 nov: el pedazo mas alineado con la siguiente pareja del mapa, si esta a menos de ANG_PEDAZO_MAPA."""
        objetivo = self.siguienteMapa()
        if objetivo is None or not pedazos or self.nPedazos >= N_PEDAZOS:
            return None
        rumbo = self.errorRumbo(*objetivo)
        mejor = min(pedazos, key=lambda p: abs(normalizar(p["ang"] - rumbo)))
        return mejor if abs(normalizar(mejor["ang"] - rumbo)) <= ANG_PEDAZO_MAPA else None

    def irHaciaPedazo(self, t, pedazo):
        # 28 nov: avanza D_PEDAZO_M hacia el pedazo; de mas cerca deberia ver el cono entero o la pareja
        rumbo = math.radians(self.estima.th + pedazo["ang"])
        self.otra = (self.estima.x + D_PEDAZO_M * math.cos(rumbo), self.estima.y + D_PEDAZO_M * math.sin(rumbo))
        self.yendoAPedazo = True
        self.nPedazos += 1
        self.cambiar("IR_HACIA_PAREJA", t, f"un pedazo de cono a {pedazo['ang']:+.0f} grados, hacia donde dice "
                     f"el mapa: avanza {D_PEDAZO_M:.1f} m para verlo mejor")

    def buscarATramos(self, t):
        """28 nov: mira quieto T_MIRAR_S y gira PASO_BUSCAR_DEG (medido con la estima), y repite.
        En BUSCAR primero mira; en BUSCAR_SALIDA ya se sabe el lado y gira primero."""
        if self.inicioBusqueda != self.tEntrada:        # recien entro al estado
            self.inicioBusqueda = self.tEntrada
            self.girado = 0.0
            self.fase = "mirar" if self.estado == "BUSCAR" else "girar"
            self.tFase, self.thFase = t, self.estima.th
        if self.fase == "mirar":
            if t - self.tFase < T_MIRAR_S:
                return 0, 0, 0
            self.fase, self.tFase, self.thFase = "girar", t, self.estima.th
        giro = abs(normalizar(self.estima.th - self.thFase))
        if giro >= PASO_BUSCAR_DEG or t - self.tFase >= T_TRAMO_MAX_S:
            self.girado += giro
            self.fase, self.tFase = "mirar", t
            return 0, 0, 0
        return 0, 0, self.sentidoBuscar * W_BUSCAR

    def ladoDe(self, punto, eje):
        # m del robot a la recta que pasa por punto con direccion eje (grados); + = el robot esta a la izquierda
        a = math.radians(eje)
        return -(self.estima.x - punto[0]) * math.sin(a) + (self.estima.y - punto[1]) * math.cos(a)

    def entrarCentrar(self, t, aruco):
        self.centrado = True
        self.faseCentrar, self.tFaseCentrar, self.vistasCentrar, self.puntosCentrar = "mirar", t, [], []
        self.cambiar("CENTRAR", t, f"ArUco alineado a {aruco['d']:.2f} m: quieto mide si esta centrado")

    def irArrimar(self, t, aviso):
        self.inicioArrimar = (self.estima.x, self.estima.y)
        self.cambiar("ARRIMAR", t, aviso + ", avanza hasta la pared")
        return 0, 0, 0

    def obstaculoAlCentrar(self):
        # algo de la matriz a menos de D_OBST_CENTRAR_M que no es la pared del ArUco (la pared queda a ~0 por el eje)
        a = math.radians(self.ejePared)
        for p in self.puntosCentrar:
            hastaPared = (p[0] - self.arucoGlobal[0]) * math.cos(a) + (p[1] - self.arucoGlobal[1]) * math.sin(a)
            if hastaPared < -0.20 and self.distA(p) < D_OBST_CENTRAR_M:
                return p
        return None

    def centrar(self, t, aruco, eNuevo):
        # 30 nov (David, --centrar): quieto promedia la asimetria del ArUco; si esta corrido del eje, gira hasta quedar
        # perpendicular a la pared y se corre de lado hasta el eje (la estima mide cuanto). Nunca pasa del eje.
        if t - self.tEntrada > T_CENTRAR_MAX_S:
            return self.irArrimar(t, "tardo demasiado centrandose")
        if self.faseCentrar == "mirar":
            if eNuevo is not None:
                for ang, d in eNuevo.puntos:
                    r = math.radians(ang)
                    self.puntosCentrar.append(self.estima.aGlobal(d / 100 * math.sin(r), -d / 100 * math.cos(r)))
            if aruco is not None:
                self.vistasCentrar.append((aruco["asim"], aruco["d"], aruco["ang"]))
            if t - self.tFaseCentrar < T_MIRAR_CENTRAR_S:
                return 0, 0, 0
            n = len(self.vistasCentrar)
            if n < 3:
                return self.irArrimar(t, f"quieto vio el ArUco en {n} fotos: no se centra")
            asim = sum(v[0] for v in self.vistasCentrar) / n
            d = sum(v[1] for v in self.vistasCentrar) / n
            ang = sum(v[2] for v in self.vistasCentrar) / n
            s = max(-0.7, min(0.7, (asim - ASIM_CERO) * d / K_ASIM_M))
            beta = math.degrees(math.asin(s))
            self.ejePared = normalizar(self.estima.th + beta)
            a = math.radians(self.estima.th + ang)
            self.arucoGlobal = (self.estima.x + (d + X_CAM_M) * math.cos(a), self.estima.y + (d + X_CAM_M) * math.sin(a))
            e = self.ladoDe(self.arucoGlobal, self.ejePared)
            if abs(e) < D_CENTRAR_MIN_M:
                return self.irArrimar(t, f"centrado ({e * 100:+.0f} cm del eje, {beta:+.0f} grados, asim {asim:+.4f})")
            obst = self.obstaculoAlCentrar()
            if obst is not None:
                return self.irArrimar(t, f"{e * 100:+.0f} cm del eje pero hay algo a {self.distA(obst):.2f} m: no se corre")
            self.activacion = f"{e * 100:+.0f} cm del eje y {beta:+.0f} grados (asim {asim:+.4f}): gira y se corre al centro"
            self.avisos.append(f"CENTRAR | {self.activacion}")
            self.faseCentrar, self.tFaseCentrar = "girar", t
        if self.faseCentrar == "girar":
            err = normalizar(self.ejePared - self.estima.th)
            if abs(err) > TOL_GIRO_ALINEAR:
                return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
            self.faseCentrar, self.tFaseCentrar = "lado", t
        e = self.ladoDe(self.arucoGlobal, self.ejePared)
        if abs(e) <= TOL_LADO_CENTRAR_M:
            return self.irArrimar(t, f"centrado frente al ArUco ({e * 100:+.0f} cm del eje)")
        sentido = -1 if e > 0 else 1            # +1 = correrse a la izquierda
        if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
            return self.irArrimar(t, f"costado ocupado a {e * 100:+.0f} cm del eje")
        w = limitar(K_AR_W * normalizar(self.ejePared - self.estima.th), W_AR_MAX)   # mantener el rumbo
        return 0, sentido * SIGNO_VY * V_LADO, w

    def entrarAcoplar(self, t, aruco):
        self.nAlineado = 0
        self.centrado = False
        self.yendoAPedazo = False
        self.thAruco = self.estima.th + aruco["ang"]
        self.dAruco = aruco["d"]
        self.puntoAruco = self.estima.aGlobal(*posicion(aruco["d"], aruco["ang"]))
        self.cmdAcoplar = (0, 0, 0)
        self.tVisto = t
        self.cambiar("ACOPLAR", t, f"ArUco {aruco['id']} a {aruco['d']:.2f} m")

    def parejaAntesDelAruco(self, aruco):
        """30 nov (casa): yendo a una pareja que falta cruzar, si esta mas cerca que el ArUco, primero la pareja.
        Una caja tapaba la base de un cono, perdio la pareja y se fue al ArUco sin cruzarla."""
        return (self.estado == "IR_HACIA_PAREJA" and self.otra is not None
                and len(self.cruzadas) < self.nParejas
                and self.distA(self.otra) < aruco["d"] + X_CAM_M)

    def pasoSeguir(self, t, eNuevo, pareja, aruco, cono=None, pedazo=None):
        tEst = t - self.tEntrada
        if aruco is not None and aruco["d"] >= D_VER_ARUCO_M and self.estado != "ACOPLAR":
            aruco = None                                # muy lejos para empezar a acoplar
        if len(self.cruzadas) >= self.nParejas:
            pareja = None                               # ya cruzo todas: solo el ArUco
        lejana = None                                   # 28 nov: distancia de una pareja vista pero lejos
        if pareja is not None:
            g = self.estima.aGlobal(pareja["x"], pareja["y"])
            if self.estado in ("CONOS", "ALINEAR"):
                if math.hypot(g[0] - self.centro[0], g[1] - self.centro[1]) < TOL_MISMA_M:
                    # 30 nov (16:25): ya alineada, o de cerca con un cono cortado (cono entero y pedazo), la vista
                    # solo dice que la sigue viendo: no cambia el centro ni el objetivo ni hacia donde apunta
                    if self.estado == "CONOS" and (self.cruceAlineado or
                                                  (pareja.get("conPedazo") and pareja["d"] < D_COMPROMISO_M)):
                        self.tVisto = t
                        self.dPareja = min(self.dPareja, pareja["d"])
                        pareja = None
                    elif not (self.estado == "ALINEAR" and pareja.get("conPedazo")):
                        # 1 dic: en ALINEAR, cono y pedazo (girando) daba el centro ~17 cm corrido: no se usa
                        self.centro = g                 # la misma: se actualiza
                else:
                    self.otra = g                       # es la siguiente: se recuerda hacia donde esta
                    pareja = None
            elif self.estado == "IR_HACIA_PAREJA":
                # Mantener fija la referencia para medir el avance y confirmar la misma puerta.
                # 28 nov: tambien sirve una pareja igual o mas cerca que la recordada (de lejos la posicion
                # recordada puede quedar corrida mas de 1 m); una mas lejos no (asi no se va a otra puerta)
                misma = math.dist(g, self.otra) < TOL_MISMA_M
                masCerca = pareja["d"] <= self.distA(self.otra) + MARGEN_CERCA_M
                if pareja["d"] > D_SEGUIR_M or not (misma or masCerca or self.yendoAPedazo):   # 28 nov: pedazo
                    pareja = None
            elif pareja["d"] > D_SEGUIR_M:
                objetivo = self.siguienteMapa()         # 28 nov: con --mapa, confirmar que es la siguiente
                if self.estado in ("EXPLORAR", "BUSCAR") and (objetivo is None or math.dist(g, objetivo) < TOL_LEJANA_MAPA_M):
                    self.otra = g
                    lejana = pareja["d"]
                pareja = None

        # ---------- transiciones ----------
        if self.estado in ("ESPERAR_PUERTA", "BUSCAR_SALIDA"):
            if pareja is not None and pareja["d"] <= D_SEGUIR_M:
                self.entrarConos(t, pareja)
            elif self.estado == "BUSCAR_SALIDA" and (tEst >= T_VUELTA_S or self.girado >= 360):
                self.cambiar("ESPERAR_PUERTA", t, f"salida {self.salida}: fin de giro sin puerta confirmada")
            elif self.estado == "ESPERAR_PUERTA" and not self.cruzadas and tEst >= T_ESPERAR_PUERTA_S:
                self.sinFrontal = True          # 28 nov (David): no ve la puerta de frente: arranca igual
                self.cambiar("EXPLORAR", t, f"{tEst:.0f} s sin ver la puerta frontal: arranca igual y busca la primera pareja")
        elif self.estado in ("EXPLORAR", "IR_HACIA_PAREJA"):
            if eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S:
                self.esquivarOMiedo(t, eNuevo, f"frente a {eNuevo.distFrente:.0f} cm")
            elif pareja is not None:
                self.entrarConos(t, pareja)
            elif aruco is not None and not self.parejaAntesDelAruco(aruco):   # 30 nov: primero la pareja que falta
                self.entrarAcoplar(t, aruco)
            elif self.estado == "IR_HACIA_PAREJA" and self.yendoAPedazo and cono is not None:
                self.irHaciaCono(t, cono)                # 28 nov: yendo al pedazo ya ve un cono entero
            elif self.estado == "IR_HACIA_PAREJA":
                distancia = self.distA(self.otra)
                if distancia < R_LLEGADA_M and self.perdidaDeCerca():
                    self.marcarCruzada(t, f"zona de la pareja {len(self.cruzadas) + 1} alcanzada ({distancia:.2f} m), "
                                          f"la habia visto a {self.dPareja:.2f} m: cuenta como cruzada")
                elif distancia < R_LLEGADA_M:
                    self.entrarBuscar(t, f"zona de la pareja alcanzada ({distancia:.2f} m) sin confirmacion")
                elif self.sinProgreso(t, distancia):
                    self.entrarBuscar(t, f"{T_SIN_PROGRESO_S:g} s sin progreso estimado hacia la pareja")
            elif self.otra is not None:
                self.cambiar("IR_HACIA_PAREJA", t, f"pareja recordada a {self.distA(self.otra):.2f} m")
            elif cono is not None:                      # 28 nov: un cono solo: acercarse a verlo
                self.irHaciaCono(t, cono)
            elif pedazo is not None:                    # 28 nov: solo un pedazo, hacia donde dice el mapa
                self.irHaciaPedazo(t, pedazo)
            elif tEst >= T_AVANZAR_S:
                self.entrarBuscar(t, f"{tEst:.1f} s sin ver una pareja ni un ArUco dentro del alcance")
        elif self.estado == "BUSCAR":
            if pareja is not None:
                self.entrarConos(t, pareja)
            elif aruco is not None:
                self.entrarAcoplar(t, aruco)
            elif lejana is not None:                    # 28 nov: antes seguia girando hasta terminar la vuelta
                self.cambiar("IR_HACIA_PAREJA", t, f"pareja lejana a {lejana:.2f} m, deja de girar y va hacia ella")
            elif cono is not None and self.fase == "mirar":   # 28 nov: un cono solo, visto quieto
                self.irHaciaCono(t, cono)
            elif pedazo is not None and self.fase == "mirar":  # 28 nov: solo un pedazo, hacia el mapa
                self.irHaciaPedazo(t, pedazo)
            elif tEst >= T_VUELTA_S or self.girado >= 360:
                self.cambiar("EXPLORAR", t, "fin de busqueda sin referencia dentro del alcance")
        elif self.estado == "MIEDO":
            self.revisarSalidaMiedo(t, eNuevo)
        elif self.estado == "ESQUIVAR":
            self.revisarEsquivar(t, eNuevo)
        elif self.estado == "CONOS":
            if pareja is not None:
                self.tVisto = t
                self.dPareja = pareja["d"]
                self.conPedazo = bool(pareja.get("conPedazo"))
                self.objetivoCruce = self.puntoDeCruce(pareja)
            dPuerta = max(0.0, self.distA(self.objetivoCruce) - PASAR_M)
            if (self.usarAlinear and not self.alineada and pareja is not None and not self.conPedazo
                    and pareja["d"] <= D_ALINEAR_M and abs(self.ejePareja(pareja)) > ANG_ALINEAR
                    and not self.enSalida()):
                self.entrarAlinear(t, pareja)          # 30 nov: llega muy inclinado: primero alinearse
            elif (eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S
                    and dPuerta * 100 > eNuevo.distFrente + 30):
                self.otra = self.centro                 # despues de esquivar, volver a buscarla
                self.esquivarOMiedo(t, eNuevo, f"obstaculo a {eNuevo.distFrente:.0f} cm antes de la pareja")
            elif t - self.tVisto > T_PERDIDA_S and self.dPareja > D_COMPROMISO_M and not self.cruceAlineado:
                self.otra = self.centro
                if self.enSalida():
                    self.buscarPuertaSalida(t, "pareja perdida")
                else:
                    self.cambiar("IR_HACIA_PAREJA", t, "pareja perdida, volver a su ultima posicion")
            elif self.cruzo():
                self.marcarCruzada(t, f"cruzo pareja {len(self.cruzadas) + 1}")
            elif self.enSalida() and pareja is None and self.dPareja <= D_COMPROMISO_M:
                # Aun si la estima se congela, acotar el avance cuando los conos salen del encuadre.
                tiempoCruce = (self.dPareja + PASAR_M) * 1000 / V_CONOS_CERCA
                if t - self.tVisto >= tiempoCruce:
                    self.buscarPuertaSalida(t, "cruce sin confirmar al agotar el avance previsto")
        elif self.estado == "ACOPLAR":
            if aruco is not None:
                self.tVisto = t
                self.dAruco = aruco["d"]
            # 30 nov (casa): un obstaculo ANTES de la pared del ArUco (no la pared): esquivar como en CONOS.
            # Antes ACOPLAR no miraba obstaculos y fue derecho contra las cajas (lo freno el IR).
            dPared = (self.dAruco + X_CAM_M) * 100     # cm del centro del robot a la pared
            # Sin esperar T_MIN_ESTADO_S: al entrar desde BUSCAR la caja ya puede estar cerca (sim: 1 choque en 20 -> 0)
            if (eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM
                    and dPared > eNuevo.distFrente + 30):
                self.esquivarOMiedo(t, eNuevo, f"obstaculo a {eNuevo.distFrente:.0f} cm antes del ArUco")
            elif aruco is None and t - self.tVisto > T_PERDIDA_ARUCO_S:
                self.retomarAvance(t, "se perdio el ArUco")

        # ---------- acciones ----------
        if self.estado == "IR_HACIA_PAREJA":
            return self.avanzar(t, self.otra)
        if self.estado == "EXPLORAR":
            objetivo = self.objetivoMapa()              # 28 nov: con --mapa avanza hacia la siguiente pareja
            if objetivo is None and self.cruzadas:
                cx, cy = self.cruzadas[-1]
                objetivo = (cx + D_SEGUIR_DERECHO_M * self.dirCruce[0],
                            cy + D_SEGUIR_DERECHO_M * self.dirCruce[1])
            return self.avanzar(t, objetivo)
        if self.estado in ("BUSCAR", "BUSCAR_SALIDA"):
            return self.buscarATramos(t)
        if self.estado == "MIEDO":
            vx, w = miedo(self.sentidoMiedo)
            return vx, 0, w
        if self.estado == "ALINEAR":
            return self.alinear(t, pareja, eNuevo)
        if self.estado == "ESQUIVAR":                   # 30 nov: de lado, sin avanzar ni girar
            return 0, self.sentidoLado * SIGNO_VY * V_LADO, 0
        if self.estado == "CONOS":
            if self.enSalida() and pareja is None and self.dPareja > D_COMPROMISO_M:
                return 0, 0, 0
            err = pareja["ang"] if pareja is not None else self.errorRumbo(*self.objetivoCruce)
            v = V_CONOS if self.dPareja > 1.0 else V_CONOS_CERCA
            if t - self.tSalidaLado < T_PASAR_LADO_S:  # 30 nov: recien se corrio de lado: pasar la caja derecho
                return v, 0, 0
            return v * max(0.0, math.cos(math.radians(err))), 0, limitar(K_CONOS * err, W_DESTINO_MAX)
        if self.estado == "ACOPLAR":
            return self.acoplar(t, aruco)
        return 0, 0, 0


# ================= ENLACE CON LA IDEABOARD =================
def leerMatriz(txt):
    """MATRIZ,t_ms,0:d,5:d,...,180:d -> {angulo: distancia en cm}"""
    m = {}
    try:
        for p in txt.split(",")[2:]:
            a, d = p.split(":")
            m[int(a)] = int(d)
    except ValueError:
        return None
    return m if len(m) == 37 else None


def leerTelemetria(txt):
    """vx:150 vx_est:148 vy:0 vy_est:-2 w:0 w_est:1 -> (vx, vy, w) medidos con los encoders"""
    d = {}
    try:
        for p in txt.split():
            k, v = p.split(":", 1)
            d[k] = float(v)
        return d["vx_est"], d["vy_est"], d["w_est"]
    except (ValueError, KeyError):
        return None


class Enlace:
    def __init__(self, seco):
        import serial
        # 26 nov: solo ttyUSB (la IdeaBoard es CH340). La Teensy ahora va por USB a la Pi y sale como ttyACM0
        puertos = sorted(glob.glob("/dev/ttyUSB*"))
        if not puertos:
            sys.exit("No aparece la IdeaBoard: revisar el cable USB (que sea de datos)")
        self.ser = serial.Serial(puertos[0], 115200, timeout=0.05)
        print("IdeaBoard en", puertos[0])
        self.seco = seco
        self.pendiente = b""
        self.matriz = None            # matriz nueva (None si no llego otra)
        self.vel = []                 # velocidades medidas desde el ciclo anterior
        self.habilitada = False
        self.avisos = []
        self.cmd = (0, 0, 0)          # lo ultimo que se mando
        self.tCmd = 0.0

    def escribir(self, txt):
        self.ser.write((txt + "\n").encode())

    def procesar(self, txt):
        if txt.startswith("MATRIZ,"):
            m = leerMatriz(txt)
            if m:
                self.matriz = m
        elif txt.startswith("vx:"):
            v = leerTelemetria(txt)
            if v:
                self.vel.append(v)
        elif txt.startswith("ESTADO,"):
            habilitada = txt == "ESTADO,HABILITADO"
            if habilitada != self.habilitada:
                self.avisos.append(txt)
            self.habilitada = habilitada
        elif txt.startswith(("INTERRUMPIDO", "FALLA", "AVISO", "ERR", "ARRANQUE")):
            self.avisos.append(txt)

    def leer(self, esperarHasta=None, segundos=0.0):
        """Procesa lo que llego. Con esperarHasta, lee hasta que llegue una linea que empiece asi."""
        fin = time.time() + segundos
        while True:
            self.pendiente += self.ser.read(self.ser.in_waiting or (1 if segundos else 0))
            while b"\n" in self.pendiente:
                linea, self.pendiente = self.pendiente.split(b"\n", 1)
                txt = linea.decode(errors="replace").strip()
                if not txt:
                    continue
                self.procesar(txt)
                if esperarHasta and txt.startswith(esperarHasta):
                    return txt
            if time.time() >= fin:
                return None

    def iniciar(self):
        print("Esperando a la IdeaBoard...")
        self.leer("INFO,PERCEPCION_LISTA", 3)        # al abrir el puerto se puede reiniciar
        self.escribir("0,0,0")
        for _ in range(3):                            # #matriz prende o apaga: se insiste hasta SI
            self.escribir("#matriz")
            if self.leer("INFO,MATRIZ", 1.5) == "INFO,MATRIZ,SI":
                print("Matriz: SI")
                break
        else:
            print("AVISO: la IdeaBoard no confirmo la matriz")
        for _ in range(4):                            # telemetria de la Teensy: 0 -> 1 -> 2 -> 3 -> 0
            self.escribir("t")
            if self.leer("TELEMETRIA,", 1.5) == "TELEMETRIA,2":
                print("Telemetria 2: SI (la estima usa las velocidades medidas)")
                break
        else:
            print("AVISO: sin telemetria 2; la estima usa los comandos")
        self.escribir("ESTADO?")
        print(self.leer("ESTADO,", 1.5))

    def mandar(self, vx, vy, w, t):
        if self.seco:
            vx = vy = w = 0
        cmd = (int(round(float(vx))), int(round(float(vy))), int(round(float(w))))
        if cmd != self.cmd or t - self.tCmd > 0.5:   # solo si cambia, o cada 0.5 s
            self.escribir("%d,%d,%d" % cmd)
            self.cmd = cmd
            self.tCmd = t

    def cerrar(self):
        self.escribir("0,0,0")
        time.sleep(0.1)
        self.ser.close()


# ================= REGISTRO =================
class Registro:
    def __init__(self):
        nombre = time.strftime("nav_%Y%m%d_%H%M%S")   # 1 dic: una carpeta por corrida
        self.base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros", nombre, nombre)
        os.makedirs(os.path.dirname(self.base), exist_ok=True)
        self.f = open(self.base + ".csv", "w", newline="")
        self.csv = csv.writer(self.f, lineterminator="\n")
        self.f.write("t,estado,punto,x,y,th,vx,vy,w,dFrente,sIzq,sDer,nConos,parD,parAng,"
                     "arD,arAng,arAsim,ms,aviso,activacion\n")
        self.nFotos = 0
        copiarSalida(self.base)         # 1 dic: imprime "Registro: ..." y guarda la terminal en la carpeta

    def fila(self, t, maq, cmd, conos, pareja, aruco, ms, aviso):
        e = maq.e
        par = (f"{pareja['d']:.2f}", f"{pareja['ang']:.1f}") if pareja else ("", "")
        ar = (f"{aruco['d']:.2f}", f"{aruco['ang']:.1f}", f"{aruco['asim']:.3f}") if aruco else ("", "", "")
        est = (f"{e.distFrente:.0f}", f"{e.sIzq:.2f}", f"{e.sDer:.2f}") if e else ("", "", "")
        self.csv.writerow((f"{t:.2f}", maq.estado, maq.punto + 1, f"{maq.estima.x:.3f}", f"{maq.estima.y:.3f}",
                           f"{maq.estima.th:.1f}", *cmd, *est, len(conos), *par, *ar,
                           f"{ms:.0f}", aviso, maq.activacion))

    def foto(self, img):
        if self.nFotos < MAX_FOTOS:
            self.nFotos += 1
            import cv2
            cv2.imwrite(f"{self.base}_{self.nFotos:02d}.jpg", img)

    def cerrar(self):
        self.f.close()


# ================= PROGRAMA PRINCIPAL =================
def parar(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description="Navegacion del robot mecanum")
    parser.add_argument("--seguir", action="store_true", help="seguir puertas sin usar el croquis")
    parser.add_argument("--salida", choices=("normal", "lluvia"), help="primer desvio en modo --seguir")
    parser.add_argument("--parejas", type=int, default=N_PAREJAS, help="numero de puertas del recorrido")
    parser.add_argument("--casa", action="store_true", help="usar la ruta corta de prueba")
    parser.add_argument("--seco", action="store_true", help="probar sin mover los motores")
    parser.add_argument("--ver", action="store_true", help="mostrar la camara en el escritorio")
    parser.add_argument("--giros", help="28 nov: lado de busqueda despues de cada pareja, ej. izq,der,der")
    parser.add_argument("--rapido", action="store_true",
                        help="30 nov: velocidades mas altas (CONOS 180, ACOPLAR 150, BUSCAR 60 grados/s, de lado 120)")
    parser.add_argument("--corregir", action="store_true",
                        help="30 nov: con --alinear, antes de cruzar confirma con la camara y se corre al centro de la pareja")
    parser.add_argument("--centrar", action="store_true",
                        help="30 nov: frente al ArUco, correrse de lado hasta su eje antes de arrimar (Teensy 30nov_lado_b)")
    parser.add_argument("--alinear", action="store_true",
                        help="30 nov: si llega inclinado a una pareja, girar y correrse de lado hasta su eje (Teensy 30nov_lado_b)")
    parser.add_argument("--lado", action="store_true",
                        help="30 nov: ante un obstaculo correrse de lado (necesita la Teensy 30nov_lado_b)")
    parser.add_argument("--mapa", choices=tuple(MAPAS), help="28 nov: mapa aproximado como guia (lab o pista)")
    args = parser.parse_args()
    if args.salida and (not args.seguir or args.parejas < 1):
        parser.error("--salida requiere --seguir y al menos una pareja")
    if (args.giros or args.mapa or args.lado) and not args.seguir:
        parser.error("--giros, --mapa y --lado son para --seguir")
    giros = args.giros.split(",") if args.giros else []
    if any(g not in GIROS for g in giros):
        parser.error("--giros: usar izq o der separados por comas, ej. izq,der,der")
    seco, ver = args.seco, args.ver
    if ver and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        sys.exit("--ver necesita el escritorio: correrlo desde la Terminal del VNC")
    if args.casa:
        RUTA[:] = RUTA_CASA
        print("RUTA DE LA CASA:", RUTA)
    import vision          # aqui y no arriba: asi la maquina se puede probar en la PC sin OpenCV
    if ver:
        import cv2

    signal.signal(signal.SIGTERM, parar)                # pkill
    if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:
        signal.signal(signal.SIGHUP, parar)             # se cayo el SSH (con nohup no se usa)

    enlace = Enlace(seco)
    cam = vision.Camara()
    maq = Maquina(seguir=args.seguir, salida=args.salida)
    maq.nParejas = args.parejas
    maq.giros = [GIROS[g] for g in giros]
    maq.lado = args.lado
    maq.usarAlinear = args.alinear
    maq.usarCentrar = args.centrar
    maq.usarCorregir = args.corregir
    if args.lado:
        print("LADO: ante un obstaculo se corre de lado si el costado esta libre (Teensy 30nov_lado_b)")
    if args.rapido:
        aplicarRapido()
        print(f"RAPIDO: {RAPIDO}, avanzar {V_DEAMBULAR_RAPIDO} mm/s")
    maq.mapa = MAPAS[args.mapa] if args.mapa else None
    reg = Registro()
    if seco:
        print("MODO SECO: no se mueven los motores")
    if maq.seguir:
        print(f"MODO SEGUIR: sin ruta, cruza {maq.nParejas} parejas y despues busca el ArUco")
        if args.salida:
            print(f"SALIDA: {args.salida} (primera puerta de frente)")
        if giros:
            print(f"GIROS despues de cada pareja: {', '.join(giros)}")
        if maq.mapa:
            print(f"MAPA {args.mapa} (solo como guia): parejas {maq.mapa['parejas']}, base {maq.mapa['base']}")
            if "ancla" in maq.mapa:
                print(f"  lluvia: el mapa empieza a contar al cruzar la pareja {maq.mapa['ancla'] + 1} (antes solo --giros)")
    try:
        enlace.iniciar()
        print("Listo. Presionar el boton de la Teensy para arrancar.")
        tAnt = time.time()
        tTelem = 0.0
        tPregunta = 0.0
        tImpreso = 0.0
        dFAnterior = 999.0     # cm, frente de la matriz anterior
        while True:
            t = time.time()
            enlace.leer()
            e = None
            if enlace.matriz is not None:
                e = calcularEstimulos(enlace.matriz)
                enlace.matriz = None
                # 27 nov: el frente sale bien solo en un sentido del barrido (una matriz si y otra no),
                # asi que para MIEDO se usa el mas cercano de las dos ultimas matrices
                dFNuevo = e.distFrente
                e.distFrente = min(dFNuevo, dFAnterior)
                dFAnterior = dFNuevo

            img = cam.foto()
            mascara = vision.mascaraConos(img)
            pedazos = []
            conos = vision.buscarConos(img, mascara, pedazos)
            maq.conosVistos = conos             # 30 nov: --corregir
            pareja = maq.elegirPareja(conos)
            if pareja is None and maq.seguir:
                pareja = maq.parejaConPedazo(conos, pedazos)   # 28 nov: un cono entero y un pedazo, si el mapa coincide
            if maq.seguir:
                buscar = maq.estado != "CONOS" and not maq.enSalida()
            else:
                buscar = RUTA[maq.punto][2] == "base" or maq.estado == "ACOPLAR"   # solo en el ultimo tramo
            aruco = vision.buscarAruco(img) if buscar else None

            cono = maq.conoSuelto(conos) if pareja is None else None   # 28 nov: un cono sin su pareja
            pedazo = maq.pedazoHaciaMapa(pedazos) if pareja is None and cono is None else None   # 28 nov
            vx, vy, w = maq.paso(t, e, pareja, aruco, enlace.habilitada, cono, pedazo)
            cmdAnt = enlace.cmd
            enlace.mandar(vx, vy, w, t)

            # estima: velocidades medidas por la Teensy; si no llegan, lo que se mando
            dt = t - tAnt
            tAnt = t
            if enlace.vel:
                tTelem = t
                for mvx, mvy, mw in enlace.vel:
                    maq.estima.mover(mvx, mvy, mw, dt / len(enlace.vel))
                enlace.vel = []
            elif t - tTelem > 0.3:
                maq.estima.mover(cmdAnt[0], cmdAnt[1], cmdAnt[2], dt)

            if maq.estado == "ESPERA" and t - tPregunta > 1.0:   # por si se perdio un aviso de la Teensy
                enlace.escribir("ESTADO?")
                tPregunta = t

            if ver:   # 27 nov: lo mismo que las fotos del registro (cuenta en los ms del ciclo)
                cv2.imshow("camara", vision.dibujar(img, conos, pareja, aruco, f"{maq.estado} P{maq.punto + 1}", pedazos))
                cv2.imshow("mascara", mascara)   # 27 nov: blanco = lo que el programa toma como color de cono
                cv2.waitKey(1)

            # registro, avisos y fotos
            cambioEstado = any(" <- " in a for a in maq.avisos)
            avisos = enlace.avisos + maq.avisos
            enlace.avisos = []
            maq.avisos = []
            ms = (time.time() - t) * 1000
            reg.fila(t, maq, enlace.cmd, conos, pareja, aruco, ms, " | ".join(avisos))
            for a in avisos:
                print(f"[{time.strftime('%H:%M:%S')}] {a}", flush=True)
            if cambioEstado:
                reg.foto(vision.dibujar(img, conos, pareja, aruco, f"{maq.estado} P{maq.punto + 1}", pedazos))
            if t - tImpreso > 0.5:
                tImpreso = t
                e = maq.e
                print(f"{maq.estado:9s} P{maq.punto + 1}  x={maq.estima.x:5.2f} y={maq.estima.y:5.2f} "
                      f"th={maq.estima.th:6.1f}  cmd={enlace.cmd}  "
                      f"dF={(round(e.distFrente) if e else '-'):>4}  conos={len(conos)}  "
                      f"par={'%.2f m %.0f' % (pareja['d'], pareja['ang']) if pareja else '-'}  "
                      f"ar={'%.2f m' % aruco['d'] if aruco else '-'}  {ms:.0f} ms  "
                      f"activacion={maq.activacion}", flush=True)

            espera = T_CICLO - (time.time() - t)
            if espera > 0:
                time.sleep(espera)
    except KeyboardInterrupt:
        pass
    finally:
        enlace.cerrar()                  # siempre 0,0,0
        cam.cerrar()
        reg.cerrar()
        if ver:
            cv2.destroyAllWindows()
        try:
            print("\nDetenido. Registro en", reg.base + ".csv")
        except OSError:
            pass


# ================= 1 dic: COPIA DE LA TERMINAL =================
class Salida:
    """Escribe en la terminal y guarda una copia en la carpeta de la corrida.
    Hasta que Registro abre la copia, lo impreso queda en memoria."""
    def __init__(self, terminal):
        self.terminal = terminal
        self.f = None
        self.pendiente = []

    def write(self, txt):
        self.terminal.write(txt)
        if self.f:
            self.f.write(txt)
        else:
            self.pendiente.append(txt)
        return len(txt)

    def flush(self):
        self.terminal.flush()
        if self.f:
            self.f.flush()

    def abrir(self, archivo):
        self.f = open(archivo, "w", encoding="utf-8", buffering=1)   # linea por linea: queda aunque se corte
        self.f.write("Comando: python3 " + " ".join(sys.argv) + "\n")
        self.f.write("".join(self.pendiente))
        self.pendiente = []

    def __getattr__(self, nombre):      # lo demas (encoding, isatty...) es de la terminal
        return getattr(self.terminal, nombre)


def copiarSalida(base):
    """1 dic: lo que sale en la terminal tambien queda en <base>_terminal.txt."""
    if isinstance(sys.stdout, Salida):
        sys.stdout.abrir(base + "_terminal.txt")
    print("Registro:", base + ".csv")


if __name__ == "__main__":
    sys.stdout = Salida(sys.stdout)     # 1 dic: copia de la terminal
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc(file=sys.stdout)   # el error tambien queda en la copia
        sys.exit(1)
