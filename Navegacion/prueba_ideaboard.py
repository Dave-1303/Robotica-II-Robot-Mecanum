# Prueba de la conexion Pi -> IdeaBoard -> Teensy (25 nov)
# Cable USB de la Pi al USB-C de la IdeaBoard (en vez del Tipo-C del power bank).
# La IdeaBoard manda la matriz si se le pide con #matriz, y le pasa a la Teensy
# las lineas vx,vy,w (lo que contesta la Teensy vuelve por el mismo USB).
# Se corre por SSH, no abre ventanas:  python3 prueba_ideaboard.py
# Ctrl+C en cualquier momento: manda 0,0,0 y sale.

import glob
import sys
import time

try:
    import serial
except ImportError:
    print("Falta pyserial: sudo apt install -y python3-serial")
    sys.exit(1)

BAUDIOS = 115200
V_PRUEBA = 100      # mm/s hacia adelante; el 27 oct con 100,0,0 arrancaron bien las 4 ruedas
T_PRUEBA = 2.0      # s que se mueve
N_MATRICES = 5      # cuantas matrices mostrar (una cada ~0.72 s)

pendiente = b""     # pedazo de linea que todavia no termina


def buscarPuerto():
    # 26 nov: solo ttyUSB (la IdeaBoard es CH340). La Teensy ahora va por USB a la Pi y sale como ttyACM0
    puertos = sorted(glob.glob("/dev/ttyUSB*"))
    if not puertos:
        print("No aparece la IdeaBoard. Revisar el cable USB (que sea de datos) y ver: ls /dev/tty*")
        sys.exit(1)
    return puertos[0]


def leerLineas(ser, segundos):
    """Junta las lineas completas que lleguen durante unos segundos."""
    global pendiente
    lineas = []
    fin = time.time() + segundos
    while time.time() < fin:
        pendiente += ser.read(ser.in_waiting or 1)   # si no hay nada espera hasta 0.1 s
        while b"\n" in pendiente:
            linea, pendiente = pendiente.split(b"\n", 1)
            txt = linea.decode(errors="replace").strip()
            if txt:
                lineas.append(txt)
    return lineas


def leerMatriz(txt):
    """MATRIZ,t_ms,0:d,5:d,...,180:d  ->  {angulo: distancia en cm} (999 = libre)"""
    matriz = {}
    for p in txt.split(",")[2:]:
        if ":" in p:
            a, d = p.split(":")
            matriz[int(a)] = int(d)
    return matriz


def mostrar(lineas):
    """Imprime lo que llego; la matriz se resume en una linea."""
    for txt in lineas:
        if txt.startswith("MATRIZ,"):
            m = leerMatriz(txt)
            if not m:
                continue
            aMin = min(m, key=m.get)
            print(f"  matriz: der(0)={m.get(0)}  frente(90)={m.get(90)}  izq(180)={m.get(180)}"
                  f"  | mas cerca: {m[aMin]} cm a {aMin} grados  ({len(m)} angulos)")
        else:
            print("  ", txt)


def enviar(ser, txt):
    ser.write((txt + "\n").encode())
    print(">>", txt)


puerto = buscarPuerto()
print("Puerto:", puerto)
ser = serial.Serial(puerto, BAUDIOS, timeout=0.1)

try:
    # 1) Al abrir el puerto la IdeaBoard se puede reiniciar (como con el monitor de Arduino)
    print("\n1) Esperando a la IdeaBoard (3 s)...")
    mostrar(leerLineas(ser, 3))

    # 2) Velocidad en cero antes de todo: la Teensy la guarda aunque este detenida
    print("\n2) Velocidad en cero")
    enviar(ser, "0,0,0")
    mostrar(leerLineas(ser, 0.5))

    # 3) Prender la matriz. #matriz prende o apaga: si contesta NO, se manda otra vez
    print("\n3) Pidiendo la matriz")
    enviar(ser, "#matriz")
    resp = leerLineas(ser, 1)
    mostrar(resp)
    if "INFO,MATRIZ,NO" in resp:
        enviar(ser, "#matriz")
        mostrar(leerLineas(ser, 1))

    print(f"\n   {N_MATRICES} matrices (poner la mano o una caja frente al robot y ver si cambia):")
    mostrar(leerLineas(ser, N_MATRICES * 0.72))

    # se apaga para que no llene la pantalla en la prueba de las ruedas
    enviar(ser, "#matriz")
    mostrar(leerLineas(ser, 0.5))

    # 4) La Teensy tiene que estar habilitada (boton) para mover las ruedas
    print("\n4) Estado de la Teensy")
    enviar(ser, "ESTADO?")
    resp = leerLineas(ser, 1)
    mostrar(resp)
    habilitada = "ESTADO,HABILITADO" in resp
    if not habilitada:
        print("   Presionar el boton de la Teensy (con las ruedas en el aire). Espero 30 s...")
        fin = time.time() + 30
        while time.time() < fin and not habilitada:
            resp = leerLineas(ser, 0.5)
            mostrar(resp)
            habilitada = "ESTADO,HABILITADO" in resp

    # 5) Ruedas en el aire: adelante unos segundos y alto
    if habilitada:
        input(f"\n5) Ruedas en el aire? Enter para mandar {V_PRUEBA},0,0 por {T_PRUEBA} s...")
        ser.reset_input_buffer()
        pendiente = b""
        enviar(ser, f"{V_PRUEBA},0,0")
        mostrar(leerLineas(ser, T_PRUEBA))
        enviar(ser, "0,0,0")
        mostrar(leerLineas(ser, 1))
        print("\nListo: si salio ACK y las 4 ruedas giraron hacia adelante, la conexion funciona.")
    else:
        print("\nNo se habilito la Teensy; se salta la prueba de las ruedas.")

except KeyboardInterrupt:
    print("\nCortado con Ctrl+C")

finally:
    ser.write(b"0,0,0\n")   # por seguridad, siempre termina en cero
    ser.close()
