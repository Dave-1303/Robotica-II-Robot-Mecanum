# 1. Sistema y ciclo principal (Raspberry Pi)

**Capítulo 1 del documento MT9005-PF-MC · Revisión 1 · 1 dic 2026**
Archivo de código: `Navegacion/navegacion.py` (md5 `99eebd01`).

> **NOTA:** Lea la sección 0.6 del [capítulo 0](0_LEEME.md) (términos de Python) antes de este capítulo.

## 1.1 Objetivo

Después de este capítulo, usted puede explicar:

- qué placa hace cada tarea;
- qué mensajes pasan por el puerto serie;
- qué hace la Raspberry Pi en cada ciclo;
- cómo la Raspberry Pi calcula la estima.

## 1.2 Términos de este capítulo

| Término | Significado en este manual |
|---|---|
| Placa | Una tarjeta con un procesador. El robot tiene tres placas: Teensy 4.1, IdeaBoard y Raspberry Pi 4. |
| Raspberry Pi (Pi) | La placa que decide. Ejecuta `navegacion.py` y tiene la cámara. |
| IdeaBoard | La placa que mide las distancias con el ToF y los Sharp. También pasa los comandos a la Teensy. |
| Teensy | La placa que mueve las cuatro ruedas. |
| Puerto serie | El enlace por cable entre dos placas. Lleva texto, un byte cada vez. La Pi lo abre a 115200 baudios (línea 1323). |
| Byte | Un carácter de texto en el puerto serie. |
| Línea | Un texto que termina con el carácter de fin de línea (`\n`). Cada mensaje es una línea. |
| Mensaje | Una línea con un formato fijo. El inicio de la línea dice el tipo de mensaje. |
| Comando | El mensaje de la Pi a la Teensy, con la forma `vx,vy,w`. Ejemplo: `150,0,0`. |
| vx | La velocidad del robot hacia adelante, en mm/s. |
| vy | La velocidad del robot hacia la izquierda, en mm/s. Negativo = hacia la derecha. |
| w | La velocidad de giro del robot, en grados/s. Positivo = gira a la izquierda. |
| Matriz de distancias (matriz) | El mensaje de la IdeaBoard con 37 distancias en cm: una cada 5°, de 0° a 180°. El valor 999 = libre. |
| Telemetría | El mensaje de la Teensy con las velocidades que miden los encoders. |
| Marco del robot | Ejes fijos al robot: x hacia adelante, y hacia la izquierda. |
| Marco del inicio | Ejes fijos al piso, en el punto donde el robot arrancó. |
| Rumbo (`th`) | El ángulo del robot en el marco del inicio, en grados. Positivo = a la izquierda. |
| Estima | La posición del robot (x, y, th) que la Pi calcula con las velocidades. |
| Ciclo | Una repetición del bucle principal de la Pi. Dura 0,1 s. |
| Estado | El modo actual de la máquina de estados. Ejemplo: CONOS. Ver el capítulo 5. |
| Estímulo | Un número de 0 a 1 que dice qué tan cerca está un obstáculo. Ver el capítulo 3. |
| Aviso | Una línea de texto sobre un evento. Ejemplo: un cambio de estado o un IR que frenó el robot. |
| Registro | El archivo CSV que la Pi escribe. Tiene una fila para cada ciclo. |
| Señal | Un mensaje del sistema operativo (Linux) al programa. Ejemplo: SIGTERM pide al programa que pare. |

## 1.3 Descripción del sistema

**Idea general.** Un robot que navega solo tiene tres trabajos al mismo tiempo: medir lo que tiene alrededor, decidir qué hacer y mover las ruedas. En este robot, cada trabajo está en una placa distinta.

La Teensy tiene el trabajo más rápido: controla las cuatro ruedas cada 50 ms. La IdeaBoard mueve los servos y mide las distancias. La Raspberry Pi es la placa más potente: procesa las fotos y decide.

El enunciado pide esta división. La percepción no puede usar el microcontrolador de la locomoción, y la navegación va en la Raspberry Pi.

Las placas no comparten memoria. Por eso se comunican con mensajes de texto por el puerto serie. La Pi manda la velocidad que quiere; la IdeaBoard y la Teensy mandan lo que midieron.

Cada placa ejecuta su propio programa:

| Placa | Programa | Tarea |
|---|---|---|
| Teensy 4.1 | `Locomocion_Final.ino` | Mueve cada rueda a la velocidad del comando. Mide cada rueda con su encoder. Lee el botón y los IR. |
| IdeaBoard (ESP32) | `Percepcion.ino` | Mueve los servos, mide con el ToF y los Sharp y manda la matriz cada 0,72 s. |
| Raspberry Pi 4 | `navegacion.py`, con `vision.py`, `parejas.py` y `comportamientos.py` | Toma las fotos, busca los conos y el ArUco, decide el estado y manda el comando. |

```
Sensores (ToF, Sharp) ──► IdeaBoard ──► matriz cada 0,72 s ──────────────► Raspberry Pi
Cámara ─────────────────────────────────────────────────────────────────► Raspberry Pi
Raspberry Pi ──► comando "vx,vy,w" ──► IdeaBoard (lo pasa igual) ──► Teensy ──► motores
Teensy ──► telemetría (velocidades medidas) ──► IdeaBoard ──► Raspberry Pi
```

- La Pi tiene un solo puerto serie: el de la IdeaBoard (`/dev/ttyUSB…`, líneas 1320–1323).
- La IdeaBoard pasa los comandos de la Pi a la Teensy. También pasa los mensajes de la Teensy a la Pi.

## 1.4 Mensajes del puerto serie

**Idea general.** Cada mensaje es una línea de texto. El texto es fácil de revisar: usted puede abrir el puerto en una terminal y leer los mensajes.

El inicio de cada línea dice el tipo de mensaje. Una línea que empieza con `MATRIZ,` trae distancias. Una línea que empieza con `vx:` trae velocidades. La Pi mira el inicio de cada línea y decide qué hacer con la línea.

En el recorrido, la Pi manda sobre todo un mensaje: el comando `vx,vy,w`. Los otros mensajes llegan a la Pi desde la IdeaBoard y la Teensy.

| Mensaje | De … a … | Ejemplo | Qué hace la Pi con el mensaje | Líneas |
|---|---|---|---|---|
| Comando | Pi → Teensy | `150,0,0` | `mandar()` escribe el comando. | 1391–1398 |
| Matriz | IdeaBoard → Pi | `MATRIZ,52310,0:999,5:999,…,180:87` | `leerMatriz()` hace un diccionario `{ángulo: cm}`. | 1292–1301 |
| Telemetría 2 | Teensy → Pi | `vx:150 vx_est:148 vy:0 vy_est:-2 w:0 w_est:1` | `leerTelemetria()` toma solo los valores `_est`. | 1304–1313 |
| Estado de la Teensy | Teensy → Pi | `ESTADO,HABILITADO` | La Pi guarda si la Teensy puede mover los motores. | 1346–1350 |
| Avisos de la Teensy | Teensy → Pi | `INTERRUMPIDO,IR` | La Pi escribe el aviso en el registro y en la terminal. | 1351–1352 |

> **NOTA:** En la telemetría, `vx:150` es el comando y `vx_est:148` es la velocidad medida. La Pi usa solo la velocidad medida.

## 1.5 Descripción del ciclo

**Idea general.** El programa de la Pi es un ciclo que se repite. En cada ciclo, el robot percibe, decide y actúa. Primero lee las distancias y la cámara. Después la máquina de estados elige las velocidades. Al final, la Pi manda el comando.

El ciclo dura 0,1 s. Es un tiempo corto para el robot: a 180 mm/s, el robot avanza 1,8 cm en un ciclo. También es un tiempo suficiente para procesar una foto, que tarda de 5 a 8 ms.

La Pi no espera a los sensores. La foto llega en cada ciclo, pero la matriz llega cada 0,72 s. Si en un ciclo no llegó una matriz, la máquina usa los últimos estímulos (líneas 479–480).

La Pi repite el ciclo cada 0,1 s (`T_CICLO`, línea 61). En cada ciclo, la Pi hace estos pasos en este orden:

1. Lee los mensajes que llegaron por el puerto serie.
2. Si llegó una matriz nueva, calcula los estímulos.
3. Toma una foto. Busca los conos y la pareja de conos.
4. Busca el ArUco. En el estado CONOS no lo busca.
5. Si no hay pareja, busca un cono suelto o un pedazo de cono.
6. Ejecuta un paso de la máquina de estados. La máquina da `vx, vy, w`.
7. Manda el comando.
8. Actualiza la estima.
9. Escribe una fila en el registro. Si el estado cambió, guarda una foto.
10. Espera el tiempo que falta para completar 0,1 s.

## 1.6 El código, bloque por bloque

### 1.6.1 Arranque: opciones y objetos

**Idea general.** Antes del ciclo, el programa prepara todo. Primero lee las opciones que usted escribió en la línea de comandos. Las opciones prenden o apagan partes del comportamiento sin cambiar el código.

Después, el programa hace un objeto para cada parte del sistema: el enlace con la IdeaBoard, la cámara, la máquina de estados y el registro. Cada objeto guarda sus propios datos. Por ejemplo, el enlace guarda el último comando y la máquina guarda el estado actual.

`main()` empieza en la línea 1443. Las líneas 1444–1462 definen las opciones de la línea de comandos. La línea 1463 lee las opciones.

Comando de la presentación:

```bash
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

| Opción | Qué hace | Línea |
|---|---|---|
| `--seguir` | El robot sigue las parejas de conos con la cámara. No usa una ruta fija. | 1445 |
| `--parejas 5` | El recorrido tiene 5 parejas. Después de la quinta, el robot busca el ArUco. | 1447 |
| `--giros der,izq,izq,der,der` | Después de cada pareja, el robot gira a ese lado para buscar la pareja siguiente. | 1451 |
| `--mapa pista` | El robot usa el mapa aproximado de la pista como guía. | 1462 |
| `--alinear` | Si el robot llega inclinado a una pareja, gira y se corre de lado hasta el eje de la pareja. | 1458 |
| `--corregir` | Con `--alinear`: antes de cruzar, la cámara confirma la pareja y el robot se corre al centro. | 1454 |
| `--centrar` | Frente al ArUco, el robot se corre de lado hasta el eje del ArUco. | 1456 |
| `--rapido` | El robot usa velocidades más altas. | 1452 |

`Navegacion/navegacion.py`, líneas 1485–1500:
```python
1485  enlace = Enlace(seco)
1486  cam = vision.Camara()
1487  maq = Maquina(seguir=args.seguir, salida=args.salida)
1488  maq.nParejas = args.parejas
1489  maq.giros = [GIROS[g] for g in giros]
1490  maq.lado = args.lado
1491  maq.usarAlinear = args.alinear
1492  maq.usarCentrar = args.centrar
1493  maq.usarCorregir = args.corregir
1494  if args.lado:
1495      print("LADO: ante un obstaculo se corre de lado si el costado esta libre (Teensy 30nov_lado_b)")
1496  if args.rapido:
1497      aplicarRapido()
1498      print(f"RAPIDO: {RAPIDO}, avanzar {V_DEAMBULAR_RAPIDO} mm/s")
1499  maq.mapa = MAPAS[args.mapa] if args.mapa else None
1500  reg = Registro()
```

| Línea | Qué hace |
|---|---|
| 1485 | Hace el enlace: abre el puerto serie de la IdeaBoard. |
| 1486 | Hace la cámara (capítulo 4). |
| 1487 | Hace la máquina de estados (capítulo 5). |
| 1488–1493 | Pasa las opciones a la máquina. |
| 1494–1495 | Con `--lado`, escribe un aviso. La presentación no usa `--lado`. |
| 1496–1498 | Con `--rapido`, cambia las velocidades. |
| 1499 | Con `--mapa`, carga el mapa. Sin `--mapa`, la máquina no tiene mapa (`None`). |
| 1500 | Hace el registro: abre el archivo CSV. |

**Las señales.** El robot no puede quedar en movimiento si el programa se detiene. El programa se puede detener de tres formas: con Ctrl+C, con `pkill` o con la caída del SSH. Las señales llevan las tres formas al mismo lugar: el bloque que manda `0,0,0`.

> **EXTRA:** Las señales de Linux no son de la clase. El programa las usa con un solo fin: mandar `0,0,0` cuando el programa termina.

`Navegacion/navegacion.py`, líneas 1439–1440, 1481–1483:
```python
1439  def parar(signum, frame):
1440      raise KeyboardInterrupt
     ...
1481      signal.signal(signal.SIGTERM, parar)                # pkill
1482      if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:
1483          signal.signal(signal.SIGHUP, parar)             # se cayo el SSH (con nohup no se usa)
```

| Línea | Qué hace |
|---|---|
| 1439–1440 | `parar()` produce el mismo error que Ctrl+C (`KeyboardInterrupt`). |
| 1481 | Si llega la señal SIGTERM (por ejemplo, de `pkill`), Python ejecuta `parar()`. |
| 1482–1483 | Si llega la señal SIGHUP (el SSH se cayó), Python ejecuta `parar()`. Con `nohup`, el programa ignora SIGHUP y sigue. |

Con las señales, el programa siempre llega al bloque `finally` (sección 1.6.8).

### 1.6.2 Preparar las placas: `iniciar()`

**Idea general.** Antes de mover el robot, la Pi revisa que las otras placas están listas. Es una lista de chequeo con tres puntos: la IdeaBoard arrancó, la IdeaBoard manda la matriz y la Teensy manda la telemetría 2.

Para cada punto, la Pi manda un mensaje y espera la respuesta. Si la respuesta no llega, la Pi manda el mensaje otra vez. Después de varios intentos sin respuesta, la Pi escribe un aviso y sigue. El robot puede funcionar, pero con menos datos.

> **NOTA:** Los mensajes que empiezan con `#` son para la IdeaBoard. La IdeaBoard pasa las otras líneas a la Teensy (capítulo 3).

`Navegacion/navegacion.py`, líneas 1370–1389:
```python
1370  def iniciar(self):
1371      print("Esperando a la IdeaBoard...")
1372      self.leer("INFO,PERCEPCION_LISTA", 3)        # al abrir el puerto se puede reiniciar
1373      self.escribir("0,0,0")
1374      for _ in range(3):                            # #matriz prende o apaga: se insiste hasta SI
1375          self.escribir("#matriz")
1376          if self.leer("INFO,MATRIZ", 1.5) == "INFO,MATRIZ,SI":
1377              print("Matriz: SI")
1378              break
1379      else:
1380          print("AVISO: la IdeaBoard no confirmo la matriz")
1381      for _ in range(4):                            # telemetria de la Teensy: 0 -> 1 -> 2 -> 3 -> 0
1382          self.escribir("t")
1383          if self.leer("TELEMETRIA,", 1.5) == "TELEMETRIA,2":
1384              print("Telemetria 2: SI (la estima usa las velocidades medidas)")
1385              break
1386      else:
1387          print("AVISO: sin telemetria 2; la estima usa los comandos")
1388      self.escribir("ESTADO?")
1389      print(self.leer("ESTADO,", 1.5))
```

| Línea | Qué hace |
|---|---|
| 1371 | Escribe en la terminal: «Esperando a la IdeaBoard...». |
| 1372 | Espera hasta 3 s el mensaje `INFO,PERCEPCION_LISTA`. Cuando la Pi abre el puerto, la IdeaBoard se puede reiniciar. |
| 1373 | Manda `0,0,0`: el robot queda quieto. |
| 1374–1378 | Manda `#matriz` hasta 3 veces. Para cuando la IdeaBoard contesta `INFO,MATRIZ,SI`. |
| 1379–1380 | Si no llegó `SI`, escribe un aviso en la terminal. |
| 1381–1385 | Manda `t` hasta 4 veces. Para cuando la Teensy contesta `TELEMETRIA,2`. |
| 1386–1387 | Si no llegó `TELEMETRIA,2`, escribe un aviso: la estima usa los comandos. |
| 1388–1389 | Pregunta el estado de la Teensy (`ESTADO?`). Escribe la respuesta en la terminal. |

- `#matriz` prende o apaga el envío de la matriz. Por eso la Pi lo manda otra vez hasta recibir `SI`.
- Cada `t` pasa la Teensy al modo de telemetría siguiente: 0 → 1 → 2 → 3 → 0. La Pi necesita el modo 2.

### 1.6.3 El bucle principal

**Idea general.** Este bloque es el corazón del programa. Tiene la misma forma en cada ciclo: primero junta los datos, después decide y al final actúa.

Los datos llegan de dos fuentes. La matriz de la IdeaBoard da los estímulos `e`: qué tan cerca están los obstáculos. La foto da los conos, la pareja y el ArUco. Si no hay pareja, la Pi busca algo más simple: un cono suelto o un pedazo de cono.

Después, todos estos datos entran a una sola función: `maq.paso()`. Esta función es la máquina de estados. Recibe lo que el robot ve y devuelve las tres velocidades `vx, vy, w`. La Pi manda esas velocidades a la Teensy.

Una variable con el valor `None` dice «no hay dato en este ciclo». Por ejemplo, `pareja = None` dice que la cámara no ve una pareja. La máquina de estados revisa cada `None` para decidir.

`Navegacion/navegacion.py`, líneas 1521–1552:
```python
1521  while True:
1522      t = time.time()
1523      enlace.leer()
1524      e = None
1525      if enlace.matriz is not None:
1526          e = calcularEstimulos(enlace.matriz)
1527          enlace.matriz = None
1528          # 27 nov: el frente sale bien solo en un sentido del barrido (una matriz si y otra no),
1529          # asi que para MIEDO se usa el mas cercano de las dos ultimas matrices
1530          dFNuevo = e.distFrente
1531          e.distFrente = min(dFNuevo, dFAnterior)
1532          dFAnterior = dFNuevo
1533
1534      img = cam.foto()
1535      mascara = vision.mascaraConos(img)
1536      pedazos = []
1537      conos = vision.buscarConos(img, mascara, pedazos)
1538      maq.conosVistos = conos             # 30 nov: --corregir
1539      pareja = maq.elegirPareja(conos)
1540      if pareja is None and maq.seguir:
1541          pareja = maq.parejaConPedazo(conos, pedazos)   # 28 nov: un cono entero y un pedazo, si el mapa coincide
1542      if maq.seguir:
1543          buscar = maq.estado != "CONOS" and not maq.enSalida()
1544      else:
1545          buscar = RUTA[maq.punto][2] == "base" or maq.estado == "ACOPLAR"   # solo en el ultimo tramo
1546      aruco = vision.buscarAruco(img) if buscar else None
1547
1548      cono = maq.conoSuelto(conos) if pareja is None else None   # 28 nov: un cono sin su pareja
1549      pedazo = maq.pedazoHaciaMapa(pedazos) if pareja is None and cono is None else None   # 28 nov
1550      vx, vy, w = maq.paso(t, e, pareja, aruco, enlace.habilitada, cono, pedazo)
1551      cmdAnt = enlace.cmd
1552      enlace.mandar(vx, vy, w, t)
```

| Línea | Qué hace |
|---|---|
| 1521 | Repite el ciclo sin fin. |
| 1522 | Guarda en `t` la hora del inicio del ciclo, en segundos. |
| 1523 | Lee el puerto serie (sección 1.6.4). |
| 1524 | `e = None`: en este ciclo no hay estímulos nuevos, salvo que llegue una matriz. |
| 1525–1527 | Si llegó una matriz, calcula los estímulos (capítulo 3). Después borra la matriz: así no la usa dos veces. |
| 1530–1532 | Para la distancia al frente, usa la menor de las dos últimas matrices. El frente sale bien en un solo sentido del barrido. |
| 1534 | Toma una foto. |
| 1535 | Hace la máscara: blanco donde el color es el naranja de los conos (capítulo 4). |
| 1536–1537 | Busca los conos en la máscara. Los conos tapados quedan en la lista `pedazos`. |
| 1538 | Guarda los conos en la máquina para `--corregir`. |
| 1539 | Elige la pareja de conos (capítulo 4). |
| 1540–1541 | Si no hay pareja, prueba con un cono entero y un pedazo. |
| 1542–1546 | Busca el ArUco en todos los estados menos CONOS. La línea 1545 es del modo con ruta fija; la presentación no la usa. |
| 1548 | Si no hay pareja, busca un cono suelto. |
| 1549 | Si no hay pareja ni cono suelto, busca un pedazo hacia el mapa. |
| 1550 | La máquina de estados ejecuta un paso y da `vx, vy, w` (capítulo 5). |
| 1551 | Guarda el comando anterior. La estima lo necesita si no llega telemetría. |
| 1552 | Manda el comando (sección 1.6.5). |

> **NOTA:** `maq.enSalida()` (línea 1543) es para la opción `--salida`. La presentación no usa `--salida`.

### 1.6.4 Leer el puerto serie: `leer()` y `procesar()`

**Idea general.** El puerto serie entrega bytes, no líneas. En un ciclo pueden llegar dos líneas y media. La otra media línea llega en el ciclo siguiente. Por eso la Pi guarda los bytes en `pendiente` y usa solo las líneas completas.

Cada línea completa pasa a `procesar()`. Esta función mira el inicio de la línea y guarda el dato en su lugar: la matriz en `self.matriz`, las velocidades en `self.vel` y los avisos en `self.avisos`. Después, el bucle principal lee esos atributos.

`leerMatriz()` y `leerTelemetria()` pasan el texto a números. Si una línea llega dañada, las dos funciones devuelven `None` y la Pi descarta la línea. Así, un error del cable no llega a la máquina de estados.

`Navegacion/navegacion.py`, líneas 1354–1368:
```python
1354  def leer(self, esperarHasta=None, segundos=0.0):
1355      """Procesa lo que llego. Con esperarHasta, lee hasta que llegue una linea que empiece asi."""
1356      fin = time.time() + segundos
1357      while True:
1358          self.pendiente += self.ser.read(self.ser.in_waiting or (1 if segundos else 0))
1359          while b"\n" in self.pendiente:
1360              linea, self.pendiente = self.pendiente.split(b"\n", 1)
1361              txt = linea.decode(errors="replace").strip()
1362              if not txt:
1363                  continue
1364              self.procesar(txt)
1365              if esperarHasta and txt.startswith(esperarHasta):
1366                  return txt
1367          if time.time() >= fin:
1368              return None
```

| Línea | Qué hace |
|---|---|
| 1356 | `fin` es la hora límite. En el bucle principal, `segundos` es 0: la Pi no espera. |
| 1358 | Lee los bytes que esperan en el puerto (`in_waiting`). Los agrega al final de `pendiente`. |
| 1359 | Repite mientras `pendiente` tiene una línea completa (un `\n`). |
| 1360 | Corta la primera línea. El resto queda en `pendiente`. |
| 1361 | Pasa los bytes a texto. Quita los espacios del inicio y del final. |
| 1362–1363 | Si la línea está vacía, pasa a la línea siguiente. |
| 1364 | Procesa la línea (tabla siguiente). |
| 1365–1366 | Solo en `iniciar()`: si la línea empieza con el texto que la Pi espera, devuelve la línea. |
| 1367–1368 | Si pasó la hora límite, sale. |

> **NOTA:** Una línea puede llegar en dos partes, en dos ciclos. `pendiente` guarda la primera parte hasta que llega el `\n`.

`Navegacion/navegacion.py`, líneas 1337–1352:
```python
1337  def procesar(self, txt):
1338      if txt.startswith("MATRIZ,"):
1339          m = leerMatriz(txt)
1340          if m:
1341              self.matriz = m
1342      elif txt.startswith("vx:"):
1343          v = leerTelemetria(txt)
1344          if v:
1345              self.vel.append(v)
1346      elif txt.startswith("ESTADO,"):
1347          habilitada = txt == "ESTADO,HABILITADO"
1348          if habilitada != self.habilitada:
1349              self.avisos.append(txt)
1350          self.habilitada = habilitada
1351      elif txt.startswith(("INTERRUMPIDO", "FALLA", "AVISO", "ERR", "ARRANQUE")):
1352          self.avisos.append(txt)
```

| Línea | Qué hace |
|---|---|
| 1338–1341 | Si la línea empieza con `MATRIZ,`, la lee. Si la matriz está completa, la guarda en `self.matriz`. |
| 1342–1345 | Si la línea empieza con `vx:`, lee la telemetría. Agrega las velocidades medidas a la lista `self.vel`. |
| 1346–1350 | Si la línea empieza con `ESTADO,`, guarda si la Teensy está habilitada. Si el estado de la Teensy cambió, guarda un aviso. |
| 1351–1352 | Si la línea es un aviso de la Teensy (`INTERRUMPIDO`, `FALLA`, `AVISO`, `ERR`, `ARRANQUE`), la guarda en `self.avisos`. |

La Pi no usa las otras líneas.

`Navegacion/navegacion.py`, líneas 1292–1301:
```python
1292  def leerMatriz(txt):
1293      """MATRIZ,t_ms,0:d,5:d,...,180:d -> {angulo: distancia en cm}"""
1294      m = {}
1295      try:
1296          for p in txt.split(",")[2:]:
1297              a, d = p.split(":")
1298              m[int(a)] = int(d)
1299      except ValueError:
1300          return None
1301      return m if len(m) == 37 else None
```

| Línea | Qué hace |
|---|---|
| 1294 | Hace un diccionario vacío. |
| 1296 | Separa la línea en las comas. Salta los dos primeros campos: `MATRIZ` y el tiempo. |
| 1297 | Separa cada campo `ángulo:distancia` en sus dos números. |
| 1298 | Guarda la distancia con el ángulo como clave. Ejemplo: `m[90] = 87`. |
| 1299–1300 | Si un campo no es un número, la función devuelve `None`. |
| 1301 | Si la matriz no tiene 37 ángulos, la función devuelve `None`. |

`Navegacion/navegacion.py`, líneas 1304–1313:
```python
1304  def leerTelemetria(txt):
1305      """vx:150 vx_est:148 vy:0 vy_est:-2 w:0 w_est:1 -> (vx, vy, w) medidos con los encoders"""
1306      d = {}
1307      try:
1308          for p in txt.split():
1309              k, v = p.split(":", 1)
1310              d[k] = float(v)
1311          return d["vx_est"], d["vy_est"], d["w_est"]
1312      except (ValueError, KeyError):
1313          return None
```

| Línea | Qué hace |
|---|---|
| 1308–1310 | Separa la línea en los espacios. Guarda cada par `nombre:valor` en un diccionario. |
| 1311 | Devuelve solo las tres velocidades medidas: `vx_est`, `vy_est` y `w_est`. |
| 1312–1313 | Si la línea está incompleta, devuelve `None`. |

### 1.6.5 Mandar el comando: `mandar()`

**Idea general.** La máquina de estados da un comando en cada ciclo, pero muchas veces el comando es igual al anterior. Por ejemplo, en CONOS el robot avanza recto varios segundos con el mismo comando.

Si la Pi manda el mismo comando diez veces por segundo, el puerto serie se llena sin necesidad. Por eso la Pi manda el comando solo si cambió. Por seguridad, lo repite cada 0,5 s.

`Navegacion/navegacion.py`, líneas 1391–1398:
```python
1391  def mandar(self, vx, vy, w, t):
1392      if self.seco:
1393          vx = vy = w = 0
1394      cmd = (int(round(float(vx))), int(round(float(vy))), int(round(float(w))))
1395      if cmd != self.cmd or t - self.tCmd > 0.5:   # solo si cambia, o cada 0.5 s
1396          self.escribir("%d,%d,%d" % cmd)
1397          self.cmd = cmd
1398          self.tCmd = t
```

| Línea | Qué hace |
|---|---|
| 1392–1393 | Con `--seco`, cambia el comando a `0,0,0`. La opción `--seco` sirve para probar sin mover los motores. |
| 1394 | Redondea los tres valores a enteros. |
| 1395 | Manda solo si el comando cambió, o si pasaron más de 0,5 s desde el último envío. |
| 1396 | Escribe `vx,vy,w` y el fin de línea. Ejemplo: `150,0,0\n`. |
| 1397–1398 | Guarda el comando y la hora del envío. |

- Si el comando no cambia, la Pi no lo manda en cada ciclo. Así, el puerto serie no se llena.
- Si el comando no cambia, la Pi lo manda otra vez cada 0,5 s. Así, si una línea se pierde, la Teensy recibe el comando después.

### 1.6.6 La estima

**Idea general.** El robot no tiene GPS. Para saber dónde está, la Pi suma los movimientos pequeños de cada ciclo desde el punto de inicio. Este método es la estima (odometría).

La estima tiene un problema. La Teensy mide la velocidad en el marco del robot, pero la posición está en el marco del inicio. Si el robot giró 90°, «adelante» del robot es «a la izquierda» del inicio. Por eso la Pi gira cada velocidad con el rumbo actual antes de sumarla.

La estima acumula error. Cada vez que una rueda patina, la posición queda un poco mal, y el error no se corrige solo. Por eso el robot usa la estima como guía, pero la cámara decide.

El código tiene dos partes. El bucle principal elige qué velocidades usar: las medidas o, sin telemetría, el comando. Después, `mover()` hace la cuenta.

`Navegacion/navegacion.py`, líneas 1554–1563:
```python
1554  # estima: velocidades medidas por la Teensy; si no llegan, lo que se mando
1555  dt = t - tAnt
1556  tAnt = t
1557  if enlace.vel:
1558      tTelem = t
1559      for mvx, mvy, mw in enlace.vel:
1560          maq.estima.mover(mvx, mvy, mw, dt / len(enlace.vel))
1561      enlace.vel = []
1562  elif t - tTelem > 0.3:
1563      maq.estima.mover(cmdAnt[0], cmdAnt[1], cmdAnt[2], dt)
```

| Línea | Qué hace |
|---|---|
| 1555–1556 | `dt` es el tiempo desde el ciclo anterior: cerca de 0,1 s. |
| 1557 | Si llegó telemetría en este ciclo… |
| 1558 | …guarda la hora de la última telemetría… |
| 1559–1560 | …mueve la estima con cada velocidad medida. Reparte `dt` entre las velocidades que llegaron. |
| 1561 | Vacía la lista de velocidades. |
| 1562–1563 | Si no llega telemetría en 0,3 s, mueve la estima con el comando anterior. |

> **NOTA:** La Teensy manda una telemetría cada 50 ms. Por eso llegan unas dos velocidades medidas en cada ciclo de 0,1 s.

`Navegacion/navegacion.py`, líneas 246–256:
```python
 246  def mover(self, vx, vy, w, dt):
 247      """vx, vy en mm/s (marco del robot), w en grados/s, dt en s."""
 248      a = math.radians(self.th + w * dt / 2)    # rumbo a la mitad del paso
 249      self.x += (vx * math.cos(a) - vy * math.sin(a)) * dt / 1000
 250      self.y += (vx * math.sin(a) + vy * math.cos(a)) * dt / 1000
 251      self.th = normalizar(self.th + w * dt)
 252
 253  def aGlobal(self, xr, yr):
 254      """De un punto en el marco del robot a coordenadas del Inicio."""
 255      a = math.radians(self.th)
 256      return self.x + xr * math.cos(a) - yr * math.sin(a), self.y + xr * math.sin(a) + yr * math.cos(a)
```

| Línea | Qué hace |
|---|---|
| 248 | `a` es el rumbo a la mitad del paso, en radianes: th + w·dt/2. |
| 249 | Suma a x el avance en x del marco del inicio. Divide entre 1000 para pasar de mm a m. |
| 250 | Suma a y el avance en y del marco del inicio. |
| 251 | Suma el giro al rumbo. `normalizar()` deja el rumbo entre −180° y 180°. |
| 253–256 | `aGlobal()` hace lo contrario: pasa un punto del marco del robot al marco del inicio. |

Las fórmulas de las líneas 248–251:

```
a  = th + w·dt/2                         rumbo a la mitad del paso
x  = x + (vx·cos a − vy·sin a)·dt/1000
y  = y + (vx·sin a + vy·cos a)·dt/1000
th = th + w·dt
```

Es la matriz de rotación: pasa la velocidad del marco del robot al marco del inicio.

```
[Δx]   [cos a   −sin a] [vx]   dt
[Δy] = [sin a    cos a] [vy] · ────
                                1000
```

Tres casos con dt = 0,1 s y w = 0:

| Caso | th | vx | vy | Δx | Δy | Qué pasa |
|---|---|---|---|---|---|---|
| A | 0° | 100 | 0 | +0,010 m | 0 | El robot avanza 1 cm en la x del inicio. |
| B | 90° | 100 | 0 | 0 | +0,010 m | El robot mira a la izquierda del inicio. Avanza en su x, pero se mueve en la y del inicio. |
| C | 0° | 0 | 100 | 0 | +0,010 m | El robot se corre de lado a la izquierda: se mueve en la y del inicio. |

Cálculo del caso B: a = 90°, cos a = 0, sin a = 1. Δx = (100·0 − 0·1)·0,1/1000 = 0. Δy = (100·1 + 0·0)·0,1/1000 = 0,010 m.

- La estima usa el rumbo a la mitad del paso. Si el robot avanza y gira a la vez, este rumbo da menos error que el rumbo del inicio del paso.
- La estima sirve para recordar dónde quedaron las parejas cruzadas, para ir a una pareja vista de lejos y para seguir el mapa.

> **PRECAUCIÓN:** No diga que la estima elige la pareja. La cámara elige la pareja. La estima tiene error cuando las ruedas patinan.

### 1.6.7 Registro, avisos y espera

**Idea general.** Después de una prueba, el equipo necesita saber qué pasó. El registro guarda una fila en cada ciclo: el estado, la estima, el comando, la distancia al frente, los conos y el ArUco.

Las fotos guardan lo que vio la cámara en cada cambio de estado. Con la foto y el aviso, el equipo puede ver por qué el robot cambió de estado.

Al final del ciclo, la Pi espera el tiempo que falta para completar 0,1 s. Así cada ciclo dura lo mismo, y los tiempos de la máquina de estados son correctos.

`Navegacion/navegacion.py`, líneas 1565–1567, 1574–1584, 1595–1597:
```python
1565  if maq.estado == "ESPERA" and t - tPregunta > 1.0:   # por si se perdio un aviso de la Teensy
1566      enlace.escribir("ESTADO?")
1567      tPregunta = t
     ...
1574  # registro, avisos y fotos
1575  cambioEstado = any(" <- " in a for a in maq.avisos)
1576  avisos = enlace.avisos + maq.avisos
1577  enlace.avisos = []
1578  maq.avisos = []
1579  ms = (time.time() - t) * 1000
1580  reg.fila(t, maq, enlace.cmd, conos, pareja, aruco, ms, " | ".join(avisos))
1581  for a in avisos:
1582      print(f"[{time.strftime('%H:%M:%S')}] {a}", flush=True)
1583  if cambioEstado:
1584      reg.foto(vision.dibujar(img, conos, pareja, aruco, f"{maq.estado} P{maq.punto + 1}", pedazos))
     ...
1595  espera = T_CICLO - (time.time() - t)
1596  if espera > 0:
1597      time.sleep(espera)
```

| Línea | Qué hace |
|---|---|
| 1565–1567 | En ESPERA, pregunta `ESTADO?` cada 1 s. Si un aviso de la Teensy se perdió, la Pi recibe el estado igual. |
| 1575 | `cambioEstado` es verdadero si un aviso tiene ` <- `. `cambiar()` escribe así cada cambio de estado (línea 326). |
| 1576–1578 | Junta los avisos de la Teensy y de la máquina. Después vacía las dos listas. |
| 1579 | `ms` es el tiempo del ciclo hasta este punto, en milisegundos. |
| 1580 | Escribe una fila en el registro. |
| 1581–1582 | Escribe cada aviso en la terminal, con la hora. |
| 1583–1584 | Si el estado cambió, guarda una foto con los conos y el ArUco dibujados. El máximo es 60 fotos (`MAX_FOTOS`, línea 215). |
| 1595 | `espera` es 0,1 s menos el tiempo que el ciclo ya usó. |
| 1596–1597 | Si sobra tiempo, espera. |

- Ejemplo de aviso de cambio de estado: `CONOS <- EXPLORAR | activacion=…`. El estado nuevo está a la izquierda.
- Cada corrida tiene su carpeta: `registros/nav_AAAAMMDD_HHMMSS/` (líneas 1409–1411). La carpeta tiene el CSV, las fotos y `_terminal.txt`. Las líneas 1414–1415 dan las columnas del CSV.
- `_terminal.txt` es una copia de todo lo que sale en la terminal, con el comando en la primera línea. La clase `Salida`, al final del archivo, hace la copia.
- Las líneas 1585–1593 escriben un resumen en la terminal cada 0,5 s.
- Las líneas 1569–1572 muestran la cámara con `--ver`. La presentación no usa `--ver`.

### 1.6.8 Al terminar

**Idea general.** La regla más importante del programa es esta: si el programa termina, el robot para. La causa no importa: Ctrl+C, `pkill`, la caída del SSH o un error del código.

Python tiene una forma para esto: el bloque `finally`. Python ejecuta `finally` siempre, aunque el bloque `try` termine con un error. Dentro de `finally`, la Pi manda `0,0,0`.

`Navegacion/navegacion.py`, líneas 1598–1603, 1400–1403:
```python
1598  except KeyboardInterrupt:
1599      pass
1600  finally:
1601      enlace.cerrar()                  # siempre 0,0,0
1602      cam.cerrar()
1603      reg.cerrar()
     ...
1400  def cerrar(self):
1401      self.escribir("0,0,0")
1402      time.sleep(0.1)
1403      self.ser.close()
```

| Línea | Qué hace |
|---|---|
| 1598–1599 | Ctrl+C, o una señal (sección 1.6.1), produce `KeyboardInterrupt`. El programa sale del bucle sin mensaje de error. |
| 1600–1601 | Python ejecuta `finally` siempre: con Ctrl+C, con una señal o con un error. `enlace.cerrar()` manda `0,0,0`. |
| 1602–1603 | Cierra la cámara y el archivo del registro. |
| 1401 | Manda `0,0,0`. |
| 1402 | Espera 0,1 s: así la línea sale completa por el puerto. |
| 1403 | Cierra el puerto serie. |

## 1.7 Procedimiento: cómo explicar el capítulo 1

1. Muestre la tabla de las tres placas (sección 1.3).
2. Diga: «La Pi decide, la IdeaBoard mide las distancias y la Teensy mueve las ruedas».
3. Abra `navegacion.py` en la línea 1521.
4. Diga: «Este bucle se repite cada 0,1 segundos. `T_CICLO` está en la línea 61».
5. Señale las líneas 1523, 1526, 1534, 1539, 1546, 1550 y 1552.
6. Para cada línea, diga el paso de la sección 1.5.
7. Abra `navegacion.py` en la línea 246 (`mover`).
8. Diga: «La estima pasa la velocidad al marco del inicio con una matriz de rotación y la integra».
9. Diga: «La estima usa las velocidades que miden los encoders de la Teensy».

> **PRECAUCIÓN:** No diga que la estima elige la pareja. La cámara elige la pareja.

10. Abra `navegacion.py` en la línea 1600.
11. Diga: «Al terminar, el programa siempre manda `0,0,0`».

## 1.8 Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué decide la Pi y no la IdeaBoard? | El enunciado pone la navegación y los hitos visuales en la Raspberry Pi (sección 3, figura 3). La IdeaBoard hace solo la percepción. |
| ¿Cada cuánto decide el robot? | Diez veces por segundo. El procesamiento de una foto tarda de 5 a 8 ms. |
| ¿Qué pasa si el SSH se cae? | Usamos `nohup` o `tmux`: el programa sigue. Si el programa para, el bloque `finally` manda `0,0,0`. |
| ¿Por qué la estima usa la telemetría y no el comando? | El comando es lo que la Pi pide. La telemetría es lo que las ruedas hacen. Si una rueda va más lenta, la telemetría lo muestra. |
| ¿Por qué el rumbo a la mitad del paso? | Si el robot avanza y gira a la vez, el rumbo cambia durante el paso. El rumbo de la mitad da menos error. |
| ¿Por qué no manda el comando en cada ciclo? | Así el puerto serie no se llena. La Pi manda el comando cuando cambia, y lo repite cada 0,5 s. |
