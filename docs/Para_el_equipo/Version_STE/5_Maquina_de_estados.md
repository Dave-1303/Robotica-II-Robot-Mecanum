# 5. La máquina de estados

**Capítulo 5 del documento MT9005-PF-MC · Revisión 1 · 1 dic 2026**
Archivo de código: `Navegacion/navegacion.py` (md5 `75e5f5e7`), clase `Maquina` (líneas 260–1288).

> **NOTA:** Lea los capítulos 1, 3 y 4 antes de este capítulo. La máquina de estados usa la estima (capítulo 1), los estímulos y MIEDO (capítulo 3) y la pareja y el ArUco (capítulo 4).

## 5.1 Objetivo

Después de este capítulo, usted puede explicar:

- qué estados tiene el robot y cuándo cambia de un estado a otro;
- cómo el robot va a una pareja, la cruza y busca la siguiente;
- cómo el robot se alinea con una pareja (ALINEAR);
- cómo el robot llega al ArUco y se estaciona (ACOPLAR, CENTRAR, ARRIMAR).

## 5.2 Términos de este capítulo

| Término | Significado en este manual |
|---|---|
| Máquina de estados | Un programa que siempre está en un solo estado. Cada estado tiene su propia acción y sus propias reglas para cambiar. |
| Transición | Un cambio de un estado a otro. Una condición la activa. |
| Activación | El motivo de una transición, en texto. La Pi lo escribe en la terminal y en el registro. |
| Acción | El comando `vx, vy, w` que el estado da en un ciclo. |
| `tEst` | El tiempo desde que el robot entró al estado actual. |
| Pareja actual (`centro`) | El centro de la pareja que el robot va a cruzar, en el marco del inicio. |
| Pareja recordada (`otra`) | Un punto en el marco del inicio donde el robot vio otra pareja, un cono suelto o un pedazo. |
| Parejas cruzadas (`cruzadas`) | La lista de los centros de las parejas que el robot ya cruzó. |
| Punto de cruce (`objetivoCruce`) | Un punto 35 cm después del centro de la pareja. El robot cruza la pareja cuando pasa ese punto. |
| Objetivo | Un punto hacia el cual el robot avanza. |
| Error de rumbo | El ángulo que el robot tiene que girar para mirar al objetivo. Positivo = a la izquierda. |
| Control proporcional | Un control con una sola ganancia: la salida es K por el error. Ejemplo: w = 1,5 · ángulo. |
| Eje de la pareja | La recta que pasa por el centro de la pareja, perpendicular a la línea entre los conos. |
| Fase | Una parte de un estado largo. Ejemplo: ALINEAR tiene las fases mirar, girar, lado, verificar y corregir. |
| Mapa | Las posiciones aproximadas de las parejas y del ArUco (`--mapa pista`). Solo es una guía. |
| Cono suelto | Un cono entero sin su pareja en la foto. |

## 5.3 Descripción general

**Idea general.** La máquina de estados decide qué hace el robot en cada ciclo. Con `--seguir`, el robot no sigue una ruta fija: sigue lo que ve la cámara. El recorrido tiene esta forma:

1. El robot espera el botón (ESPERA).
2. Avanza y busca una pareja (EXPLORAR).
3. Cuando ve una pareja, va al centro y la cruza (CONOS). Si llega inclinado, primero se alinea (ALINEAR).
4. Después de cruzar, gira a tramos para buscar la pareja siguiente (BUSCAR).
5. Repite los pasos 3 y 4 con las cinco parejas.
6. Después de la quinta pareja, busca el ArUco y se acerca (ACOPLAR).
7. Se corre de lado hasta el eje del ArUco (CENTRAR) y avanza hasta la pared (ARRIMAR).
8. Se detiene (LLEGO).

En cualquier momento, un obstáculo a menos de 50 cm lleva al robot a MIEDO. Si la Teensy se detiene (botón, IR o falla), el robot pasa a ESPERA.

Cada estado tiene dos partes en el código. Las **transiciones** revisan si el robot cambia de estado. La **acción** da el comando `vx, vy, w`. En cada ciclo, la Pi primero revisa las transiciones y después ejecuta la acción del estado.

Las transiciones de un estado están en un orden de prioridad (`if` / `elif`). La primera condición verdadera gana. Por ejemplo, en EXPLORAR, un obstáculo gana a una pareja: primero el robot no choca.

La cámara decide qué pareja se cruza. La estima y el mapa solo son guías: recuerdan dónde quedaron las parejas cruzadas y hacia dónde buscar.

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> EXPLORAR: botón y matriz lista
    EXPLORAR --> CONOS: pareja a 4,5 m o menos
    EXPLORAR --> IR_HACIA_PAREJA: pareja recordada, cono suelto o pedazo
    EXPLORAR --> BUSCAR: 3 s sin ver nada
    IR_HACIA_PAREJA --> CONOS: ve la pareja
    IR_HACIA_PAREJA --> BUSCAR: llegó a la zona o 8 s sin acercarse
    BUSCAR --> CONOS: ve una pareja
    BUSCAR --> IR_HACIA_PAREJA: pareja lejana, cono suelto o pedazo
    BUSCAR --> EXPLORAR: 360° sin ver nada
    CONOS --> ALINEAR: llega inclinado (--alinear)
    ALINEAR --> CONOS: alineado
    CONOS --> BUSCAR: cruzó la pareja
    CONOS --> IR_HACIA_PAREJA: perdió la pareja de lejos
    EXPLORAR --> MIEDO: obstáculo a menos de 50 cm
    IR_HACIA_PAREJA --> MIEDO: obstáculo a menos de 50 cm
    CONOS --> MIEDO: obstáculo antes de la pareja
    MIEDO --> EXPLORAR: frente libre
    MIEDO --> IR_HACIA_PAREJA: frente libre y pareja recordada
    BUSCAR --> ACOPLAR: ArUco a menos de 4 m
    EXPLORAR --> ACOPLAR: ArUco a menos de 4 m
    ACOPLAR --> MIEDO: obstáculo antes de la pared
    ACOPLAR --> CENTRAR: alineado a 0,65 m (--centrar)
    CENTRAR --> ARRIMAR: en el eje del ArUco
    ARRIMAR --> LLEGO: los IR lo frenan o recorrió 0,45 m
```

| Estado | Qué hace el robot | Acción en el código |
|---|---|---|
| ESPERA | Queda quieto hasta el botón y la primera matriz. | `paso()`, líneas 482–500 |
| EXPLORAR | Avanza con DEAMBULAR hacia la pareja siguiente del mapa. | líneas 1262–1268 |
| IR_HACIA_PAREJA | Avanza con DEAMBULAR hacia la pareja recordada. | líneas 1260–1261 |
| BUSCAR | Gira 30°, mira quieto 0,4 s y repite. | `buscarATramos()`, líneas 1017–1034 |
| CONOS | Va al centro de la pareja y sigue 35 cm más. | líneas 1278–1285 |
| ALINEAR | Gira de frente a la pareja y se corre de lado hasta el eje. | `alinear()`, líneas 766–831 |
| MIEDO | Gira en su sitio (capítulo 3). | líneas 1271–1273 |
| ACOPLAR | Centra el ArUco en la foto y se acerca hasta 0,65 m. | `acoplar()`, líneas 590–620 |
| CENTRAR | Mide con la asimetría si está corrido y se corre al eje del ArUco. | `centrar()`, líneas 1060–1106 |
| ARRIMAR | Avanza recto hasta la pared. | `arrimar()`, líneas 622–629 |
| LLEGO | Queda quieto. | líneas 483–485 y 626 |

> **NOTA:** El código también tiene AVANZAR_RUTA (modo sin `--seguir`), ESPERAR_PUERTA y BUSCAR_SALIDA (`--salida`) y ESQUIVAR (`--lado`). La presentación no usa esos estados.

## 5.4 El código, bloque por bloque

### 5.4.1 Un ciclo de la máquina: `paso()`

**Idea general.** El bucle principal llama a `paso()` una vez en cada ciclo (capítulo 1). `paso()` revisa primero los casos especiales y después pasa el trabajo a `pasoSeguir()`.

El primer caso es la Teensy detenida. Si alguien apretó el botón, o un IR frenó el robot, la Pi no puede mover el robot. Entonces la máquina pasa a ESPERA. Si el robot iba hacia una pareja, la máquina la recuerda: al volver, sigue donde iba.

`Navegacion/navegacion.py`, líneas 477–506:
```python
 477  def paso(self, t, eNuevo, pareja, aruco, habilitada, cono=None, pedazo=None):
 478      """Un ciclo: revisa transiciones y devuelve (vx, vy, w)."""
 479      if eNuevo is not None:
 480          self.e = eNuevo
 481      # Teensy detenida (boton, IR o falla): quieto; al volver a habilitarla sigue donde iba
 482      if not habilitada:
 483          if self.estado == "ARRIMAR":        # 28 nov: lo frenaron los IR frente a la pared: ya llego
 484              self.cambiar("LLEGO", t, "parqueado: la Teensy freno (IR) frente a la pared")
 485              return 0, 0, 0
 486          if self.estado in ("CONOS", "ALINEAR"):
 487              self.otra = self.centro         # --seguir: al volver, buscarla de ese lado
 488          if self.estado not in ("ESPERA", "LLEGO"):
 489              self.cambiar("ESPERA", t, "Teensy detenida")
 490          return 0, 0, 0
 491      if self.estado == "LLEGO":
 492          return 0, 0, 0
 493      if self.estado == "ESPERA":
 494          if self.e is None:
 495              return 0, 0, 0                  # todavia no llega la primera matriz
 496          if not self.arrancado:              # primera vez: la estima arranca en el Inicio
 497              self.estima = Estima()
 498              self.punto = 0
 499              self.arrancado = True
 500          self.retomarAvance(t, "Teensy habilitada y matriz disponible")
 501      if self.estado == "CENTRAR":            # 30 nov: --centrar
 502          return self.centrar(t, aruco, eNuevo)
 503      if self.estado == "ARRIMAR":            # 28 nov: igual en los dos modos
 504          return self.arrimar(t, aruco)
 505      if self.seguir:
 506          return self.pasoSeguir(t, eNuevo, pareja, aruco, cono, pedazo)
```

| Línea | Qué hace |
|---|---|
| 479–480 | Si llegó una matriz nueva, guarda los estímulos. Si no, la máquina usa los últimos. |
| 482 | Si la Teensy no está habilitada… |
| 483–485 | …y el estado es ARRIMAR: los IR frenaron el robot frente a la pared. El robot llegó: LLEGO. |
| 486–487 | …y el robot iba a una pareja: la recuerda en `otra`. |
| 488–490 | …pasa a ESPERA y da `0, 0, 0`. |
| 491–492 | En LLEGO, queda quieto. |
| 493–495 | En ESPERA, sin la primera matriz, queda quieto. |
| 496–499 | La primera vez, la estima empieza en (0, 0, 0°): el punto de inicio. |
| 500 | Sale de ESPERA: pasa a EXPLORAR o a IR_HACIA_PAREJA. |
| 501–504 | CENTRAR y ARRIMAR tienen su propia función. |
| 505–506 | Con `--seguir`, el resto del trabajo está en `pasoSeguir()`. |

### 5.4.2 Cambiar de estado: `cambiar()` y `retomarAvance()`

**Idea general.** Todos los cambios de estado pasan por `cambiar()`. Esta función guarda el estado nuevo, la hora de entrada y el motivo. Así cada cambio queda escrito en el registro con su motivo.

`retomarAvance()` elige cómo seguir después de una pausa (ESPERA o MIEDO). Si el robot recuerda una pareja, va hacia ella. Si no, explora.

`Navegacion/navegacion.py`, líneas 320–338:
```python
 320  def cambiar(self, nuevo, t, activacion):
 321      anterior = self.estado
 322      self.estado = nuevo
 323      self.tEntrada = t
 324      self.distReferencia = None
 325      self.activacion = activacion
 326      self.avisos.append(f"{nuevo} <- {anterior} | activacion={activacion}")
 327
 328  def retomarAvance(self, t, activacion):
 329      if self.enSalida():
 330          self.buscarPuertaSalida(t, activacion)
 331          return
 332      if not self.seguir:
 333          nuevo = "AVANZAR_RUTA"
 334      elif self.otra is not None:
 335          nuevo = "IR_HACIA_PAREJA"
 336      else:
 337          nuevo = "EXPLORAR"
 338      self.cambiar(nuevo, t, activacion)
```

| Línea | Qué hace |
|---|---|
| 322 | Guarda el estado nuevo. |
| 323 | Guarda la hora de entrada: `tEst` cuenta desde aquí. |
| 325 | Guarda el motivo del cambio (la activación). |
| 326 | Agrega el aviso: `NUEVO <- ANTERIOR | activacion=…`. |
| 334–335 | Si hay una pareja recordada, el estado nuevo es IR_HACIA_PAREJA. |
| 336–337 | Si no, el estado nuevo es EXPLORAR. |

### 5.4.3 Filtrar la pareja vista

**Idea general.** La cámara puede ver una pareja en cada ciclo. Antes de las transiciones, `pasoSeguir()` decide qué significa esa pareja según el estado:

- En CONOS o ALINEAR: si la pareja está a menos de 1 m del centro actual, es la misma pareja. La Pi actualiza el centro. Si está más lejos, es la pareja siguiente: la Pi la recuerda.
- En IR_HACIA_PAREJA: la pareja sirve si es la recordada o si está más cerca.
- En los otros estados: una pareja a más de 4,5 m solo se recuerda.

Después del filtro, `pareja` vale `None` si la pareja vista no sirve para este estado.

`Navegacion/navegacion.py`, líneas 1126–1163:
```python
1126  def pasoSeguir(self, t, eNuevo, pareja, aruco, cono=None, pedazo=None):
1127      tEst = t - self.tEntrada
1128      if aruco is not None and aruco["d"] >= D_VER_ARUCO_M and self.estado != "ACOPLAR":
1129          aruco = None                                # muy lejos para empezar a acoplar
1130      if len(self.cruzadas) >= self.nParejas:
1131          pareja = None                               # ya cruzo todas: solo el ArUco
1132      lejana = None                                   # 28 nov: distancia de una pareja vista pero lejos
1133      if pareja is not None:
1134          g = self.estima.aGlobal(pareja["x"], pareja["y"])
1135          if self.estado in ("CONOS", "ALINEAR"):
1136              if math.hypot(g[0] - self.centro[0], g[1] - self.centro[1]) < TOL_MISMA_M:
1137                  # 30 nov (16:25): ya alineada, o de cerca con un cono cortado (cono entero y pedazo), la vista
1138                  # solo dice que la sigue viendo: no cambia el centro ni el objetivo ni hacia donde apunta
1139                  if self.estado == "CONOS" and (self.cruceAlineado or
1140                                                (pareja.get("conPedazo") and pareja["d"] < D_COMPROMISO_M)):
1141                      self.tVisto = t
1142                      self.dPareja = min(self.dPareja, pareja["d"])
1143                      pareja = None
1144                  elif not (self.estado == "ALINEAR" and pareja.get("conPedazo")):
1145                      # 1 dic: en ALINEAR, cono y pedazo (girando) daba el centro ~17 cm corrido: no se usa
1146                      self.centro = g                 # la misma: se actualiza
1147              else:
1148                  self.otra = g                       # es la siguiente: se recuerda hacia donde esta
1149                  pareja = None
1150          elif self.estado == "IR_HACIA_PAREJA":
1151              # Mantener fija la referencia para medir el avance y confirmar la misma puerta.
1152              # 28 nov: tambien sirve una pareja igual o mas cerca que la recordada (de lejos la posicion
1153              # recordada puede quedar corrida mas de 1 m); una mas lejos no (asi no se va a otra puerta)
1154              misma = math.dist(g, self.otra) < TOL_MISMA_M
1155              masCerca = pareja["d"] <= self.distA(self.otra) + MARGEN_CERCA_M
1156              if pareja["d"] > D_SEGUIR_M or not (misma or masCerca or self.yendoAPedazo):   # 28 nov: pedazo
1157                  pareja = None
1158          elif pareja["d"] > D_SEGUIR_M:
1159              objetivo = self.siguienteMapa()         # 28 nov: con --mapa, confirmar que es la siguiente
1160              if self.estado in ("EXPLORAR", "BUSCAR") and (objetivo is None or math.dist(g, objetivo) < TOL_LEJANA_MAPA_M):
1161                  self.otra = g
1162                  lejana = pareja["d"]
1163              pareja = None
```

| Línea | Qué hace |
|---|---|
| 1127 | `tEst`: el tiempo en el estado actual. |
| 1128–1129 | Un ArUco a 4 m o más no cuenta, salvo en ACOPLAR. |
| 1130–1131 | Si el robot ya cruzó todas las parejas, no usa parejas: solo busca el ArUco. |
| 1134 | Pasa el centro de la pareja al marco del inicio. |
| 1135–1136 | En CONOS o ALINEAR: si el centro está a menos de 1 m del centro actual, es la misma pareja. |
| 1139–1143 | En CONOS, alineado o muy cerca con un cono cortado: la vista solo confirma la pareja. No cambia el centro. |
| 1144–1146 | En los otros casos, actualiza el centro. En ALINEAR, una vista de cono y pedazo no cambia el centro (arreglo del 1 dic). |
| 1147–1149 | Si está a 1 m o más, es la pareja siguiente: la recuerda en `otra`. |
| 1150–1157 | En IR_HACIA_PAREJA: sirve la misma pareja, una más cerca o una pareja vista al ir hacia un pedazo. |
| 1158–1163 | Una pareja a más de 4,5 m: en EXPLORAR o BUSCAR la recuerda, si coincide con el mapa. |

> **NOTA:** El arreglo del 1 dic (líneas 1144–1145): mientras ALINEAR gira, la cámara ve a veces un cono entero y un pedazo. Esa vista corría el centro ~17 cm. Ahora esa vista no cambia el centro.

### 5.4.4 EXPLORAR e IR_HACIA_PAREJA

**Idea general.** En los dos estados, el robot avanza con DEAMBULAR (capítulo 3) y gira hacia un objetivo. La diferencia es el objetivo. En EXPLORAR, el objetivo es la pareja siguiente del mapa. En IR_HACIA_PAREJA, el objetivo es la pareja recordada.

El giro hacia el objetivo es un control proporcional: 1 °/s por cada grado de error, con un máximo de 40 °/s. Además, `vx` se multiplica por el coseno del error. Si el objetivo está muy de lado, el robot primero gira y después avanza.

Las transiciones están en orden de prioridad. Primero el obstáculo, después la pareja, después el ArUco y al final las pistas más débiles: una pareja recordada, un cono suelto o un pedazo.

`Navegacion/navegacion.py`, líneas 1174–1199:
```python
1174  elif self.estado in ("EXPLORAR", "IR_HACIA_PAREJA"):
1175      if eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S:
1176          self.esquivarOMiedo(t, eNuevo, f"frente a {eNuevo.distFrente:.0f} cm")
1177      elif pareja is not None:
1178          self.entrarConos(t, pareja)
1179      elif aruco is not None and not self.parejaAntesDelAruco(aruco):   # 30 nov: primero la pareja que falta
1180          self.entrarAcoplar(t, aruco)
1181      elif self.estado == "IR_HACIA_PAREJA" and self.yendoAPedazo and cono is not None:
1182          self.irHaciaCono(t, cono)                # 28 nov: yendo al pedazo ya ve un cono entero
1183      elif self.estado == "IR_HACIA_PAREJA":
1184          distancia = self.distA(self.otra)
1185          if distancia < R_LLEGADA_M and self.perdidaDeCerca():
1186              self.marcarCruzada(t, f"zona de la pareja {len(self.cruzadas) + 1} alcanzada ({distancia:.2f} m), "
1187                                    f"la habia visto a {self.dPareja:.2f} m: cuenta como cruzada")
1188          elif distancia < R_LLEGADA_M:
1189              self.entrarBuscar(t, f"zona de la pareja alcanzada ({distancia:.2f} m) sin confirmacion")
1190          elif self.sinProgreso(t, distancia):
1191              self.entrarBuscar(t, f"{T_SIN_PROGRESO_S:g} s sin progreso estimado hacia la pareja")
1192      elif self.otra is not None:
1193          self.cambiar("IR_HACIA_PAREJA", t, f"pareja recordada a {self.distA(self.otra):.2f} m")
1194      elif cono is not None:                      # 28 nov: un cono solo: acercarse a verlo
1195          self.irHaciaCono(t, cono)
1196      elif pedazo is not None:                    # 28 nov: solo un pedazo, hacia donde dice el mapa
1197          self.irHaciaPedazo(t, pedazo)
1198      elif tEst >= T_AVANZAR_S:
1199          self.entrarBuscar(t, f"{tEst:.1f} s sin ver una pareja ni un ArUco dentro del alcance")
```

| Línea | Qué hace |
|---|---|
| 1175–1176 | Prioridad 1: si el frente libre baja de 50 cm (y lleva 0,7 s en el estado), pasa a MIEDO. |
| 1177–1178 | Prioridad 2: si ve una pareja que sirve, pasa a CONOS. |
| 1179–1180 | Prioridad 3: si ve el ArUco, pasa a ACOPLAR. Excepción: una pareja pendiente más cerca que el ArUco. |
| 1181–1182 | Si va hacia un pedazo y ya ve un cono entero, va hacia el cono. |
| 1184–1191 | En IR_HACIA_PAREJA: si llega a la zona sin ver la pareja, o 8 s sin acercarse, pasa a BUSCAR. |
| 1185–1187 | Excepción: si la vio cerca antes (≤ 2 m) y llega a su zona, la cuenta como cruzada. |
| 1192–1193 | Si recuerda una pareja, pasa a IR_HACIA_PAREJA. |
| 1194–1195 | Si ve un cono suelto, va a un punto 0,6 m antes del cono para ver la pareja. |
| 1196–1197 | Si ve un pedazo hacia donde dice el mapa, avanza 1 m hacia el pedazo. |
| 1198–1199 | Si lleva 3 s sin ver nada, pasa a BUSCAR. |

`Navegacion/navegacion.py`, líneas 1260–1268:
```python
1260  if self.estado == "IR_HACIA_PAREJA":
1261      return self.avanzar(t, self.otra)
1262  if self.estado == "EXPLORAR":
1263      objetivo = self.objetivoMapa()              # 28 nov: con --mapa avanza hacia la siguiente pareja
1264      if objetivo is None and self.cruzadas:
1265          cx, cy = self.cruzadas[-1]
1266          objetivo = (cx + D_SEGUIR_DERECHO_M * self.dirCruce[0],
1267                      cy + D_SEGUIR_DERECHO_M * self.dirCruce[1])
1268      return self.avanzar(t, objetivo)
```

| Línea | Qué hace |
|---|---|
| 1260–1261 | IR_HACIA_PAREJA: avanza hacia la pareja recordada. |
| 1263 | EXPLORAR: el objetivo es la pareja siguiente del mapa. |
| 1264–1267 | Sin mapa: un punto 3 m después de la última pareja cruzada, en la dirección del cruce. |
| 1268 | Avanza hacia el objetivo con `avanzar()` (capítulo 3, sección 3.5.4). |

Ejemplo de `avanzar()` sin obstáculos (vx = 150, w = 0 de DEAMBULAR) y un error de rumbo de 20°:

```
w  = 0 + 1,0 · 20 = 20 °/s (a la izquierda)
vx = 150 · cos 20° = 141 mm/s
```

### 5.4.5 BUSCAR

**Idea general.** Después de cruzar una pareja, el robot no sabe dónde está la siguiente. Entonces gira en su sitio para buscarla.

Si el robot gira sin parar, la foto sale movida y casi no forma parejas. Por eso gira a tramos: gira 30°, se detiene 0,4 s a mirar y repite. La estima mide los 30°.

El lado del giro sale de `--giros`: un lado para cada pareja cruzada. Si no hay `--giros`, el lado sale de la pareja recordada o del mapa.

`Navegacion/navegacion.py`, líneas 929–940:
```python
 929  def entrarBuscar(self, t, aviso):
 930      # 28 nov: hacia donde gira, en orden: --giros, donde vio otra pareja, el mapa, y si no, a la izquierda
 931      k = len(self.cruzadas) - 1
 932      objetivo = self.objetivoMapa()
 933      if 0 <= k < len(self.giros):
 934          self.sentidoBuscar = self.giros[k]
 935      elif self.otra is not None:
 936          self.sentidoBuscar = -1 if self.errorRumbo(*self.otra) < 0 else 1
 937      elif objetivo is not None:
 938          self.sentidoBuscar = -1 if self.errorRumbo(*objetivo) < 0 else 1
 939      else:
 940          self.sentidoBuscar = 1
```

| Línea | Qué hace |
|---|---|
| 931 | `k`: el número de la última pareja cruzada (0 = la primera). |
| 933–934 | Si `--giros` tiene un lado para esa pareja, usa ese lado. |
| 935–936 | Si no, gira hacia la pareja recordada. |
| 937–938 | Si no, gira hacia la pareja siguiente del mapa. |
| 939–940 | Si no, gira a la izquierda. |

`Navegacion/navegacion.py`, líneas 1017–1034:
```python
1017  def buscarATramos(self, t):
1018      """28 nov: mira quieto T_MIRAR_S y gira PASO_BUSCAR_DEG (medido con la estima), y repite.
1019      En BUSCAR primero mira; en BUSCAR_SALIDA ya se sabe el lado y gira primero."""
1020      if self.inicioBusqueda != self.tEntrada:        # recien entro al estado
1021          self.inicioBusqueda = self.tEntrada
1022          self.girado = 0.0
1023          self.fase = "mirar" if self.estado == "BUSCAR" else "girar"
1024          self.tFase, self.thFase = t, self.estima.th
1025      if self.fase == "mirar":
1026          if t - self.tFase < T_MIRAR_S:
1027              return 0, 0, 0
1028          self.fase, self.tFase, self.thFase = "girar", t, self.estima.th
1029      giro = abs(normalizar(self.estima.th - self.thFase))
1030      if giro >= PASO_BUSCAR_DEG or t - self.tFase >= T_TRAMO_MAX_S:
1031          self.girado += giro
1032          self.fase, self.tFase = "mirar", t
1033          return 0, 0, 0
1034      return 0, 0, self.sentidoBuscar * W_BUSCAR
```

| Línea | Qué hace |
|---|---|
| 1020–1024 | Al entrar a BUSCAR: el giro total es 0 y la primera fase es «mirar». |
| 1025–1027 | Fase «mirar»: queda quieto 0,4 s. |
| 1028 | Después pasa a la fase «girar» y guarda el rumbo de inicio del tramo. |
| 1029 | `giro`: cuánto giró en este tramo, según la estima. |
| 1030–1033 | Si giró 30° (o pasaron 2,5 s), suma el giro al total y vuelve a «mirar». |
| 1034 | Gira a 45 °/s (60 °/s con `--rapido`) hacia el lado elegido. |

`Navegacion/navegacion.py`, líneas 1200–1212:
```python
1200  elif self.estado == "BUSCAR":
1201      if pareja is not None:
1202          self.entrarConos(t, pareja)
1203      elif aruco is not None:
1204          self.entrarAcoplar(t, aruco)
1205      elif lejana is not None:                    # 28 nov: antes seguia girando hasta terminar la vuelta
1206          self.cambiar("IR_HACIA_PAREJA", t, f"pareja lejana a {lejana:.2f} m, deja de girar y va hacia ella")
1207      elif cono is not None and self.fase == "mirar":   # 28 nov: un cono solo, visto quieto
1208          self.irHaciaCono(t, cono)
1209      elif pedazo is not None and self.fase == "mirar":  # 28 nov: solo un pedazo, hacia el mapa
1210          self.irHaciaPedazo(t, pedazo)
1211      elif tEst >= T_VUELTA_S or self.girado >= 360:
1212          self.cambiar("EXPLORAR", t, "fin de busqueda sin referencia dentro del alcance")
```

| Línea | Qué hace |
|---|---|
| 1201–1202 | Si ve una pareja, pasa a CONOS. |
| 1203–1204 | Si ve el ArUco, pasa a ACOPLAR. |
| 1205–1206 | Si ve una pareja lejana, deja de girar y va hacia ella. |
| 1207–1210 | En la fase «mirar»: si ve un cono suelto o un pedazo, va hacia él. |
| 1211–1212 | Si giró 360° (o pasaron 30 s) sin ver nada, pasa a EXPLORAR. |

### 5.4.6 CONOS: ir a la pareja y cruzarla

**Idea general.** Al entrar a CONOS, la Pi guarda el centro de la pareja y calcula el punto de cruce. El punto de cruce está 35 cm después del centro, en la dirección en que el robot llega. Así, cuando el robot gire después, los conos ya quedan atrás.

Mientras ve la pareja, el robot gira hacia ella con un control proporcional: w = 1,5 · ángulo de la pareja. De cerca (~0,7 m), los conos salen de la foto. Entonces el robot sigue con la estima hacia el punto de cruce.

El robot cruzó la pareja cuando pasa el punto de cruce. Para saberlo, la Pi usa un producto punto entre la posición del robot y la dirección del cruce.

`Navegacion/navegacion.py`, líneas 698–700, 463–475:
```python
 698      self.centro = self.estima.aGlobal(pareja["x"], pareja["y"])
 699      self.objetivoCruce = self.puntoDeCruce(pareja)
 700      self.dPareja = pareja["d"]
     ...
 463  def puntoDeCruce(self, pareja):
 464      """Un poco despues del centro de la pareja, en la direccion en que se acerca el robot."""
 465      gx, gy = self.estima.aGlobal(pareja["x"], pareja["y"])
 466      dx, dy = gx - self.estima.x, gy - self.estima.y
 467      n = math.hypot(dx, dy) or 1.0
 468      self.dirCruce = (dx / n, dy / n)
 469      return gx + PASAR_M * dx / n, gy + PASAR_M * dy / n
 470
 471  def cruzo(self):
 472      """Ya llego al punto de cruce o lo paso."""
 473      ox, oy = self.objetivoCruce
 474      yaPaso = (self.estima.x - ox) * self.dirCruce[0] + (self.estima.y - oy) * self.dirCruce[1] > 0
 475      return yaPaso or self.distA(self.objetivoCruce) < 0.05
```

| Línea | Qué hace |
|---|---|
| 698 | Guarda el centro de la pareja en el marco del inicio. |
| 699 | Calcula el punto de cruce. |
| 700 | Guarda la distancia a la pareja. |
| 465 | Pasa el centro de la pareja al marco del inicio. |
| 466–468 | `dirCruce`: la dirección del robot al centro, con largo 1. |
| 469 | El punto de cruce: el centro más 35 cm en esa dirección (`PASAR_M`, línea 131). |
| 474 | `yaPaso`: el producto punto de (robot − punto de cruce) y la dirección del cruce es positivo. |
| 475 | La pareja está cruzada si el robot ya pasó el punto o está a menos de 5 cm. |

Ejemplo de `cruzo()` con el punto de cruce en (3,40; 0) y la dirección (1; 0):

| Robot en | (robot − punto) · dirección | ¿Cruzó? |
|---|---|---|
| (3,30; 0,10) | (−0,10) · 1 + 0,10 · 0 = −0,10 | No |
| (3,45; 0,20) | (0,05) · 1 + 0,20 · 0 = +0,05 | Sí |

`Navegacion/navegacion.py`, líneas 1217–1239:
```python
1217  elif self.estado == "CONOS":
1218      if pareja is not None:
1219          self.tVisto = t
1220          self.dPareja = pareja["d"]
1221          self.conPedazo = bool(pareja.get("conPedazo"))
1222          self.objetivoCruce = self.puntoDeCruce(pareja)
1223      dPuerta = max(0.0, self.distA(self.objetivoCruce) - PASAR_M)
1224      if (self.usarAlinear and not self.alineada and pareja is not None and not self.conPedazo
1225              and pareja["d"] <= D_ALINEAR_M and abs(self.ejePareja(pareja)) > ANG_ALINEAR
1226              and not self.enSalida()):
1227          self.entrarAlinear(t, pareja)          # 30 nov: llega muy inclinado: primero alinearse
1228      elif (eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM and tEst >= T_MIN_ESTADO_S
1229              and dPuerta * 100 > eNuevo.distFrente + 30):
1230          self.otra = self.centro                 # despues de esquivar, volver a buscarla
1231          self.esquivarOMiedo(t, eNuevo, f"obstaculo a {eNuevo.distFrente:.0f} cm antes de la pareja")
1232      elif t - self.tVisto > T_PERDIDA_S and self.dPareja > D_COMPROMISO_M and not self.cruceAlineado:
1233          self.otra = self.centro
1234          if self.enSalida():
1235              self.buscarPuertaSalida(t, "pareja perdida")
1236          else:
1237              self.cambiar("IR_HACIA_PAREJA", t, "pareja perdida, volver a su ultima posicion")
1238      elif self.cruzo():
1239          self.marcarCruzada(t, f"cruzo pareja {len(self.cruzadas) + 1}")
```

| Línea | Qué hace |
|---|---|
| 1218–1222 | Si ve la pareja, actualiza la hora, la distancia y el punto de cruce. |
| 1223 | `dPuerta`: la distancia a la pareja, según la estima. |
| 1224–1227 | Con `--alinear`: si la pareja está a 1,3 m o menos y el robot llega inclinado más de 15°, pasa a ALINEAR (una vez por pareja). |
| 1228–1231 | Un obstáculo lleva a MIEDO solo si está 30 cm o más antes de la pareja. Los conos también aparecen en la matriz. |
| 1232–1237 | Si no ve la pareja por 2 s y estaba a más de 1 m, la recuerda y pasa a IR_HACIA_PAREJA. |
| 1238–1239 | Si cruzó, marca la pareja como cruzada (`marcarCruzada()`, líneas 910–921) y pasa a BUSCAR. |

`Navegacion/navegacion.py`, líneas 1278–1285:
```python
1278  if self.estado == "CONOS":
1279      if self.enSalida() and pareja is None and self.dPareja > D_COMPROMISO_M:
1280          return 0, 0, 0
1281      err = pareja["ang"] if pareja is not None else self.errorRumbo(*self.objetivoCruce)
1282      v = V_CONOS if self.dPareja > 1.0 else V_CONOS_CERCA
1283      if t - self.tSalidaLado < T_PASAR_LADO_S:  # 30 nov: recien se corrio de lado: pasar la caja derecho
1284          return v, 0, 0
1285      return v * max(0.0, math.cos(math.radians(err))), 0, limitar(K_CONOS * err, W_DESTINO_MAX)
```

| Línea | Qué hace |
|---|---|
| 1281 | El error: el ángulo de la pareja en la foto. Sin la pareja, el error de rumbo al punto de cruce. |
| 1282 | 150 mm/s; con la pareja a menos de 1 m, 100 mm/s (180 y 130 con `--rapido`). |
| 1283–1284 | Después de correrse de lado, avanza recto 0,8 s. |
| 1285 | vx = v · cos(error); w = 1,5 · error, con un máximo de 40 °/s. |

Ejemplo: la pareja está a 10° a la izquierda. w = 1,5 · 10 = 15 °/s. vx = 150 · cos 10° = 148 mm/s.

### 5.4.7 ALINEAR (`--alinear` y `--corregir`)

**Idea general.** En la puerta del F3-03, el robot llegaba a la pareja con 45° a 55° de inclinación. Así, una rueda tocaba un cono. ALINEAR corrige esto antes de cruzar. Usa la ventaja del mecanum: el robot se puede mover de lado.

ALINEAR tiene cinco fases:

1. **Mirar.** El robot queda quieto 0,8 s y promedia el centro y el eje de la pareja. Usa solo las vistas con los dos conos enteros.
2. **Girar.** El robot gira hasta quedar paralelo al eje de la pareja (±3°).
3. **Lado.** El robot se corre de lado hasta el eje. La estima mide cuánto se corrió.
4. **Verificar y corregir** (`--corregir`). El robot queda quieto 0,5 s y mira los conos. Si el centro está a más de 3 cm, se corre otra vez. Hace esto 2 veces como máximo.
5. **Salir.** El robot vuelve a CONOS con el punto de cruce sobre el eje y cruza recto.

`Navegacion/navegacion.py`, líneas 737–740:
```python
 737  def ejePareja(self, pareja):
 738      """30 nov: grados (marco del robot) de la perpendicular a la linea de los conos, hacia adelante."""
 739      phi = normalizar(pareja["linea"] + 90)
 740      return normalizar(phi + 180) if abs(phi) > 90 else phi
```

| Línea | Qué hace |
|---|---|
| 739 | La perpendicular a la línea entre los conos: la línea + 90°. |
| 740 | De las dos perpendiculares, elige la que apunta hacia adelante. El resultado es el ángulo entre el frente del robot y el eje. |

Ejemplo: el robot está de frente a la pareja. La línea entre los conos está a −90° (de izquierda a derecha). −90° + 90° = 0°: el robot ya está sobre la dirección del eje. Si el resultado es 30°, el robot llega inclinado 30°.

`Navegacion/navegacion.py`, líneas 773–790, 802–803:
```python
 773  if self.faseAlinear == "mirar":
 774      if eNuevo is not None:                # 30 nov: lo que ve la matriz alrededor (cm desde el centro)
 775          for ang, d in eNuevo.puntos:
 776              r = math.radians(ang)
 777              self.puntosAlinear.append(self.estima.aGlobal(d / 100 * math.sin(r), -d / 100 * math.cos(r)))
 778      if pareja is not None and not pareja.get("conPedazo"):
 779          self.vistasAlinear.append((self.estima.aGlobal(pareja["x"], pareja["y"]),
 780                                     math.radians(self.estima.th + self.ejePareja(pareja)), pareja.get("sep", SEP_CONOS_M)))
 781      if t - self.tFaseAlinear < T_MIRAR_ALINEAR_S:
 782          return 0, 0, 0
 783      if not self.vistasAlinear:
 784          return self.salirAlinear(t, "quieto no vio la pareja entera: cruza como venia")
 785      n = len(self.vistasAlinear)
 786      self.centro = (sum(v[0][0] for v in self.vistasAlinear) / n, sum(v[0][1] for v in self.vistasAlinear) / n)
 787      self.ejeAlinear = math.degrees(math.atan2(sum(math.sin(v[1]) for v in self.vistasAlinear),
 788                                                sum(math.cos(v[1]) for v in self.vistasAlinear)))
 789      if abs(normalizar(self.ejeAlinear - self.estima.th)) <= ANG_ALINEAR and abs(self.ladoEje()) < 0.10:
 790          return self.terminarAlinear(t, f"quieto se ve casi de frente ({n} cuadros): cruza")
     ...
 802      else:
 803          self.faseAlinear, self.tFaseAlinear = "girar", t
```

| Línea | Qué hace |
|---|---|
| 774–777 | Fase «mirar»: guarda los puntos de la matriz alrededor del robot, en el marco del inicio. |
| 778–780 | Si ve los dos conos enteros, guarda el centro de la pareja y el ángulo del eje. |
| 781–782 | Queda quieto 0,8 s. |
| 783–784 | Si en 0,8 s no vio la pareja entera, sale de ALINEAR y cruza como venía. |
| 785–788 | Promedia los centros y los ángulos del eje. |
| 789–790 | Si ya está casi de frente (≤ 15°) y a menos de 10 cm del eje, no se alinea. |
| 802–803 | Pasa a la fase «girar». |

> **NOTA:** Si a menos de 0,8 m hay algo que no es un cono, el robot no se corre de lado: de lado no ve los costados. Entonces va a un punto del eje y avanza y gira hacia ese punto (fase «ir», líneas 791–814).

`Navegacion/navegacion.py`, líneas 815–831:
```python
 815  if self.faseAlinear == "girar":
 816      err = normalizar(self.ejeAlinear - self.estima.th)
 817      if abs(err) > TOL_GIRO_ALINEAR:
 818          return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
 819      if self.previaAlinear is not None:    # 30 nov: llego al eje avanzando: ya no se corre de lado
 820          return self.terminarAlinear(t, f"alineada avanzando y girando, a {self.ladoEje() * 100:+.0f} cm del eje")
 821      self.faseAlinear, self.tFaseAlinear = "lado", t
 822      self.signoLado = 1 if self.ladoEje() > 0 else -1
 823  e = self.ladoEje()
 824  if e * self.signoLado <= TOL_LADO_ALINEAR_M:     # 30 nov: hasta llegar al eje o pasarlo un poco
 825      return self.terminarAlinear(t, f"alineada: de frente a la pareja, a {e * 100:+.0f} cm del eje")
 826  sentido = -self.signoLado               # +1 = correrse a la izquierda
 827  self.ultimoSentido = sentido
 828  if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
 829      return self.salirAlinear(t, f"costado ocupado: cruza a {e * 100:+.0f} cm del eje")
 830  w = limitar(K_AR_W * normalizar(self.ejeAlinear - self.estima.th), W_AR_MAX)   # mantener el rumbo
 831  return 0, sentido * SIGNO_VY * V_LADO, w
```

| Línea | Qué hace |
|---|---|
| 816–818 | Fase «girar»: si el error con el eje pasa de 3°, gira en su sitio. |
| 821–822 | Pasa a la fase «lado». `signoLado` dice de qué lado del eje está el robot. |
| 823 | `e`: la distancia del robot al eje (+ = el robot está a la izquierda). |
| 824–825 | Si llegó al eje (o lo pasó un poco), termina la alineación. |
| 826 | El sentido para correrse: hacia el eje. |
| 828–829 | Si el costado está ocupado (< 30 cm), sale y cruza desde donde está. |
| 830 | `w` solo mantiene el rumbo durante el movimiento de lado. |
| 831 | Se mueve de lado: vx = 0, vy = ±100 mm/s (±120 con `--rapido`). |

La distancia al eje (`ladoEje()`, líneas 750–753):

```
e = −(x − cx) · sin(a) + (y − cy) · cos(a)
con (x, y) = el robot, (cx, cy) = el centro de la pareja y a = el ángulo del eje
```

Ejemplo: el eje está a 0° (a = 0) y el robot está 20 cm a la izquierda del centro (y − cy = 0,20). e = 0 + 0,20 · 1 = +0,20 m. El robot tiene que correrse a la derecha.

`Navegacion/navegacion.py`, líneas 872–880:
```python
 872  if self.faseAlinear == "verificar":
 873      self.verVistos.append([posicion(c["d"], c["ang"]) for c in self.conosVistos])
 874      if t - self.tFaseAlinear < T_VERIFICAR_S:
 875          return 0, 0, 0
 876      y, como = self.centroVisto()
 877      if y is None:
 878          return self.salirAlinear(t, self.avisoAlinear + "; la camara no ve conos para confirmar", True)
 879      if abs(y) < D_CORREGIR_MIN_M or self.nCorregir >= N_CORREGIR:
 880          return self.salirAlinear(t, self.avisoAlinear + f"; la camara ve {como}: centro a {y * 100:+.0f} cm", True)
```

| Línea | Qué hace |
|---|---|
| 873 | Fase «verificar» (`--corregir`): guarda las posiciones de los conos de cada foto. |
| 874–875 | Queda quieto 0,5 s. |
| 876 | Calcula el centro de la pareja con la cámara (`centroVisto()`, líneas 841–867). |
| 877–878 | Si no ve conos, sale y cruza. |
| 879–880 | Si el centro está a menos de 3 cm, o ya corrigió 2 veces, sale y cruza. |

- `centroVisto()` usa los dos conos si los ve. Con un solo cono, el centro está a media separación del cono. La separación es la que midió ALINEAR mientras miraba quieto: 25 cm con conos a 50 cm, 33 cm con 66 cm.
- Si el centro está a 3 cm o más, el robot se corre esa distancia de lado, con un máximo de 30 cm. Después vuelve a mirar (líneas 881–897).
- `salirAlinear()` (líneas 899–908) pone el punto de cruce sobre el eje, 35 cm después del centro, y vuelve a CONOS.

### 5.4.8 MIEDO durante el recorrido

**Idea general.** MIEDO funciona igual que en la Tarea 8 (capítulo 3, secciones 3.5.3 y 3.5.4). Hay dos detalles del recorrido.

En CONOS y en ACOPLAR, la matriz ve los conos o la pared del ArUco. Esos objetos no son obstáculos: son el destino. Por eso un obstáculo cuenta solo si está 30 cm o más antes del destino (líneas 1228–1229 y 1251–1254).

Al salir de MIEDO, el robot vuelve con `retomarAvance()`. Si recuerda una pareja, va hacia ella. Además, durante 2 s avanza sin objetivo, como en la Tarea 8 (`T_SIN_DESTINO_S`, línea 121). Así se aleja del obstáculo antes de apuntar otra vez.

### 5.4.9 ACOPLAR: acercarse al ArUco

**Idea general.** ACOPLAR tiene dos controles proporcionales. El primero controla la distancia: vx = 300 · (d − 0,65). El segundo centra el ArUco en la foto: w = 1 · ángulo.

El robot se detiene a 0,65 m de la cámara al ArUco. Más cerca, el ArUco sale por arriba de la foto.

Si el ArUco está muy de lado (más de 12°), el robot primero gira sin avanzar. Si el ArUco falta en una o dos fotos, el robot sigue con el último comando. Si falta más tiempo, el robot gira hacia donde lo vio y espera.

`Navegacion/navegacion.py`, líneas 590–620:
```python
 590  def acoplar(self, t, aruco):
 591      if aruco is None:
 592          if t - self.tVisto <= T_HUECO_ARUCO_S + 0.01:   # 30 nov: falto en una foto: sigue igual
 593              return self.cmdAcoplar
 594          # 28 nov: gira solo hasta el rumbo donde lo vio y ahi espera quieto (girando la imagen sale movida)
 595          err = normalizar(self.thAruco - self.estima.th)
 596          if abs(err) > ANG_GIRAR_ARUCO / 2:
 597              return 0, 0, (1 if err > 0 else -1) * W_VOLVER_ARUCO
 598          return 0, 0, 0                      # quieto mientras lo vuelve a ver
 599      self.thAruco = self.estima.th + aruco["ang"]
 600      self.puntoAruco = self.estima.aGlobal(*posicion(aruco["d"], aruco["ang"]))
 601      errD = aruco["d"] - D_ACOPLE_M
 602      vx = max(-V_AR_MAX / 2, min(V_AR_MAX, K_AR_VX * errD))
 603      if abs(aruco["ang"]) > ANG_GIRAR_ARUCO:
 604          vx = 0.0                            # 28 nov: muy de lado: primero gira (avanzando no giraba)
 605      w = limitar(K_AR_W * aruco["ang"], W_AR_MAX)            # centrarlo en la imagen
 606      vy = 0.0
 607      if aruco["d"] < D_LATERAL_M:                            # asim > 0: el robot esta a la izquierda
 608          vy = -SIGNO_VY * limitar(K_AR_VY * aruco["asim"], VY_AR_MAX)
 609      alineado = abs(errD) < TOL_D_M and abs(aruco["ang"]) < TOL_ANG and abs(aruco["asim"]) < TOL_ASIM
 610      self.nAlineado = self.nAlineado + 1 if alineado else 0
 611      if self.nAlineado >= N_ALINEADO:
 612          self.inicioArrimar = (self.estima.x, self.estima.y)   # 28 nov: antes aqui era LLEGO
 613          if self.usarCentrar and not self.centrado:            # 30 nov: primero ver si esta centrado
 614              self.entrarCentrar(t, aruco)
 615              return 0, 0, 0
 616          self.cambiar("ARRIMAR", t, f"ArUco alineado {self.nAlineado} ciclos seguidos "
 617                       f"(d={aruco['d']:.2f} m, ang={aruco['ang']:.1f}, asim={aruco['asim']:.3f}), avanza hasta la pared")
 618          return 0, 0, 0
 619      self.cmdAcoplar = (vx, vy, w)
 620      return vx, vy, w
```

| Línea | Qué hace |
|---|---|
| 591–593 | Si no ve el ArUco por 0,3 s o menos, sigue con el último comando. |
| 594–598 | Si no lo ve por más tiempo, gira hacia el rumbo donde lo vio. Ahí espera quieto. |
| 599–600 | Guarda el rumbo y la posición del ArUco. |
| 601 | El error de distancia: d − 0,65 m. |
| 602 | vx = 300 · error, entre −50 y 100 mm/s (450 y 150 con `--rapido`). |
| 603–604 | Si el ArUco está a más de 12° de lado, vx = 0: primero gira. |
| 605 | w = 1 · ángulo del ArUco, con un máximo de 20 °/s. |
| 606–608 | vy queda en 0 (`VY_AR_MAX = 0`, línea 153). |
| 609–610 | Alineado: distancia a ±3 cm y ángulo a ±3°. Cuenta los ciclos seguidos. |
| 611–615 | Con 5 ciclos seguidos y `--centrar`, pasa a CENTRAR. |
| 616–618 | Sin `--centrar`, pasa a ARRIMAR. |
| 619–620 | Guarda y devuelve el comando. |

Ejemplo: d = 1,00 m y ángulo = 5°. Error = 0,35 m. vx = 300 · 0,35 = 105 → 100 mm/s (el máximo). w = 5 °/s.

`Navegacion/navegacion.py`, líneas 1245–1257:
```python
1245  elif self.estado == "ACOPLAR":
1246      if aruco is not None:
1247          self.tVisto = t
1248          self.dAruco = aruco["d"]
1249      # 30 nov (casa): un obstaculo ANTES de la pared del ArUco (no la pared): esquivar como en CONOS.
1250      # Antes ACOPLAR no miraba obstaculos y fue derecho contra las cajas (lo freno el IR).
1251      dPared = (self.dAruco + X_CAM_M) * 100     # cm del centro del robot a la pared
1252      # Sin esperar T_MIN_ESTADO_S: al entrar desde BUSCAR la caja ya puede estar cerca (sim: 1 choque en 20 -> 0)
1253      if (eNuevo is not None and eNuevo.distFrente < D_MIEDO_ENTRA_CM
1254              and dPared > eNuevo.distFrente + 30):
1255          self.esquivarOMiedo(t, eNuevo, f"obstaculo a {eNuevo.distFrente:.0f} cm antes del ArUco")
1256      elif aruco is None and t - self.tVisto > T_PERDIDA_ARUCO_S:
1257          self.retomarAvance(t, "se perdio el ArUco")
```

| Línea | Qué hace |
|---|---|
| 1246–1248 | Si ve el ArUco, guarda la hora y la distancia. |
| 1251 | `dPared`: la distancia del centro del robot a la pared, en cm. |
| 1253–1255 | Si hay un obstáculo 30 cm o más antes de la pared, pasa a MIEDO. |
| 1256–1257 | Si no ve el ArUco por 4 s, vuelve a avanzar. |

### 5.4.10 CENTRAR (`--centrar`)

**Idea general.** Después de ACOPLAR, el robot mira el ArUco de frente, pero puede estar corrido a un lado del eje. ACOPLAR no lo corrige: centra el ArUco en la foto, no en el eje.

CENTRAR usa la asimetría del ArUco (capítulo 4). La asimetría da el ángulo β entre el frente del robot y la perpendicular a la pared. Con β y la posición del ArUco, la Pi calcula cuánto está corrido el robot del eje.

Si el robot está corrido 5 cm o más, gira hasta quedar perpendicular a la pared. Después se corre de lado hasta el eje (±3 cm). Al final pasa a ARRIMAR.

> **NOTA:** La relación entre la asimetría y β se midió con `prueba_aruco.py` en el F3-03, el 30 nov (líneas 108–111).

`Navegacion/navegacion.py`, líneas 1065–1093:
```python
1065  if self.faseCentrar == "mirar":
1066      if eNuevo is not None:
1067          for ang, d in eNuevo.puntos:
1068              r = math.radians(ang)
1069              self.puntosCentrar.append(self.estima.aGlobal(d / 100 * math.sin(r), -d / 100 * math.cos(r)))
1070      if aruco is not None:
1071          self.vistasCentrar.append((aruco["asim"], aruco["d"], aruco["ang"]))
1072      if t - self.tFaseCentrar < T_MIRAR_CENTRAR_S:
1073          return 0, 0, 0
1074      n = len(self.vistasCentrar)
1075      if n < 3:
1076          return self.irArrimar(t, f"quieto vio el ArUco en {n} fotos: no se centra")
1077      asim = sum(v[0] for v in self.vistasCentrar) / n
1078      d = sum(v[1] for v in self.vistasCentrar) / n
1079      ang = sum(v[2] for v in self.vistasCentrar) / n
1080      s = max(-0.7, min(0.7, (asim - ASIM_CERO) * d / K_ASIM_M))
1081      beta = math.degrees(math.asin(s))
1082      self.ejePared = normalizar(self.estima.th + beta)
1083      a = math.radians(self.estima.th + ang)
1084      self.arucoGlobal = (self.estima.x + (d + X_CAM_M) * math.cos(a), self.estima.y + (d + X_CAM_M) * math.sin(a))
1085      e = self.ladoDe(self.arucoGlobal, self.ejePared)
1086      if abs(e) < D_CENTRAR_MIN_M:
1087          return self.irArrimar(t, f"centrado ({e * 100:+.0f} cm del eje, {beta:+.0f} grados, asim {asim:+.4f})")
1088      obst = self.obstaculoAlCentrar()
1089      if obst is not None:
1090          return self.irArrimar(t, f"{e * 100:+.0f} cm del eje pero hay algo a {self.distA(obst):.2f} m: no se corre")
1091      self.activacion = f"{e * 100:+.0f} cm del eje y {beta:+.0f} grados (asim {asim:+.4f}): gira y se corre al centro"
1092      self.avisos.append(f"CENTRAR | {self.activacion}")
1093      self.faseCentrar, self.tFaseCentrar = "girar", t
```

| Línea | Qué hace |
|---|---|
| 1066–1069 | Fase «mirar»: guarda los puntos de la matriz, para revisar obstáculos. |
| 1070–1071 | Guarda la asimetría, la distancia y el ángulo de cada foto. |
| 1072–1073 | Queda quieto 0,8 s. |
| 1075–1076 | Si vio el ArUco en menos de 3 fotos, no se centra: pasa a ARRIMAR. |
| 1077–1079 | Promedia la asimetría, la distancia y el ángulo. |
| 1080–1081 | Calcula β: sin β = (asim + 0,0013) · d / 0,064, limitado a ±0,7. |
| 1082 | `ejePared`: el rumbo perpendicular a la pared. |
| 1083–1084 | La posición del ArUco en el marco del inicio. |
| 1085 | `e`: la distancia del robot al eje del ArUco. |
| 1086–1087 | Si está a menos de 5 cm, ya está centrado: pasa a ARRIMAR. |
| 1088–1090 | Si hay algo cerca que no es la pared, no se corre: pasa a ARRIMAR. |
| 1093 | Pasa a la fase «girar». |

```
sin β = (asim − ASIM_CERO) · d / K_ASIM         ASIM_CERO = −0,0013   K_ASIM = 0,064 m
```

Ejemplo: asim = +0,0307 y d = 0,70 m. sin β = (0,0307 + 0,0013) · 0,70 / 0,064 = 0,35. β = 20,5°.

`Navegacion/navegacion.py`, líneas 1094–1106:
```python
1094  if self.faseCentrar == "girar":
1095      err = normalizar(self.ejePared - self.estima.th)
1096      if abs(err) > TOL_GIRO_ALINEAR:
1097          return 0, 0, (1 if err > 0 else -1) * max(10.0, min(W_AR_MAX, 1.5 * abs(err)))
1098      self.faseCentrar, self.tFaseCentrar = "lado", t
1099  e = self.ladoDe(self.arucoGlobal, self.ejePared)
1100  if abs(e) <= TOL_LADO_CENTRAR_M:
1101      return self.irArrimar(t, f"centrado frente al ArUco ({e * 100:+.0f} cm del eje)")
1102  sentido = -1 if e > 0 else 1            # +1 = correrse a la izquierda
1103  if self.e is not None and (self.e.cercaIzq if sentido > 0 else self.e.cercaDer) < D_LADO_LIBRE_CM:
1104      return self.irArrimar(t, f"costado ocupado a {e * 100:+.0f} cm del eje")
1105  w = limitar(K_AR_W * normalizar(self.ejePared - self.estima.th), W_AR_MAX)   # mantener el rumbo
1106  return 0, sentido * SIGNO_VY * V_LADO, w
```

| Línea | Qué hace |
|---|---|
| 1095–1097 | Fase «girar»: gira hasta quedar perpendicular a la pared (±3°). |
| 1099–1101 | Si está a 3 cm o menos del eje, pasa a ARRIMAR. |
| 1102 | El sentido para correrse: hacia el eje. |
| 1103–1104 | Si el costado está ocupado, pasa a ARRIMAR. |
| 1105–1106 | Se corre de lado y `w` mantiene el rumbo. |

### 5.4.11 ARRIMAR y LLEGO

**Idea general.** A 0,65 m, el ArUco casi sale de la foto. Entonces el robot avanza recto hasta la pared, a 100 mm/s. Mientras ve el ArUco, lo mantiene centrado.

El robot se detiene de dos formas. Si los IR de la Teensy lo frenan frente a la pared, el robot llegó (líneas 483–485). Si los IR no lo frenan, el robot se detiene al recorrer 0,45 m, según la estima.

`Navegacion/navegacion.py`, líneas 622–629:
```python
 622  def arrimar(self, t, aruco):
 623      """28 nov: derecho hasta la pared. Si los IR no lo frenan antes, para al recorrer D_ARRIMAR_M."""
 624      recorrido = self.distA(self.inicioArrimar)
 625      if recorrido >= D_ARRIMAR_M:
 626          self.cambiar("LLEGO", t, f"parqueado por estima ({recorrido:.2f} m despues de alinearse)")
 627          return 0, 0, 0
 628      w = limitar(K_AR_W * aruco["ang"], W_AR_MAX) if aruco is not None else 0   # centrado mientras lo vea
 629      return V_ARRIMAR, 0, w
```

| Línea | Qué hace |
|---|---|
| 624 | Mide cuánto avanzó desde el inicio de ARRIMAR. |
| 625–627 | Si avanzó 0,45 m, pasa a LLEGO. |
| 628 | Si ve el ArUco, w = 1 · ángulo (máximo 20 °/s). |
| 629 | Avanza a 100 mm/s. |

### 5.4.12 El mapa (`--mapa pista`)

**Idea general.** El mapa tiene las posiciones aproximadas de las cinco parejas y del ArUco, medidas en la corrida del 30 nov. El mapa es solo una guía. Dice hacia dónde explorar, hacia qué lado buscar y si un pedazo o una pareja lejana sirven.

El mapa no corrige la estima, y no decide qué pareja se cruza. La cámara decide.

`Navegacion/navegacion.py`, líneas 185–186, 717–722:
```python
 185       "pista": {"parejas": [(3.05, -0.23), (3.86, -5.03), (5.39, -7.02), (8.49, -3.92), (12.40, -3.28)],
 186                 "base": (16.04, -3.83)}}
     ...
 717  def objetivoMapa(self):
 718      """28 nov: la siguiente pareja (o la base) segun el mapa aproximado; None sin --mapa."""
 719      if self.mapa is None:
 720          return None
 721      k = len(self.cruzadas)
 722      return self.enMarco(self.mapa["parejas"][k] if k < min(len(self.mapa["parejas"]), self.nParejas) else self.mapa["base"])
```

| Línea | Qué hace |
|---|---|
| 185–186 | El mapa `pista`: las cinco parejas y la base, en metros, en el marco del inicio. |
| 719–720 | Sin `--mapa`, no hay objetivo. |
| 721 | `k`: el número de parejas cruzadas. |
| 722 | El objetivo es la pareja `k` del mapa. Después de la última, es la base. |

> **NOTA:** Con lluvia, el mapa empieza en la pareja 2 (`enMarco()`, líneas 724–735). La presentación usa `--mapa pista`, sin lluvia.

### 5.4.13 Las velocidades de `--rapido`

`Navegacion/navegacion.py`, líneas 220–226:
```python
 220  RAPIDO = {"V_CONOS": 180, "V_CONOS_CERCA": 130, "V_AR_MAX": 150, "K_AR_VX": 450, "W_BUSCAR": 60, "V_LADO": 120}
 221  V_DEAMBULAR_RAPIDO = 180   # comportamientos.V_MAX_MM_S (EXPLORAR e IR_HACIA_PAREJA), era 150
 222
 223
 224  def aplicarRapido():
 225      globals().update(RAPIDO)
 226      comportamientos.V_MAX_MM_S = V_DEAMBULAR_RAPIDO
```

| Línea | Qué hace |
|---|---|
| 220 | Las velocidades nuevas: CONOS 180 y 130 mm/s, ACOPLAR 150 mm/s, BUSCAR 60 °/s y de lado 120 mm/s. |
| 221 | DEAMBULAR avanza a 180 mm/s. |
| 224–226 | `aplicarRapido()` cambia los valores de las constantes. |

180 mm/s es el límite de la Teensy: 6 rad/s por rueda × 0,030 m (capítulo 2). ARRIMAR y los umbrales de MIEDO no cambian.

## 5.5 Procedimiento: cómo explicar el capítulo 5

1. Muestre el diagrama de estados de la sección 5.3.
2. Diga: «El robot sigue lo que ve la cámara. El mapa y la estima solo son guías».
3. Abra `navegacion.py` en la línea 477 (`paso`).
4. Diga: «Si la Teensy se detiene, cualquier estado pasa a ESPERA. Al volver, sigue donde iba».
5. Abra la línea 1174. Diga: «Las transiciones van en orden de prioridad: primero el obstáculo, después la pareja».
6. Abra la línea 463. Diga: «El punto de cruce está 35 cm después del centro de la pareja».
7. Abra la línea 1285. Diga: «En CONOS, el giro es proporcional al ángulo de la pareja».
8. Abra la línea 1017. Diga: «BUSCAR gira 30°, mira quieto 0,4 s y repite».
9. Abra la línea 815. Diga: «ALINEAR gira paralelo al eje y se corre de lado: aprovecha el mecanum».

> **PRECAUCIÓN:** No diga que el mapa decide la ruta. El mapa solo dice hacia dónde buscar. La cámara decide qué pareja se cruza.

10. Abra la línea 590. Diga: «ACOPLAR usa dos controles proporcionales: distancia y ángulo».
11. Abra la línea 1080. Diga: «CENTRAR calcula con la asimetría el ángulo con la pared y se corre al eje».
12. Abra la línea 622. Diga: «ARRIMAR avanza hasta que los IR lo frenan, o 0,45 m».

## 5.6 Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Cómo sabe que cruzó una pareja? | Por la estima: pasó el punto que está 35 cm después del centro (`cruzo()`, líneas 471–475). |
| ¿Cómo no vuelve a cruzar la misma pareja? | Guarda el centro de cada pareja cruzada. Los conos a menos de 0,8 m de esos centros no cuentan (capítulo 4). |
| ¿Qué hace si no ve nada? | EXPLORAR 3 s, BUSCAR una vuelta completa y otra vez EXPLORAR hacia donde dice el mapa. |
| ¿Por qué BUSCAR gira a tramos? | Con el giro continuo, la foto sale movida y casi no forma parejas. Quieto 0,4 s, la foto sale nítida. |
| ¿Para qué sirve ALINEAR? | En la puerta del F3-03, el robot llegaba con 45° a 55° de inclinación y tocaba los conos. |
| ¿Qué pasa si alguien para el robot con el botón? | La máquina pasa a ESPERA. Con el botón otra vez, sigue hacia la misma pareja (líneas 486–487). |
| ¿Por qué el robot se detiene a 0,65 m del ArUco? | Más cerca, el ArUco sale por arriba de la foto. Después, ARRIMAR avanza recto hasta la pared. |
| ¿Cómo sabe que llegó? | Los IR de la Teensy lo frenan frente a la pared, o recorre 0,45 m en ARRIMAR. |
| ¿Por qué un obstáculo en CONOS solo cuenta 30 cm antes de la pareja? | Los conos también aparecen en la matriz. Sin esta regla, el robot tenía miedo de los conos de la pareja. |
