# 5. La máquina de estados

Archivo: `Navegacion/navegacion.py`, clase `Maquina` (líneas 260–1288).

## En corto

- En cada ciclo, `main()` llama a `maq.paso()` con lo que se vio (matriz, pareja, ArUco, cono suelto, pedazo) y recibe `(vx, vy, w)`.
- Con `--seguir`: va a la pareja más cercana que no ha cruzado, la cruza y gira buscando la siguiente. Después de la última, busca el ArUco y se estaciona frente a él.
- Cada cambio de estado deja escrito el motivo («activación») en la terminal y en el registro (`cambiar()`, líneas 320–326).

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> EXPLORAR: botón y matriz lista
    EXPLORAR --> CONOS: pareja a 4,5 m o menos
    EXPLORAR --> IR_HACIA_PAREJA: pareja lejana, cono suelto o pedazo
    EXPLORAR --> BUSCAR: 3 s sin ver nada
    IR_HACIA_PAREJA --> CONOS: confirma la pareja
    IR_HACIA_PAREJA --> BUSCAR: llegó a su zona o dejó de acercarse
    BUSCAR --> CONOS: ve una pareja
    BUSCAR --> IR_HACIA_PAREJA: pareja lejana, cono suelto o pedazo
    BUSCAR --> EXPLORAR: 360° sin ver nada
    CONOS --> ALINEAR: llega muy inclinado (--alinear)
    ALINEAR --> CONOS: alineado y confirmado con la cámara
    CONOS --> BUSCAR: cruzó la pareja
    CONOS --> IR_HACIA_PAREJA: la perdió de lejos
    EXPLORAR --> MIEDO: obstáculo a menos de 50 cm
    IR_HACIA_PAREJA --> MIEDO: obstáculo a menos de 50 cm
    CONOS --> MIEDO: obstáculo antes de la pareja
    MIEDO --> EXPLORAR: frente libre
    BUSCAR --> ACOPLAR: ArUco a menos de 4 m y ninguna pareja pendiente
    ACOPLAR --> MIEDO: obstáculo antes de la pared
    ACOPLAR --> CENTRAR: alineado a 0,65 m (--centrar)
    CENTRAR --> ARRIMAR: en el eje del ArUco
    ARRIMAR --> LLEGO: lo frenan los IR o recorrió 0,45 m
```

## `paso()`: lo que se revisa primero

`navegacion.py`, líneas 481–506:
```python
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
        ...
        if self.estado == "CENTRAR":            # 30 nov: --centrar
            return self.centrar(t, aruco, eNuevo)
        if self.estado == "ARRIMAR":            # 28 nov: igual en los dos modos
            return self.arrimar(t, aruco)
        if self.seguir:
            return self.pasoSeguir(t, eNuevo, pareja, aruco, cono, pedazo)
```

- Si la Teensy se detiene (botón, IR o falla), cualquier estado pasa a ESPERA. Si iba hacia una pareja, la recuerda y al volver a habilitarla sigue donde iba.
- En ARRIMAR, que lo frenen los IR significa que llegó a la pared: LLEGO.
- `pasoSeguir()` (líneas 1126–1288) tiene tres partes: filtra la pareja vista (líneas 1133–1163), revisa las transiciones (líneas 1165–1257) y calcula la velocidad del estado (líneas 1259–1288).

## Los estados y dónde está cada uno

| Estado | Qué hace | Código |
|---|---|---|
| ESPERA | Quieto hasta el botón de la Teensy y la primera matriz. | `paso()`, líneas 493–500 |
| EXPLORAR | DEAMBULAR más el rumbo hacia la siguiente pareja del mapa. | `avanzar()`, 582–588; transiciones, 1174–1199 |
| IR_HACIA_PAREJA | Igual, pero hacia una pareja recordada, un cono suelto o un pedazo. | 1183–1193 y 1260–1261 |
| BUSCAR | Gira 30°, mira quieto 0,4 s y repite. | `buscarATramos()`, 1017–1034; transiciones, 1200–1212 |
| CONOS | Va al centro de la pareja y sigue 35 cm más. | transiciones, 1217–1244; velocidad, 1278–1285 |
| ALINEAR | Gira de frente a la pareja y se corre de lado hasta su eje. | `alinear()`, 766–831; `verificarConCamara()`, 869–897 |
| MIEDO | Gira en su sitio (Tarea 8, documento 3). | `esquivarOMiedo()`, 346–355; `revisarSalidaMiedo()`, 387–402 |
| ACOPLAR | Centra el ArUco en la imagen y se acerca hasta 0,65 m. | `acoplar()`, 590–620; transiciones, 1245–1257 |
| CENTRAR | Con la asimetría del ArUco ve si está corrido y se corre al eje. | `centrar()`, 1060–1106 |
| ARRIMAR | Avanza derecho hasta la pared. | `arrimar()`, 622–629 |
| LLEGO | Quieto. | líneas 483–485 y 626 |

Existe también ESQUIVAR (correrse de lado ante un obstáculo, con `--lado`), pero no se usa en la presentación.

## EXPLORAR e IR_HACIA_PAREJA

`navegacion.py`, líneas 582–588:
```python
    def avanzar(self, t, objetivo):
        vx, w = deambular(self.e)
        if objetivo is not None and t - self.tSalidaMiedo >= T_SIN_DESTINO_S:
            err = self.errorRumbo(*objetivo)
            w += limitar(K_RUMBO * err, W_DESTINO_MAX)
            vx *= max(0.0, math.cos(math.radians(err)))
        return vx, 0, limitar(w, W_MAX)
```

- DEAMBULAR (documento 3) más un control proporcional del rumbo hacia el objetivo: 1 °/s por cada grado de error, máximo 40 °/s (líneas 85–86).
- Multiplicar vx por cos(error) hace que, si el objetivo está muy de lado, primero gire y después avance.
- Al salir de MIEDO avanza 2 s sin objetivo, como en la Tarea 8 (`T_SIN_DESTINO_S`, línea 121).
- El objetivo de EXPLORAR es la siguiente pareja del mapa (líneas 1262–1268); el de IR_HACIA_PAREJA, la pareja recordada (`self.otra`).

Las transiciones van en orden de prioridad:

`navegacion.py`, líneas 1174–1199:
```python
        elif self.estado in ("EXPLORAR", "IR_HACIA_PAREJA"):
            if eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S:
                self.esquivarOMiedo(t, eNuevo, f"frente a {eNuevo.distFrente:.0f} cm")
            elif pareja is not None:
                self.entrarConos(t, pareja)
            elif aruco is not None and not self.parejaAntesDelAruco(aruco):   # 30 nov: primero la pareja que falta
                self.entrarAcoplar(t, aruco)
            ...
            elif self.otra is not None:
                self.cambiar("IR_HACIA_PAREJA", t, f"pareja recordada a {self.distA(self.otra):.2f} m")
            elif cono is not None:                      # 28 nov: un cono solo: acercarse a verlo
                self.irHaciaCono(t, cono)
            elif pedazo is not None:                    # 28 nov: solo un pedazo, hacia donde dice el mapa
                self.irHaciaPedazo(t, pedazo)
            elif tEst >= T_AVANZAR_S:
                self.entrarBuscar(t, f"{tEst:.1f} s sin ver una pareja ni un ArUco dentro del alcance")
```

1. Obstáculo al frente a menos de 50 cm → MIEDO.
2. Pareja a 4,5 m o menos → CONOS. Una pareja más lejos solo se recuerda (líneas 1158–1163).
3. ArUco a menos de 4 m → ACOPLAR, salvo que falte cruzar una pareja que está más cerca (`parejaAntesDelAruco()`, líneas 1119–1124).
4. En IR_HACIA_PAREJA: si llega a la zona de la pareja sin verla, o lleva 8 s sin acercarse → BUSCAR (líneas 1183–1191).
5. Cono suelto → se acerca hasta 0,6 m antes de él para ver el otro (`irHaciaCono()`, líneas 966–973).
6. Pedazo hacia donde dice el mapa → avanza 1 m hacia él (`irHaciaPedazo()`, líneas 1008–1015).
7. 3 s sin ver nada → BUSCAR.

## BUSCAR

`navegacion.py`, líneas 1025–1034:
```python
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
```

- Gira 30° (medidos con la estima), se detiene 0,4 s a mirar y repite. Girando sin parar, la foto sale movida y casi no arma parejas.
- El lado del giro lo da `--giros` (uno por pareja cruzada); si no hay, el lado de la pareja recordada o el del mapa (`entrarBuscar()`, líneas 929–940).
- Sale con una pareja → CONOS, con el ArUco → ACOPLAR, con una pareja lejana → IR_HACIA_PAREJA, o tras 360° sin nada → EXPLORAR (líneas 1200–1212).

## CONOS

`navegacion.py`, líneas 1281–1285:
```python
            err = pareja["ang"] if pareja is not None else self.errorRumbo(*self.objetivoCruce)
            v = V_CONOS if self.dPareja > 1.0 else V_CONOS_CERCA
            if t - self.tSalidaLado < T_PASAR_LADO_S:  # 30 nov: recien se corrio de lado: pasar la caja derecho
                return v, 0, 0
            return v * max(0.0, math.cos(math.radians(err))), 0, limitar(K_CONOS * err, W_DESTINO_MAX)
```

- Control proporcional: w = 1,5 × el ángulo de la pareja en la imagen, máximo 40 °/s (línea 130). Va a 150 mm/s y a 100 mm/s con la pareja a menos de 1 m (líneas 128–129; con `--rapido`, 180 y 130).
- De cerca (~0,7 m) los conos se salen de la imagen. Ahí sigue por estima hacia el punto de cruce.

`navegacion.py`, líneas 463–475:
```python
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
```

- El punto de cruce está 35 cm después del centro de la pareja (`PASAR_M`, línea 131), para que al girar los conos ya queden atrás.
- `cruzo()` usa un producto punto: si el robot ya pasó ese punto en la dirección del cruce, la pareja está cruzada. `marcarCruzada()` (líneas 910–921) guarda su centro y pasa a BUSCAR.
- Si pierde la pareja 2 s estando a más de 1 m → IR_HACIA_PAREJA (líneas 1232–1237).
- Un obstáculo solo lo asusta si está al menos 30 cm antes de la pareja (líneas 1228–1231), porque los conos también salen en la matriz.

## ALINEAR (`--alinear` y `--corregir`)

`navegacion.py`, líneas 1224–1227:
```python
            if (self.usarAlinear and not self.alineada and pareja is not None and not self.conPedazo
                    and pareja["d"] <= D_ALINEAR_M and abs(self.ejePareja(pareja)) > ANG_ALINEAR
                    and not self.enSalida()):
                self.entrarAlinear(t, pareja)          # 30 nov: llega muy inclinado: primero alinearse
```

Entra con la pareja a 1,3 m o menos y más de 15° entre el frente del robot y la perpendicular a la línea de los conos (líneas 97–98). Una vez por pareja. Tiene fases:

1. **Mirar** (líneas 773–790): quieto 0,8 s, promedia el centro y el eje de la pareja, solo con vistas de los dos conos enteros.
2. **Girar** (líneas 815–822): gira hasta quedar perpendicular a la línea de los conos (±3°).
3. **De lado** (líneas 823–831): se corre de lado hasta el eje; la estima mide cuánto se corrió (`ladoEje()`, líneas 750–753).
4. **Verificar con la cámara** (`--corregir`, líneas 869–897): quieto 0,5 s mira los conos. Con los dos, el centro es su punto medio; con uno solo, el centro está a media separación de él: la que midió al alinearse, 25 cm con conos a 50 cm (`centroVisto()`, líneas 841–867). Si está a más de 3 cm, se corre y vuelve a mirar, como mucho 2 veces.
5. **Salir** (`salirAlinear()`, líneas 899–908): vuelve a CONOS con el punto de cruce sobre el eje y cruza derecho.

`navegacion.py`, líneas 823–831:
```python
        e = self.ladoEje()
        if e * self.signoLado <= TOL_LADO_ALINEAR_M:     # 30 nov: hasta llegar al eje o pasarlo un poco
            return self.terminarAlinear(t, f"alineada: de frente a la pareja, a {e * 100:+.0f} cm del eje")
        sentido = -self.signoLado               # +1 = correrse a la izquierda
        self.ultimoSentido = sentido
        if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
            return self.salirAlinear(t, f"costado ocupado: cruza a {e * 100:+.0f} cm del eje")
        w = limitar(K_AR_W * normalizar(self.ejeAlinear - self.estima.th), W_AR_MAX)   # mantener el rumbo
        return 0, sentido * SIGNO_VY * V_LADO, w
```

- Aquí se aprovecha el mecanum: se mueve de lado (`vy` = 100 mm/s, línea 89) sin girar, y `w` solo mantiene el rumbo.
- Si a menos de 0,8 m hay algo que no es un cono, no se corre de lado, porque de lado no ve los costados: va a un punto del eje avanzando y girando (`cajaCerca()`, líneas 755–764; fase «ir», líneas 791–814).

**Arreglo del 1 dic:** mientras gira, la cámara suele ver «un cono entero y un pedazo», y esa vista corría el centro ~17 cm. Ahora esa vista no cambia el centro; una vista de los dos conos enteros sí lo actualiza:

`navegacion.py`, líneas 1135–1146:
```python
            if self.estado in ("CONOS", "ALINEAR"):
                if math.hypot(g[0] - self.centro[0], g[1] - self.centro[1]) < TOL_MISMA_M:
                    ...
                    if self.estado == "CONOS" and (self.cruceAlineado or
                                                  (pareja.get("conPedazo") and pareja["d"] < D_COMPROMISO_M)):
                        self.tVisto = t
                        self.dPareja = min(self.dPareja, pareja["d"])
                        pareja = None
                    elif not (self.estado == "ALINEAR" and pareja.get("conPedazo")):
                        # 1 dic: en ALINEAR, cono y pedazo (girando) daba el centro ~17 cm corrido: no se usa
                        self.centro = g                 # la misma: se actualiza
```

## ACOPLAR

`navegacion.py`, líneas 599–610:
```python
        self.thAruco = self.estima.th + aruco["ang"]
        self.puntoAruco = self.estima.aGlobal(*posicion(aruco["d"], aruco["ang"]))
        errD = aruco["d"] - D_ACOPLE_M
        vx = max(-V_AR_MAX / 2, min(V_AR_MAX, K_AR_VX * errD))
        if abs(aruco["ang"]) > ANG_GIRAR_ARUCO:
            vx = 0.0                            # 28 nov: muy de lado: primero gira (avanzando no giraba)
        w = limitar(K_AR_W * aruco["ang"], W_AR_MAX)            # centrarlo en la imagen
        ...
        alineado = abs(errD) < TOL_D_M and abs(aruco["ang"]) < TOL_ANG and abs(aruco["asim"]) < TOL_ASIM
        self.nAlineado = self.nAlineado + 1 if alineado else 0
```

- Dos controles proporcionales: vx = 300 × (d − 0,65), máximo 100 mm/s (150 con `--rapido`), y w = 1 × el ángulo del ArUco, máximo 20 °/s (líneas 146–150).
- Se detiene a 0,65 m porque más cerca el ArUco se sale por arriba de la imagen.
- Alineado 5 ciclos seguidos (±3 cm y ±3°, líneas 155–156) → CENTRAR (o ARRIMAR sin `--centrar`).
- Si no lo ve en una o dos fotos (hasta 0,3 s), sigue con el último comando; si lo pierde más, gira hacia donde lo vio y espera (líneas 591–598). A los 4 s sin verlo vuelve a avanzar (líneas 1256–1257).

## CENTRAR (`--centrar`)

`navegacion.py`, líneas 1077–1085:
```python
            asim = sum(v[0] for v in self.vistasCentrar) / n
            d = sum(v[1] for v in self.vistasCentrar) / n
            ang = sum(v[2] for v in self.vistasCentrar) / n
            s = max(-0.7, min(0.7, (asim - ASIM_CERO) * d / K_ASIM_M))
            beta = math.degrees(math.asin(s))
            self.ejePared = normalizar(self.estima.th + beta)
            a = math.radians(self.estima.th + ang)
            self.arucoGlobal = (self.estima.x + (d + X_CAM_M) * math.cos(a), self.estima.y + (d + X_CAM_M) * math.sin(a))
            e = self.ladoDe(self.arucoGlobal, self.ejePared)
```

- Quieto 0,8 s, promedia la asimetría, la distancia y el ángulo del ArUco.
- La asimetría dice el ángulo entre el frente del robot y la perpendicular a la pared (en el código, `beta`). Se midió que asim − (−0,0013) ≈ 0,064 · sen(ángulo) / d (líneas 110–111), y de ahí se despeja el ángulo.
- Con ese ángulo y con dónde está el ArUco, calcula cuánto está corrido del eje (`e`). Si son más de 5 cm, gira de frente a la pared y se corre de lado hasta el eje, ±3 cm (líneas 1094–1106). Después, ARRIMAR.
- No se corre de lado si hay algo cerca que no sea la pared (líneas 1088–1090): a la derecha del ArUco del F3-03 hay una cerca.

## ARRIMAR y LLEGO

`navegacion.py`, líneas 622–629:
```python
    def arrimar(self, t, aruco):
        """28 nov: derecho hasta la pared. Si los IR no lo frenan antes, para al recorrer D_ARRIMAR_M."""
        recorrido = self.distA(self.inicioArrimar)
        if recorrido >= D_ARRIMAR_M:
            self.cambiar("LLEGO", t, f"parqueado por estima ({recorrido:.2f} m despues de alinearse)")
            return 0, 0, 0
        w = limitar(K_AR_W * aruco["ang"], W_AR_MAX) if aruco is not None else 0   # centrado mientras lo vea
        return V_ARRIMAR, 0, w
```

- Avanza a 100 mm/s manteniendo el ArUco centrado mientras lo ve. Para cuando lo frenan los IR de la Teensy (líneas 483–485) o al recorrer 0,45 m.

## El mapa (`--mapa`)

- Las posiciones de las parejas y del ArUco medidas el 30 nov están en `MAPAS` (líneas 181–186). `objetivoMapa()` (líneas 717–722) da la siguiente.
- **Es solo una guía:** dice hacia dónde explorar y hacia qué lado buscar, y si un pedazo o una pareja lejana sirven. No corrige la estima; la que decide qué pareja se cruza es la cámara.
- **Lluvia** (`enMarco()`, líneas 724–735): antes de la pareja 2 no hay mapa. Al cruzarla, el mapa se pone donde de verdad la cruzó, girado 180° (opción A) o 90° (opción B): una rotación más una traslación.

## `--rapido`

`RAPIDO` (línea 220) y `aplicarRapido()` (líneas 224–226) suben las velocidades: CONOS 180 mm/s, ACOPLAR 150 mm/s, BUSCAR 60 °/s, de lado 120 mm/s y DEAMBULAR 180 mm/s. 180 mm/s es el límite de la Teensy (6 rad/s por rueda).

## Si el profe pregunta

- **¿Cómo sabe que cruzó una pareja?** Por estima: pasó el punto que está 35 cm después del centro (`cruzo()`).
- **¿Cómo no vuelve a cruzar la misma?** Guarda el centro de cada pareja cruzada; los conos a menos de 0,8 m de esos centros no cuentan.
- **¿Qué hace si no ve nada?** EXPLORAR 3 s, BUSCAR una vuelta completa y vuelve a EXPLORAR hacia donde dice el mapa.
- **¿Para qué ALINEAR?** En la puerta del F3-03 el robot llega con 45–55° de inclinación y, sin alinearse, tocaba los conos.
- **¿Y si alguien lo para con el botón?** Pasa a ESPERA; al apretarlo otra vez sigue con la pareja que iba siguiendo (líneas 486–487).
