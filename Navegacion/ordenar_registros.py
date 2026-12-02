# 1 dic: ordena registros/ en una carpeta por corrida.
#   nav_AAAAMMDD_HHMMSS.csv y sus fotos nav_AAAAMMDD_HHMMSS_NN.jpg -> registros/nav_AAAAMMDD_HHMMSS/
#   lado_*.txt (prueba_lado.py) -> registros/prueba_lado/
#   aruco_asim_*.txt (prueba_aruco.py) -> registros/prueba_aruco/
# Uso: python3 ordenar_registros.py          solo muestra lo que haria
#      python3 ordenar_registros.py --mover  mueve los archivos
# No borra nada. Si el archivo ya esta en la carpeta de destino, no lo toca.
import os
import re
import shutil
import sys

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros")
CORRIDA = re.compile(r"^(nav_\d{8}_\d{6})(_\d+)?\.(csv|jpg)$")


def destino(nombre):
    m = CORRIDA.match(nombre)
    if m:
        return m.group(1)
    if nombre.startswith("lado_"):
        return "prueba_lado"
    if nombre.startswith("aruco_asim_"):
        return "prueba_aruco"
    return None


def main():
    mover = "--mover" in sys.argv
    if not os.path.isdir(CARPETA):
        sys.exit("No existe " + CARPETA)
    movidos, repetidos, carpetas = 0, 0, set()
    for nombre in sorted(os.listdir(CARPETA)):
        ruta = os.path.join(CARPETA, nombre)
        sub = destino(nombre)
        if sub is None or not os.path.isfile(ruta):
            continue
        nueva = os.path.join(CARPETA, sub, nombre)
        if os.path.exists(nueva):
            print("ya esta en", sub + ":", nombre, "(no se mueve)")
            repetidos += 1
            continue
        if mover:
            os.makedirs(os.path.join(CARPETA, sub), exist_ok=True)
            shutil.move(ruta, nueva)
        movidos += 1
        carpetas.add(sub)
    print(("Movidos " if mover else "Se moverian ") + f"{movidos} archivos a {len(carpetas)} carpetas"
          + (f"; {repetidos} ya estaban" if repetidos else ""))
    if not mover and movidos:
        print("Para moverlos: python3 ordenar_registros.py --mover")


if __name__ == "__main__":
    main()
