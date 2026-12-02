# 1. Quién hace qué y el ciclo principal

## Las tres placas

```
Sensores (ToF, Sharp) ──► IdeaBoard ──► matriz de distancias cada 0,72 s ──► Raspberry Pi
Cámara ──────────────────────────────────────────────────────────────────► Raspberry Pi
Raspberry Pi ──► "vx,vy,w" ──► IdeaBoard (lo pasa tal cual) ──► Teensy ──► motores
Teensy ──► velocidades medidas con los encoders ──► IdeaBoard ──► Raspberry Pi
```

| Placa | Programa | Qué hace |
|---|---|---|
| Teensy 4.1 | `Locomocion_Final.ino` | Velocidad de cada rueda con un PI; botón e IR (documento 2) |
| IdeaBoard (ESP32) | `Percepcion.ino` | Barre el ToF y los Sharp y arma la matriz de distancias (documento 3) |
| Raspberry Pi 4 | `navegacion.py`, `vision.py`, `parejas.py`, `comportamientos.py` | Cámara, máquina de estados y estima (documentos 3 a 5) |

- Los comandos son `vx`, `vy` en mm/s y `w` en grados/s (positivo = gira a la izquierda).
- Marco del robot: x hacia adelante, y hacia la izquierda.

## El ciclo principal

`main()` está en `navegacion.py`, líneas 1443–1609. Se repite cada 0,1 s (`T_CICLO`, línea 61).

`navegacion.py`, líneas 1521–1552:
```python
        while True:
            t = time.time()
            enlace.leer()
            e = None
            if enlace.matriz is not None:
                e = calcularEstimulos(enlace.matriz)
                ...
            img = cam.foto()
            mascara = vision.mascaraConos(img)
            pedazos = []
            conos = vision.buscarConos(img, mascara, pedazos)
            maq.conosVistos = conos             # 30 nov: --corregir
            pareja = maq.elegirPareja(conos)
            ...
            aruco = vision.buscarAruco(img) if buscar else None
            ...
            vx, vy, w = maq.paso(t, e, pareja, aruco, enlace.habilitada, cono, pedazo)
            cmdAnt = enlace.cmd
            enlace.mandar(vx, vy, w, t)
```

En cada ciclo:

1. Lee lo que llegó de la IdeaBoard (línea 1523): la matriz, las velocidades medidas y el estado de la Teensy.
2. Si llegó una matriz nueva, calcula los estímulos (líneas 1525–1532, documento 3). Para el frente usa la más cercana de las dos últimas matrices, porque el frente sale bien en un solo sentido del barrido.
3. Toma una foto, busca los conos y la pareja (líneas 1534–1541, documento 4). Si no hay pareja, prueba con un cono entero y un pedazo.
4. Busca el ArUco en todos los estados menos CONOS (líneas 1542–1546).
5. Si no hay pareja, busca un cono suelto o un pedazo (líneas 1548–1549).
6. La máquina de estados decide (línea 1550, documento 5) y se manda el comando (línea 1552).
7. Actualiza la estima (líneas 1554–1563).
8. Escribe el registro y guarda una foto si cambió de estado (líneas 1574–1584).
9. Espera lo que falta para completar 0,1 s (líneas 1595–1597).

## Mandar el comando

`navegacion.py`, líneas 1391–1398:
```python
    def mandar(self, vx, vy, w, t):
        if self.seco:
            vx = vy = w = 0
        cmd = (int(round(float(vx))), int(round(float(vy))), int(round(float(w))))
        if cmd != self.cmd or t - self.tCmd > 0.5:   # solo si cambia, o cada 0.5 s
            self.escribir("%d,%d,%d" % cmd)
            self.cmd = cmd
            self.tCmd = t
```

- Solo manda si el comando cambió, o cada 0,5 s, para no llenar el puerto serie.
- Al terminar (Ctrl+C, caída del SSH o un error) siempre manda `0,0,0`: `finally` en las líneas 1600–1601 y `cerrar()` en las líneas 1400–1403.

## La estima

`navegacion.py`, líneas 246–251:
```python
    def mover(self, vx, vy, w, dt):
        """vx, vy en mm/s (marco del robot), w en grados/s, dt en s."""
        a = math.radians(self.th + w * dt / 2)    # rumbo a la mitad del paso
        self.x += (vx * math.cos(a) - vy * math.sin(a)) * dt / 1000
        self.y += (vx * math.sin(a) + vy * math.cos(a)) * dt / 1000
        self.th = normalizar(self.th + w * dt)
```

- Pasa la velocidad del marco del robot al marco del inicio con la matriz de rotación y la integra: x, y en metros y th en grados.
- Usa el rumbo a la mitad del paso, que da mejor resultado cuando avanza y gira a la vez.
- Las velocidades son las **medidas** por la Teensy con los encoders (telemetría 2), no las pedidas. Si no llegan en 0,3 s, usa lo que se mandó:

`navegacion.py`, líneas 1557–1563:
```python
            if enlace.vel:
                tTelem = t
                for mvx, mvy, mw in enlace.vel:
                    maq.estima.mover(mvx, mvy, mw, dt / len(enlace.vel))
                enlace.vel = []
            elif t - tTelem > 0.3:
                maq.estima.mover(cmdAnt[0], cmdAnt[1], cmdAnt[2], dt)
```

- `aGlobal()` (líneas 253–256) hace lo contrario: pasa un punto que ve la cámara (marco del robot) a coordenadas del inicio.
- La estima sirve para recordar dónde quedaron las parejas cruzadas, ir hacia una pareja que se vio de lejos, medir cuánto se corrió de lado y seguir el mapa. **La que decide qué pareja se cruza es la cámara**, porque la estima se desvía cuando las ruedas patinan.

## El registro

- Cada corrida tiene su carpeta, `registros/nav_AAAAMMDD_HHMMSS/` (líneas 1409–1411). Ahí van el CSV, las fotos y `_terminal.txt`, una copia de todo lo que sale en la terminal (clase `Salida`, al final del archivo).
- Cada ciclo escribe una fila en el CSV (clase `Registro`, líneas 1407–1435): tiempo, estado, x, y, th, comando, frente, conos, pareja, ArUco y milisegundos del ciclo.
- En cada cambio de estado guarda una foto (máximo 60) y anota por qué cambió (`activacion`, en `cambiar()`, líneas 320–326). Eso mismo sale en la terminal.

## Si el profe pregunta

- **¿Por qué decide la Pi y no la IdeaBoard?** El enunciado (sección 3, Figura 3) pone la navegación y los hitos visuales en la Raspberry. La IdeaBoard quedó solo para la percepción.
- **¿Cada cuánto decide?** 10 veces por segundo. Cada foto se procesa en 5–8 ms.
- **¿Y si se cae el SSH?** Se corre con `nohup` o `tmux`. Si el programa se detiene igual, termina mandando `0,0,0` (señales en las líneas 1481–1483).
