# Medir la asimetria (asim) del ArUco con el robot quieto (30 nov)
# Sirve para decidir si ACOPLAR puede corregir de lado: a 0.7 m, 10 cm de corrimiento dan asim ~0.01.
# Para cada posicion toma 30 fotos (~3 s) y da distancia, angulo y asim: promedio y cuanto varia.
# Tambien calcula asim con las esquinas refinadas a subpixel, para ver si asi varia menos.
# Uso (sin navegacion.py corriendo, usa la camara):  python3 prueba_aruco.py
# Robot quieto a ~0.7 m del ArUco y mirandolo de frente al centro (ang cerca de 0).
# "Izquierda" = el robot corrido hacia SU izquierda, visto desde atras del robot.

import os
import statistics
import time

import cv2
import numpy as np

import vision

N_FOTOS = 30
POSICIONES = ["centrado", "10 cm a la izquierda", "20 cm a la izquierda",
              "10 cm a la derecha", "20 cm a la derecha"]

parametros = cv2.aruco.DetectorParameters()
parametros.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
detectorFino = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(vision.DICCIONARIO), parametros)


def asimFina(img):
    """asim con las esquinas a subpixel (None si no lo ve)."""
    esquinas, ids, _ = detectorFino.detectMarkers(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    if ids is None:
        return None
    for k, idm in enumerate(ids.flatten()):
        if idm == vision.ID_BASE:
            p = esquinas[k].reshape(4, 2)
            hIzq, hDer = np.linalg.norm(p[3] - p[0]), np.linalg.norm(p[2] - p[1])
            return (hIzq - hDer) / (hIzq + hDer)
    return None


def medir(cam):
    d, ang, asim, fina, faltan = [], [], [], [], 0
    for _ in range(N_FOTOS):
        img = cam.foto()
        ar = vision.buscarAruco(img)
        if ar is None:
            faltan += 1
            continue
        d.append(float(ar["d"]))
        ang.append(float(ar["ang"]))
        asim.append(float(ar["asim"]))
        f = asimFina(img)
        if f is not None:
            fina.append(float(f))
    return d, ang, asim, fina, faltan


def texto(nombre, d, ang, asim, fina, faltan):
    if not d:
        return f"{nombre:22s}  no se vio el ArUco ({faltan} fotos)"
    de = lambda x: statistics.pstdev(x) if len(x) > 1 else 0.0
    t = (f"{nombre:22s}  d {statistics.mean(d):.3f} m   ang {statistics.mean(ang):+5.1f}   "
         f"asim {statistics.mean(asim):+.4f} (varia {de(asim):.4f}, de {min(asim):+.4f} a {max(asim):+.4f})")
    if fina:
        t += f"   subpixel {statistics.mean(fina):+.4f} (varia {de(fina):.4f})"
    if faltan:
        t += f"   [{faltan} fotos sin ArUco]"
    return t


def main():
    cam = vision.Camara()
    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros")
    os.makedirs(carpeta, exist_ok=True)
    archivo = os.path.join(carpeta, time.strftime("aruco_asim_%Y%m%d_%H%M%S.txt"))
    filas = []
    try:
        for pos in POSICIONES:
            while True:
                input(f"\nRobot {pos} del eje del ArUco, a ~0.7 m y mirando al centro. Enter para medir...")
                fila = texto(pos, *medir(cam))
                print(fila)
                if input("Enter = siguiente posicion, r = repetir: ").strip().lower() != "r":
                    break
            filas.append(fila)
    except KeyboardInterrupt:
        print("\nCortado con Ctrl+C")
    finally:
        cam.cerrar()
        with open(archivo, "w") as f:
            f.write("\n".join(filas) + "\n")
        print("\nResumen:")
        print("\n".join(filas))
        print("Guardado en", archivo)


if __name__ == "__main__":
    main()
