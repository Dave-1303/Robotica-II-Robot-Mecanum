# Prueba del movimiento de lado (30 nov)
# Manda 0,+V,0 y despues 0,-V,0 unos segundos con la telemetria 3 de la Teensy (lineas L con
# ref, w y PWM de cada rueda) y guarda todo en registros/lado_<fecha>_<nombre>.txt con un resumen.
# Uso (por SSH, sin navegacion.py corriendo):
#   python3 prueba_lado.py 80 3 aire     ruedas levantadas
#   python3 prueba_lado.py 80 3 piso     en el piso
# Ctrl+C en cualquier momento: manda 0,0,0 y sale.

import glob
import os
import sys
import time

ESCALA_PWM = 0.7        # la misma de Locomocion_Final.ino: PWM en el pin = PWM interno x 0.7
W_GIRA = 1.0            # rad/s: arriba de esto la rueda se cuenta como girando
W_PARADA = 0.5          # rad/s: abajo de esto, parada (igual que W_QUIETA en la Teensy)
T_ARRANQUE_S = 0.5      # los primeros 0.5 s no cuentan para el "% girando" (todavia despega)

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


def leerL(txt):
    """L,t_ms,dt_us,[ref,w,pwm] x4,vx_est,vy_est,wz_est,t_ejec_us -> dict, o None"""
    p = txt.split(",")
    if p[0] != "L" or len(p) != 19:
        return None
    try:
        ruedas = [(float(p[3 + 3 * i]), float(p[4 + 3 * i]), int(p[5 + 3 * i])) for i in range(4)]
        return {"t": int(p[1]) / 1000.0, "ruedas": ruedas, "vx": float(p[15]), "vy": float(p[16]),
                "wz": float(p[17])}
    except ValueError:
        return None


def resumen(lineas):
    """Por rueda: PWM al despegar, PWM medio girando, % del tiempo girando y cuantas veces se paro."""
    datos = [d for d in (leerL(x) for x in lineas) if d is not None]
    if not datos:
        return ["  (no llegaron lineas L: revisar que diga TELEMETRIA,3)"]
    t0 = datos[0]["t"]
    salida = ["  rueda  PWM inicial   PWM al despegar   PWM medio girando   % girando   paradas   PWM maximo   (interno / pin)"]
    iniciales = []
    for i in range(4):
        despegue, girando, paradas, gira, maximo = None, [], 0, False, 0
        inicial = next((abs(d["ruedas"][i][2]) for d in datos if d["ruedas"][i][2] != 0), 0)
        iniciales.append(inicial)
        utiles = 0
        for d in datos:
            ref, w, pwm = d["ruedas"][i]
            maximo = max(maximo, abs(pwm))
            if abs(w) > W_GIRA:
                if despegue is None:
                    despegue = abs(pwm)
                girando.append(abs(pwm))
                gira = True
            elif abs(w) < W_PARADA and gira:
                paradas += 1
                gira = False
            if d["t"] - t0 >= T_ARRANQUE_S:
                utiles += 1
        nGirando = sum(1 for d in datos if d["t"] - t0 >= T_ARRANQUE_S and abs(d["ruedas"][i][1]) > W_GIRA)
        pct = 100 * nGirando / utiles if utiles else 0
        medio = sum(girando) / len(girando) if girando else 0

        def ambos(x):
            return f"{x:4.0f} / {x * ESCALA_PWM:3.0f}" if x else "   - /   -"
        salida.append(f"  {i + 1}      {ambos(inicial)}    {ambos(despegue)}        {ambos(medio)}          {pct:4.0f} %     {paradas:3d}     {ambos(maximo)}")
    # 30 nov: con el programa nuevo de la Teensy (FF_LADO) el PWM inicial de lado es ~250 o mas; con el viejo, ~160
    if any(iniciales):
        nuevo = min(x for x in iniciales if x) >= 230
        salida.append("  programa de la Teensy: " + ("el del 30 nov (con FF_LADO)" if nuevo else "el viejo (sin FF_LADO)"))
    tarde = [d for d in datos if d["t"] - t0 >= 1.0]
    if tarde:
        vy = 1000 * sum(d["vy"] for d in tarde) / len(tarde)
        vx = 1000 * sum(d["vx"] for d in tarde) / len(tarde)
        wz = sum(d["wz"] for d in tarde) / len(tarde) * 57.2958
        salida.append(f"  robot (despues de 1 s): vy_est {vy:.0f} mm/s, vx_est {vx:.0f} mm/s, giro {wz:.0f} grados/s")
    return salida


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
    v = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    seg = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    nombre = sys.argv[3] if len(sys.argv) > 3 else "piso"
    import serial
    puertos = sorted(glob.glob("/dev/ttyUSB*"))
    if not puertos:
        sys.exit("No aparece la IdeaBoard: revisar el cable USB")
    ser = serial.Serial(puertos[0], 115200, timeout=0.1)
    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros")
    os.makedirs(carpeta, exist_ok=True)
    archivo = os.path.join(carpeta, time.strftime("lado_%Y%m%d_%H%M%S_") + nombre + ".txt")
    todo = []
    try:
        print("Esperando a la IdeaBoard (3 s)...")
        leerLineas(ser, 3)
        enviar(ser, "0,0,0")
        leerLineas(ser, 0.5)
        enviar(ser, "VERSION?")                  # 30 nov: que programa tiene la Teensy
        version = next((x for x in leerLineas(ser, 0.7) if x.startswith("VERSION,")),
                       "sin VERSION? (programa anterior a 30nov_lado_b)")
        print("Teensy:", version)
        todo.append("### Teensy: " + version)
        for _ in range(4):                       # t pasa 0 -> 1 -> 2 -> 3 -> 0
            enviar(ser, "t")
            if "TELEMETRIA,3" in leerLineas(ser, 0.7):
                break
        else:
            sys.exit("No pude poner la telemetria en 3")
        print("Telemetria 3 (lineas L)")
        if not esperarHabilitada(ser, 1):
            print("Presionar el pulsador del robot (espero 60 s)...")
            if not esperarHabilitada(ser, 60):
                sys.exit("La Teensy no se habilito")
        input(f"Prueba '{nombre}' a {v} mm/s, {seg:g} s por lado. Enter para empezar...")
        for vy in (v, -v):
            lado = "izquierda" if vy > 0 else "derecha"
            ser.reset_input_buffer()
            pendiente = b""
            print(f"\n>> 0,{vy},0  (de lado a la {lado})")
            enviar(ser, f"0,{vy},0")
            moviendo = leerLineas(ser, seg)
            enviar(ser, "0,0,0")
            lineas = moviendo + leerLineas(ser, 1.5)
            avisos = [x for x in lineas if not x.startswith("L,")]
            for x in avisos:
                print("  ", x)
            res = resumen([x for x in moviendo if x.startswith("L,")])   # sin el frenado del final
            print("\n".join(res))
            todo += [f"### 0,{vy},0 ({lado})"] + lineas + ["### resumen"] + res
            if any(x.startswith("FALLA") or x.startswith("ESTADO,DETENIDO") for x in avisos) and vy > 0:
                print("Se detuvo la Teensy. Presionar el pulsador para seguir (espero 60 s)...")
                if not esperarHabilitada(ser, 60):
                    break
    except KeyboardInterrupt:
        print("\nCortado con Ctrl+C")
    finally:
        ser.write(b"0,0,0\n")
        ser.close()
        with open(archivo, "w") as f:
            f.write("\n".join(todo) + "\n")
        print("\nGuardado en", archivo)


if __name__ == "__main__":
    main()
