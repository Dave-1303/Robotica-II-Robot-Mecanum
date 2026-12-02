# 2 dic: informe en PDF de una corrida: resumen, ruta segun la estima, ruta sobre el croquis del profe y fotos.
# 2 dic: navegacion.py lo llama solo al terminar (Ctrl+C). A mano (en la PC o en la Pi):
#   python3 informe_corrida.py                                   la ultima corrida de registros/
#   python3 informe_corrida.py registros/nav_AAAAMMDD_HHMMSS     una corrida en especial
#   -> registros/nav_AAAAMMDD_HHMMSS/nav_AAAAMMDD_HHMMSS_informe.pdf
# Solo usa Pillow y numpy. El croquis (croquis_F3-03.png) es la Figura 2 del enunciado, p. 4.
import csv
import glob
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from navegacion import MAPAS   # parejas y base de los mapas (solo constantes)

ANCHO, ALTO = 1754, 1240        # A4 horizontal a 150 dpi
TXT, TXT2, REJILLA, FONDO = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
# color por estado (los mismos en el mapa, la linea de tiempo y la tabla)
COLOR = {"ESPERA": "#9e9d98", "EXPLORAR": "#2a78d6", "IR_HACIA_PAREJA": "#2a78d6", "CONOS": "#1baf7a",
         "BUSCAR": "#6250d6", "ALINEAR": "#eb6834", "CENTRAR": "#eb6834", "MIEDO": "#e87ba4",
         "ESQUIVAR": "#e87ba4", "ACOPLAR": "#eda100", "ARRIMAR": "#eda100", "LLEGO": "#008300"}
GRUPOS = [("Espera", "ESPERA"), ("Avanzar", "EXPLORAR, IR_HACIA_PAREJA"), ("Conos", "CONOS"), ("Buscar", "BUSCAR"),
          ("Acomodarse", "ALINEAR, CENTRAR"), ("Miedo", "MIEDO"), ("ArUco", "ACOPLAR, ARRIMAR"), ("Llego", "LLEGO")]
# croquis_F3-03.png: donde estan las parejas P1..P5 y el Fin (pixeles), para ajustar la ruta del mapa "pista"
CROQUIS_PX = [(660.5, 274), (328, 319.5), (171.5, 423), (347, 599.5), (446.5, 822), (410, 1012)]


def fuente(tam, negrita=False):
    nombres = ["DejaVuSans-Bold.ttf", "arialbd.ttf"] if negrita else ["DejaVuSans.ttf", "arial.ttf"]
    for n in nombres:
        for d in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts", ""):
            try:
                return ImageFont.truetype(os.path.join(d, n) if d else n, tam)
            except OSError:
                pass
    try:
        return ImageFont.load_default(tam)
    except TypeError:
        return ImageFont.load_default()


def leerCorrida(carpeta):
    nombre = os.path.basename(os.path.normpath(carpeta))
    filas = list(csv.DictReader(open(os.path.join(carpeta, nombre + ".csv"), encoding="utf-8", errors="replace")))
    terminal = os.path.join(carpeta, nombre + "_terminal.txt")
    comando = None
    if os.path.exists(terminal):
        primera = open(terminal, encoding="utf-8", errors="replace").readline().strip()
        comando = primera.replace("Comando: ", "") if primera.startswith("Comando:") else None
    fotos = sorted(glob.glob(os.path.join(carpeta, nombre + "_[0-9][0-9].jpg")))
    return nombre, filas, comando, fotos


def analizar(filas):
    t = [float(f["t"]) for f in filas]
    i0 = next((i for i, f in enumerate(filas) if "<- ESPERA" in f["aviso"]), 0)   # se apreto el boton
    iFin = next((i for i, f in enumerate(filas) if "LLEGO <-" in f["aviso"]), len(filas) - 1)
    t0 = t[i0]
    tramos = []                                   # (estado, desde, hasta) en s desde el boton
    for i in range(i0, iFin + 1):
        e = filas[i]["estado"]
        if not tramos or tramos[-1][0] != e:
            tramos.append([e, t[i] - t0, t[i] - t0])
        tramos[-1][2] = t[i] - t0 + 0.1
    porEstado = {}
    for e, a, b in tramos:
        porEstado[e] = porEstado.get(e, 0) + (b - a)
    cambios, n = [], 0                            # una foto en cada fila con cambio de estado
    for i, f in enumerate(filas):
        if " <- " in f["aviso"]:
            n += 1
            pasos = re.findall(r"(\w+) <- (\w+)", f["aviso"])
            cadena = " -> ".join([pasos[0][1]] + [p[0] for p in pasos])
            motivo = re.findall(r"activacion=([^|]*)", f["aviso"])
            cambios.append({"n": n, "t": t[i] - t0, "cadena": cadena, "motivo": motivo[-1].strip() if motivo else "",
                            "x": float(f["x"]), "y": float(f["y"])})
    xy = [(float(f["x"]), float(f["y"]), f["estado"]) for f in filas[i0:iFin + 1]]
    dist = sum(math.dist(a[:2], b[:2]) for a, b in zip(xy, xy[1:]))
    avisos = " | ".join(f["aviso"] for f in filas)
    ms = [float(f["ms"]) for f in filas[i0:iFin + 1] if f["ms"]]
    return {"t0": t0, "dur": t[iFin] - t0, "fin": filas[iFin]["estado"], "tramos": tramos, "porEstado": porEstado,
            "cambios": cambios, "xy": xy, "dist": dist, "final": xy[-1] if xy else (0, 0, ""),
            "cruces": [round(c["t"]) for c in cambios if "cruzo pareja" in c["motivo"]],
            "miedo": sum(1 for c in cambios if c["cadena"].endswith("MIEDO")),
            "alinear": sum(1 for c in cambios if c["cadena"].endswith("ALINEAR")),
            "fallas": [f"{m[0]} rueda {m[1]} ({t[i] - t0:.1f} s)" for i, f in enumerate(filas)
                       for m in re.findall(r"FALLA,([A-Z_]+),(\d)", f["aviso"])],
            "ir": avisos.count("INTERRUMPIDO,IR"),
            "tof": avisos.count("TOF_I2C"), "ms": (sum(ms) / len(ms), max(ms)) if ms else (0, 0)}


def mapaDeLaCorrida(comando, filas):
    if comando is None:                           # corridas sin _terminal.txt: si uso mapa, era el de la pista
        return "pista" if any("dice el mapa" in f["aviso"] for f in filas) else None
    m = re.search(r"--mapa\s+(\w+)", comando)
    return m.group(1) if m else None


def pagina():
    im = Image.new("RGB", (ANCHO, ALTO), FONDO)
    return im, ImageDraw.Draw(im)


def encabezado(d, nombre, titulo):
    d.text((60, 40), titulo, fill=TXT, font=fuente(40, True))
    d.text((60, 92), nombre, fill=TXT2, font=fuente(24))
    d.line((60, 130, ANCHO - 60, 130), fill=REJILLA, width=2)


def leyenda(d, x, y):
    for nombre, estados in GRUPOS:
        d.rounded_rectangle((x, y + 4, x + 34, y + 20), 4, fill=COLOR[estados.split(",")[0]])
        d.text((x + 46, y), nombre, fill=TXT, font=fuente(22, True))
        d.text((x + 46, y + 28), estados, fill=TXT2, font=fuente(17))
        y += 62
    return y


def dibujarRuta(d, xy, cambios, aPx, ancho=5, conFotos=True):
    for a, b in zip(xy, xy[1:]):
        d.line((*aPx(a[0], a[1]), *aPx(b[0], b[1])), fill=COLOR.get(b[2], TXT2), width=ancho)
    if xy:
        x, y = aPx(xy[0][0], xy[0][1])
        d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=TXT)
        x, y = aPx(xy[-1][0], xy[-1][1])
        d.rectangle((x - 12, y - 12, x + 12, y + 12), fill=COLOR["LLEGO"] if xy[-1][2] == "LLEGO" else TXT2)
    if conFotos:                                  # numero de foto donde cambio el estado (juntas las cercanas)
        grupos = []
        for c in cambios:
            if grupos and math.dist((c["x"], c["y"]), (grupos[-1][0], grupos[-1][1])) < 0.3:
                grupos[-1][3] = c["n"]
            else:
                grupos.append([c["x"], c["y"], c["n"], c["n"]])
        f = fuente(17)
        for gx, gy, a, b in grupos:
            x, y = aPx(gx, gy)
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=FONDO, outline=TXT, width=3)
            d.text((x + 10, y + 4), f"F{a:02d}" if a == b else f"F{a:02d}-{b:02d}", fill=TXT, font=f)


def paginaResumen(nombre, comando, r, n):
    im, d = pagina()
    encabezado(d, nombre, "Informe de la corrida")
    f, fn = fuente(25), fuente(25, True)
    fecha = re.match(r"nav_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)", nombre)
    filas = [("Fecha", f"{fecha.group(3)}/{fecha.group(2)}/{fecha.group(1)} {fecha.group(4)}:{fecha.group(5)}" if fecha else "-"),
             ("Resultado", r["fin"]),
             ("Tiempo (desde el boton)", f"{r['dur']:.0f} s"),
             ("Parejas cruzadas", f"{len(r['cruces'])}  (a los {', '.join(str(c) for c in r['cruces'])} s)" if r["cruces"] else "0"),
             ("Distancia (estima)", f"{r['dist']:.1f} m"),
             ("Posicion final (estima)", f"x {r['final'][0]:.2f} m, y {r['final'][1]:.2f} m"),
             ("Cambios de estado / fotos", f"{len(r['cambios'])} / {n}"),
             ("Veces en MIEDO / ALINEAR", f"{r['miedo']} / {r['alinear']}"),
             ("Fallas de la Teensy", ", ".join(r["fallas"]) if r["fallas"] else "ninguna"),
             ("Frenadas por IR", str(r["ir"])),
             ("Errores del ToF (TOF_I2C)", str(r["tof"])),
             ("Ciclo de la Pi (promedio / maximo)", f"{r['ms'][0]:.0f} ms / {r['ms'][1]:.0f} ms")]
    y = 165
    for k, v in filas:
        d.text((60, y), k, fill=TXT2, font=f)
        tam = 25                                  # letra mas chica si el valor no cabe antes de las barras
        while tam > 16 and fuente(tam, True).getlength(v) > 540:
            tam -= 1
        d.text((520, y), v, fill=TXT, font=fuente(tam, True))
        y += 42
    d.text((60, y + 10), "Comando", fill=TXT2, font=f)
    cmd = comando or "(no se guardo: corridas de antes del 1 dic no copian la terminal)"
    partes, linea = [], ""
    for p in cmd.split(" "):
        if len(linea) + len(p) > 58:
            partes.append(linea)
            linea = ""
        linea += p + " "
    partes.append(linea)
    for k, p in enumerate(partes):
        d.text((520, y + 10 + 32 * k), p.strip(), fill=TXT, font=fuente(22))
    # tiempo en cada estado (barras)
    x0, yb = 1090, 165
    d.text((x0, yb), "Tiempo en cada estado", fill=TXT, font=fuente(28, True))
    yb += 50
    total = sum(r["porEstado"].values()) or 1
    fb = fuente(22)
    for e, s in sorted(r["porEstado"].items(), key=lambda p: -p[1]):
        d.text((x0, yb), e, fill=TXT, font=fb)
        largo = int(240 * s / max(r["porEstado"].values()))
        d.rounded_rectangle((x0 + 210, yb + 4, x0 + 210 + max(largo, 4), yb + 24), 4, fill=COLOR.get(e, TXT2))
        d.text((x0 + 220 + largo, yb), f"{s:.0f} s ({100 * s / total:.0f} %)", fill=TXT2, font=fb)
        yb += 38
    # linea de tiempo
    yl = 900
    d.text((60, yl - 110), "Linea de tiempo (s desde el boton)", fill=TXT, font=fuente(28, True))
    xa, xb = 60, ANCHO - 60
    esc = (xb - xa) / max(r["dur"], 1)
    for e, a, b in r["tramos"]:
        d.rectangle((xa + a * esc, yl, xa + b * esc, yl + 60), fill=COLOR.get(e, TXT2))
    for s in range(0, int(r["dur"]) + 1, 20):
        d.line((xa + s * esc, yl + 60, xa + s * esc, yl + 72), fill=TXT2, width=2)
        d.text((xa + s * esc - 12, yl + 76), str(s), fill=TXT2, font=fuente(18))
    for c in r["cambios"]:
        if "cruzo pareja" in c["motivo"]:
            xc = xa + c["t"] * esc
            d.line((xc, yl - 12, xc, yl + 60), fill=TXT, width=3)
            d.text((xc - 14, yl - 40), "P" + re.search(r"cruzo pareja (\d)", c["motivo"]).group(1), fill=TXT, font=fuente(20, True))
    x = 60
    for nombre, estados in GRUPOS:
        d.rounded_rectangle((x, yl + 120, x + 30, yl + 136), 4, fill=COLOR[estados.split(",")[0]])
        d.text((x + 38, yl + 116), nombre, fill=TXT, font=fuente(20))
        x += 70 + int(fuente(20).getlength(nombre))
    return im


def paginaRuta(nombre, r, mapa):
    im, d = pagina()
    encabezado(d, nombre, "Ruta segun la estima del robot")
    m = MAPAS.get(mapa)
    pts = [(p[0], p[1]) for p in r["xy"]] + (list(m["parejas"]) + [m["base"]] if m and "ancla" not in m else [])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    caja = (60, 160, 1300, ALTO - 60)
    esc = min((caja[2] - caja[0]) / (max(xs) - min(xs) + 1.0), (caja[3] - caja[1]) / (max(ys) - min(ys) + 1.0))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def aPx(x, y):                                # x a la derecha, y hacia arriba
        return ((caja[0] + caja[2]) / 2 + (x - cx) * esc, (caja[1] + caja[3]) / 2 - (y - cy) * esc)
    for k in range(math.ceil(min(xs) - 0.5), math.floor(max(xs) + 0.5) + 1):
        d.line((*aPx(k, min(ys) - 0.5), *aPx(k, max(ys) + 0.5)), fill=REJILLA, width=1)
    for k in range(math.ceil(min(ys) - 0.5), math.floor(max(ys) + 0.5) + 1):
        d.line((*aPx(min(xs) - 0.5, k), *aPx(max(xs) + 0.5, k)), fill=REJILLA, width=1)
    if m and "ancla" not in m:
        for k, (px, py) in enumerate(m["parejas"]):
            x, y = aPx(px, py)
            d.ellipse((x - 14, y - 14, x + 14, y + 14), outline=TXT2, width=3)
            d.text((x - 40, y - 40), f"P{k + 1}", fill=TXT2, font=fuente(22))
        x, y = aPx(*m["base"])
        d.rectangle((x - 14, y - 14, x + 14, y + 14), outline=TXT2, width=3)
        d.text((x + 18, y + 6), "ArUco", fill=TXT2, font=fuente(22))
    dibujarRuta(d, r["xy"], r["cambios"], aPx)
    y = leyenda(d, 1370, 180)
    f = fuente(20)
    lineas = ["circulo negro: inicio", "cuadro: fin (verde si llego)", "FNN: foto del cambio", "   de estado", "rejilla: 1 m"]
    if m and "ancla" not in m:
        lineas += ["circulo gris: pareja", f"   del mapa {mapa} (guia)"]
    for linea in lineas:
        d.text((1370, y + 10), linea, fill=TXT2, font=f)
        y += 30
    return im


def paginaCroquis(nombre, r, mapa):
    ruta = os.path.join(AQUI, "croquis_F3-03.png")
    m = MAPAS.get(mapa)
    if not os.path.exists(ruta) or not m or "ancla" in m:
        return None
    # ajuste por semejanza (con reflejo: en la imagen y crece hacia abajo) de las parejas del mapa al croquis
    ze = np.array([complex(*p) for p in list(m["parejas"]) + [m["base"]]])
    zp = np.array([complex(*p) for p in CROQUIS_PX[:len(ze)]])
    A = np.vstack([np.conj(ze), np.ones_like(ze)]).T
    (a, b), *_ = np.linalg.lstsq(A, zp, rcond=None)
    error = float(np.mean(np.abs(A @ np.array([a, b]) - zp)) / abs(a))
    im, d = pagina()
    encabezado(d, nombre, "Ruta sobre el croquis del enunciado")
    cro = Image.open(ruta).convert("RGB")
    k = (ALTO - 190) / cro.height
    cro = cro.resize((int(cro.width * k), int(cro.height * k)))
    ox, oy = 60, 160
    im.paste(cro, (ox, oy))

    def aPx(x, y):
        z = a * complex(x, -y) + b
        return ox + z.real * k, oy + z.imag * k
    for j, (px, py) in enumerate(m["parejas"]):   # 2 dic: donde estan las parejas segun el mapa
        x, y = aPx(px, py)
        d.ellipse((x - 19, y - 19, x + 19, y + 19), outline=TXT2, width=5)
        caja = d.textbbox((x + 20, y - 44), f"P{j + 1}", font=fuente(24, True))
        d.rectangle((caja[0] - 3, caja[1] - 2, caja[2] + 3, caja[3] + 2), fill=FONDO)
        d.text((x + 20, y - 44), f"P{j + 1}", fill=TXT, font=fuente(24, True))
    x, y = aPx(*m["base"])
    d.rectangle((x - 16, y - 16, x + 16, y + 16), outline=TXT2, width=5)
    dibujarRuta(d, r["xy"], r["cambios"], aPx, ancho=4)
    x0 = ox + cro.width + 50
    y = leyenda(d, x0, 180)
    f = fuente(20)
    for linea in ("El croquis no esta a escala.", "La ruta se ajusto con las 5 parejas y la", f"base del mapa {mapa} (escala, giro y",
                  "traslacion): error medio de",
                  f"{error:.2f} m entre el mapa y el croquis.", "", "circulo negro: inicio", "cuadro: fin (verde si llego)",
                  "FNN: foto de ese cambio de estado", "", f"circulo gris: pareja segun el mapa {mapa}",
                  "(medida con la estima en corridas", "anteriores); cuadro gris: ArUco", "puntos naranja: conos del croquis"):
        d.text((x0, y + 10), linea, fill=TXT2, font=f)
        y += 30
    return im


def paginasFotos(nombre, r, fotos):
    paginas = []
    por = {c["n"]: c for c in r["cambios"]}
    for i in range(0, len(fotos), 6):
        im, d = pagina()
        encabezado(d, nombre, f"Fotos de los cambios de estado ({i + 1}-{min(i + 6, len(fotos))} de {len(fotos)})")
        for k, ruta in enumerate(fotos[i:i + 6]):
            n = i + k + 1
            x, y = 60 + (k % 3) * 555, 160 + (k // 3) * 535
            foto = Image.open(ruta).convert("RGB").resize((530, 398))
            im.paste(foto, (x, y))
            c = por.get(n)
            titulo = f"F{n:02d}" + (f"   {c['t']:.1f} s   {c['cadena']}" if c else "")
            tam = 19
            while tam > 12 and fuente(tam, True).getlength(titulo) > 530:
                tam -= 1
            d.text((x, y + 404), titulo, fill=TXT, font=fuente(tam, True))
            if c:
                motivo, lineas = c["motivo"], []
                while motivo and len(lineas) < 3:
                    corte = motivo[:62].rfind(" ") if len(motivo) > 62 else len(motivo)
                    lineas.append(motivo[:corte if corte > 0 else 62])
                    motivo = motivo[len(lineas[-1]):].strip()
                for j, linea in enumerate(lineas):
                    d.text((x, y + 432 + 25 * j), linea, fill=TXT2, font=fuente(18))
        paginas.append(im)
    return paginas


def generar(carpeta):
    nombre, filas, comando, fotos = leerCorrida(carpeta)
    if len(filas) < 2:
        print("Informe: la corrida no tiene filas en el CSV")
        return
    r = analizar(filas)
    mapa = mapaDeLaCorrida(comando, filas)
    paginas = [paginaResumen(nombre, comando, r, len(fotos)), paginaRuta(nombre, r, mapa)]
    cro = paginaCroquis(nombre, r, mapa)
    if cro is not None:
        paginas.append(cro)
    paginas += paginasFotos(nombre, r, fotos)
    salida = os.path.join(carpeta, nombre + "_informe.pdf")
    paginas[0].save(salida, save_all=True, append_images=paginas[1:], resolution=150)
    print(f"Informe: {salida} ({len(paginas)} paginas)")


def alTerminar():
    """2 dic: lo llama navegacion.py al salir. La carpeta es la de la copia de la terminal (clase Salida)."""
    f = getattr(sys.stdout, "f", None)
    if f is None:                                 # no se llego a abrir el registro (ej.: no aparecio la IdeaBoard)
        return
    print("Armando el informe en PDF (Ctrl+C para saltarlo)...")
    generar(os.path.dirname(f.name))


def main():
    if len(sys.argv) > 1:
        carpeta = sys.argv[1]
    else:                                         # sin carpeta: la ultima corrida
        carpetas = [c for c in sorted(glob.glob(os.path.join(AQUI, "registros", "nav_*"))) if os.path.isdir(c)]
        if not carpetas:
            sys.exit("No hay corridas en registros/. Uso: python3 informe_corrida.py registros/nav_AAAAMMDD_HHMMSS")
        carpeta = carpetas[-1]
    generar(carpeta)


if __name__ == "__main__":
    main()
