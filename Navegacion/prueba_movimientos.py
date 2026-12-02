# Prueba de movimientos antes de la presentacion (2 dic)
# Secuencia: adelante, atras, izquierda (de lado), derecha (de lado) y un giro de 360 grados.
# Lee la telemetria 2 de la Teensy (velocidades medidas con los encoders) y suma cuanto se movio en
# cada tramo. Guarda todo en registros/prueba_movimientos/mov_<fecha>.txt.
# Uso (por SSH, sin navegacion.py corriendo; ~1 m libre alrededor del robot):
#   python3 prueba_movimientos.py
# Ctrl+C en cualquier momento: manda 0,0,0 y sale.

import glob
import os
import sys
import time

TS_S = 0.05             # la Teensy manda una linea de telemetria cada 50 ms
PAUSA_S = 1.5           # quieto entre tramos (que las ruedas paren)
# nombre, vx (mm/s), vy (mm/s, + izquierda), w (grados/s, + izquierda), segundos
TRAMOS = [("adelante", 150, 0, 0, 2.0),
          ("atras", -150, 0, 0, 2.0),
          ("izquierda (de lado)", 0, 100, 0, 2.0),
          ("derecha (de lado)", 0, -100, 0, 2.0),
          ("giro de 360 grados", 0, 0, 45, 8.0)]

pendiente = b""


def leerLineas(ser, segundos):
    """Junta las lineas completas que lleguen durante unos segundos."""
    global pendiente
    lineas = []
    fin = time.time() + segundos
    while time.time() < fin:
        pendiente += ser.read(ser.in_waiting or 1)
        while b"\n" in pendiente:
            linea, pendiente = pendiente.split(b"\n", 1)
            txt = linea.decode(errors="replace").strip()
            if txt:
                lineas.append(txt)
    return lineas


def enviar(ser, txt):
    ser.write((txt + "\n").encode())


def leerTelemetria(txt):
    """vx:150 vx_est:148 vy:0 vy_est:-2 w:0 w_est:1 -> (vx, vy, w) medidos, o None"""
    try:
        d = dict(p.split(":", 1) for p in txt.split())
        return float(d["vx_est"]), float(d["vy_est"]), float(d["w_est"])
    except (ValueError, KeyError):
        return None


def resumen(lineas, vx, vy, w, seg):
    """Lo que se pidio contra lo que midieron los encoders (suma de las velocidades medidas)."""
    medidas = [m for m in (leerTelemetria(x) for x in lineas if x.startswith("vx:")) if m is not None]
    if not medidas:
        return ["  (no llego telemetria: revisar que diga TELEMETRIA,2)"]
    x = sum(m[0] for m in medidas) * TS_S
    y = sum(m[1] for m in medidas) * TS_S
    giro = sum(m[2] for m in medidas) * TS_S
    return [f"  pedido:   x {vx * seg:+5.0f} mm   y {vy * seg:+5.0f} mm   giro {w * seg:+5.0f} grados",
            f"  medido:   x {x:+5.0f} mm   y {y:+5.0f} mm   giro {giro:+5.0f} grados   (encoders, {len(medidas)} lineas)"]


def esperarHabilitada(ser, segundos):
    enviar(ser, "ESTADO?")
    fin = time.time() + segundos
    while time.time() < fin:
        for txt in leerLineas(ser, 0.5):
            if txt.startswith("ESTADO,"):
                print("  ", txt)
            if txt == "ESTADO,HABILITADO":
                return True
    return False


def main():
    global pendiente
    import serial
    puertos = sorted(glob.glob("/dev/ttyUSB*"))
    if not puertos:
        sys.exit("No aparece la IdeaBoard: revisar el cable USB")
    ser = serial.Serial(puertos[0], 115200, timeout=0.1)
    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros", "prueba_movimientos")
    os.makedirs(carpeta, exist_ok=True)
    archivo = os.path.join(carpeta, time.strftime("mov_%Y%m%d_%H%M%S.txt"))
    todo = []
    try:
        print("Esperando a la IdeaBoard (3 s)...")
        leerLineas(ser, 3)
        enviar(ser, "0,0,0")
        leerLineas(ser, 0.5)
        enviar(ser, "VERSION?")
        version = next((x for x in leerLineas(ser, 0.7) if x.startswith("VERSION,")), "sin VERSION?")
        print("Teensy:", version)
        todo.append("### Teensy: " + version)
        for _ in range(4):                       # t pasa 0 -> 1 -> 2 -> 3 -> 0
            enviar(ser, "t")
            if "TELEMETRIA,2" in leerLineas(ser, 0.7):
                break
        else:
            sys.exit("No pude poner la telemetria en 2")
        print("Telemetria 2 (velocidades medidas)")
        if not esperarHabilitada(ser, 1):
            print("Presionar el pulsador del robot (espero 60 s)...")
            if not esperarHabilitada(ser, 60):
                sys.exit("La Teensy no se habilito")
        input("Marcar en el piso donde esta el robot y hacia donde mira. Enter para empezar...")
        for nombre, vx, vy, w, seg in TRAMOS:
            ser.reset_input_buffer()
            pendiente = b""
            print(f"\n>> {nombre}: {vx},{vy},{w} por {seg:g} s")
            enviar(ser, f"{vx},{vy},{w}")
            lineas = leerLineas(ser, seg)
            enviar(ser, "0,0,0")
            lineas += leerLineas(ser, PAUSA_S)
            avisos = [x for x in lineas if not x.startswith("vx:") and not x.startswith("ACK")]
            for x in avisos:
                print("  ", x)
            res = resumen(lineas, vx, vy, w, seg)
            print("\n".join(res))
            todo += [f"### {nombre}: {vx},{vy},{w} por {seg:g} s"] + lineas + ["### resumen"] + res
            if any(x.startswith(("FALLA", "INTERRUMPIDO", "ESTADO,DETENIDO")) for x in avisos):
                print("Se detuvo la Teensy. Presionar el pulsador para seguir (espero 60 s)...")
                if not esperarHabilitada(ser, 60):
                    break
        print("\nTermino. El robot deberia estar cerca de donde arranco, mirando hacia el mismo lado.")
    except KeyboardInterrupt:
        print("\nCortado con Ctrl+C")
    finally:
        ser.write(b"0,0,0\n")
        ser.close()
        with open(archivo, "w") as f:
            f.write("\n".join(todo) + "\n")
        print("Guardado en", archivo)


if __name__ == "__main__":
    main()
