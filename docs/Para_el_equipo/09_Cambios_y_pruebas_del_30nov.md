# 9. Cambios y pruebas del 30 de noviembre

El 30 nov el robot hizo **cinco veces la ruta completa desde la rampa hasta el ArUco sin que nadie lo tocara**: 262, 235, 202, 204 y 220 s. Este documento cuenta qué se probó ese día (en la casa en la mañana y en el F3-03 en la tarde), qué se cambió después de cada corrida y qué dio la simulación, incluidas las rutas de lluvia.

Cómo funciona el robot hoy, sin la historia, está en el [documento 8](08_Version_final.md). Desde el 1 dic todo esto también está en el repo.

## En corto

- La Teensy ya mueve el robot de lado en el piso (antes las ruedas se trababan).
- Se probó esquivar obstáculos de lado y se descartó: de lado el robot no tiene sensores y chocaba con las cajas. El movimiento de lado solo se usa para acomodarse.
- Estados nuevos: **ALINEAR** (se pone de frente a la pareja antes de cruzarla) y **CENTRAR** (se pone en el eje del ArUco antes de arrimarse).
- Opciones nuevas: `--alinear`, `--corregir`, `--centrar` y `--rapido`.
- El mapa de la pista se corrigió con la primera corrida completa.
- Rutas de lluvia: no se pudieron probar en el robot. En la simulación funcionan igual que la ruta normal, con un punto débil en la opción A (ver más abajo).

## En la casa (mañana)

### Movimiento de lado en la Teensy

Mandando solo `vy`, en el piso las ruedas despegaban con mucho PWM, el PI lo bajaba y se volvían a parar: giraban solo el 22–33 % del tiempo y el robot iba a ~25 mm/s pidiendo 80. Al aire sí funcionaba.

**Cambio** (hex `30nov_lado_b`): solo cuando el comando es de lado (|vy| ≥ 20 mm/s y ≥ |vx|), se suma un PWM extra en la prealimentación (`FF_LADO` = 100) y el PI no baja de un piso fijo (`PISO_LADO` = 270, interno). Hacia adelante y girando no cambia nada.

**Resultado:** a 80 mm/s va a +84 / −82 mm/s; a 120 mm/s, a +128 / −130 mm/s. Las ruedas giran el 90–100 % del tiempo y el rumbo no cambia. La Teensy contesta `VERSION?` con `VERSION,30nov_lado_b`, para saber qué programa tiene grabado.

### Esquivar de lado: se probó y se dejó

Se programó ESQUIVAR (`--lado`): con un obstáculo enfrente, en vez de girar (MIEDO), se corre de lado si ese costado está libre. En la simulación iba mejor que MIEDO (19/20 contra 5/20).

En la casa (11:34, `nav_20261130_113444`) se corrió de lado 11 veces en 2 min 21 s, y 6 de ellas terminaron en MIEDO. Chocó con las cajas: los Sharp solo ven desde las esquinas delanteras, así que de lado la mitad de atrás del costado no se ve. **Decisión de David:** el movimiento de lado no se usa para esquivar, solo para acomodarse frente a las parejas y al ArUco. `--lado` sigue en el código, pero no se usa.

### Cambios en ACOPLAR

| Lo que pasó en la casa (11:12, `nav_20261130_111246`) | Cambio | Dónde (`navegacion.py`) |
|---|---|---|
| Una caja tapaba la base de un cono, perdió la pareja y se fue al ArUco sin cruzarla. | Mientras falten parejas, si la recordada está más cerca que el ArUco, va primero a la pareja. | `parejaAntesDelAruco` |
| En ACOPLAR no miraba obstáculos y fue derecho contra las cajas. | En ACOPLAR, con algo a menos de 50 cm que esté al menos 30 cm antes de la pared, entra a MIEDO. La pared misma no cuenta. | `acoplar` |
| Cada vez que el ArUco faltaba en una foto mandaba `0,0,0`, y las ruedas tardaban ~0,7 s en volver a arrancar. | Si el ArUco falta hasta 0,3 s, sigue con el último comando. | `T_HUECO_ARUCO_S` |
| Llegó a la zona de una pareja que había perdido de cerca y no la contó como cruzada; después volvió hacia uno de sus conos. | Si la pareja se perdió en CONOS a 2 m o menos, al llegar a su zona se cuenta como cruzada. | `perdidaDeCerca`, `marcarCruzada` |

## En el F3-03 (tarde)

**Antes de arrancar:** en el punto de partida no arrancaba (`ARRANQUE,BLOQUEADO`). El IR1 marcaba un obstáculo por el sol; se arregló con un cartón de visera.

### Las corridas

Todas con `--seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista`, arrancando ~3,1 m antes de la pareja de la rampa.

| Hora | Registro | Opciones extra | Resultado | Lo que se vio |
|---|---|---|---|---|
| 15:19 | `nav_20261130_151918` | ninguna | Llegó, 262 s | Entró inclinado a la puerta y las ruedas tocaron los conos. En la pareja 4 una caja tapaba un cono y no pasó por el centro. No se acomodó frente al ArUco. |
| 16:10 | `nav_20261130_161023` | `--alinear --centrar` | Llegó, 235 s | Se alineó en la puerta (giró ~42° y se corrió ~0,95 m de lado). CENTRAR: de +10 cm a +2 cm del eje. «Éxito total». |
| 16:25 | `nav_20261130_162532` | `--alinear --centrar --rapido` | Llegó, 202 s | Después de alinearse en la puerta, volvió a apuntar con un cono cortado y tocó un cono. Al entrar chocó con los pies de un compañero (quedan debajo del sensor). |
| 16:31 | `nav_20261130_163131` | igual | Se detuvo con el botón en la pareja 4 | En la puerta quedó ~20° de lado y MIEDO a 15 cm del marco. |
| 16:49 | `nav_20261130_164924` | igual | Llegó, 204 s | Tocó el cono izquierdo de la puerta: quedó ~22 cm a la izquierda del centro. |
| 17:01 | `nav_20261130_170135` | igual | Llegó, 220 s | Perfecta. En la pareja 5 vio una caja al alinearse y fue al eje avanzando y girando. CENTRAR: de +10 a +3 cm. |

### Qué se cambió después de cada corrida

| Corrida | Lo que pasó | Cambio |
|---|---|---|
| 15:19 | El mapa estaba corrido 1,2–1,4 m («a 1.4 m de donde dice el mapa»). | Mapa `pista` corregido con la estima de esa corrida. La pareja 4 sale del mapa lab. |
| 15:19 | En la pareja 4 siguió «un cono entero y un pedazo», la perdió y la contó como cruzada con el centro ~0,6 m antes del real. | Una pareja vista como cono entero y pedazo ya no cuenta como cruzada al llegar a su zona (`conPedazo`). |
| 15:19 | Entró inclinado a la puerta y tocó los conos. | **ALINEAR** (`--alinear`, idea de David): a 1,3 m de la pareja y con más de 15° de diferencia, se detiene, gira hasta quedar perpendicular a la línea de los conos y se corre de lado hasta el eje. |
| 15:19 | Pedido de David | Si en ALINEAR hay una caja a menos de 0,8 m, no se corre de lado: va avanzando y girando a un punto del eje 0,8 m antes de la pareja. |
| 15:19 | No se acomodó frente al ArUco. | Se midió la asimetría del ArUco (siguiente sección) y se hizo **CENTRAR** (`--centrar`). |
| 16:10 | En la puerta se acabaron los 15 s de ALINEAR justo antes de terminar. | Tope de ALINEAR: 20 s. |
| 16:10 | Salió perfecta; siguiente paso, la velocidad. | **`--rapido`**: CONOS 180/130 mm/s, EXPLORAR 180, ACOPLAR hasta 150, BUSCAR 60 °/s y de lado 120 mm/s. ARRIMAR y MIEDO quedan igual. |
| 16:25 y 16:31 | Ya alineado, en CONOS volvía a apuntar con lo que veía de cerca (conos cortados) y se iba hacia un cono. | Si ALINEAR terminó bien, CONOS cruza derecho por el eje que calculó (`cruceAlineado`) y no vuelve a apuntar. Además, de cerca (< 1 m) una vista de «cono entero y pedazo» ya no cambia el centro. |
| 16:49 | Quedó ~22 cm a la izquierda en la puerta. | ALINEAR se corre hasta pasar el eje (antes paraba 4 cm antes) y **`--corregir`**: ya alineado, mira quieto 0,5 s y corrige con la cámara (siguiente sección). |

### La asimetría del ArUco y CENTRAR

Con `prueba_aruco.py` se midió, con el robot quieto a ~0,7 m, la diferencia de tamaño entre el borde izquierdo y el derecho del ArUco (la asimetría). Con las esquinas en píxeles enteros salía escalonada y no servía. Con las esquinas a subpíxel (`CORNER_REFINE_SUBPIX` en `vision.py`) varía solo ±0,0003, y resultó que **no mide cuánto está corrido el robot, sino el ángulo β entre el frente del robot y la perpendicular a la pared**:

> asim − (−0,0013) ≈ 0,064 · sen β / d

Con β y el ángulo del ArUco en la imagen se calcula cuánto está corrido el robot del eje, con ~±2–3 cm de error a 0,7 m. Más detalle en el documento 2.

CENTRAR usa eso: ya alineado a 0,65 m, mira quieto 0,8 s, gira de frente a la pared y se corre de lado hasta el eje. Si está corrido menos de 5 cm, o si hay algo a menos de 0,6 m que no sea la pared (a la derecha del ArUco hay una cerca amarilla), no se corre. En las cuatro corridas con `--centrar` dejó el robot a 2–3 cm del eje.

### La puerta: por qué siempre quedaba a la izquierda

Siempre llega a la puerta por la izquierda y se corre hacia la derecha, así que todos los errores lo dejan a la izquierda:

1. ALINEAR paraba 4 cm antes del eje.
2. Antes del umbral hay una grieta en el concreto y, de lado, las ruedas patinan: la estima cree que se corrió más de lo que se corrió.
3. El centro de la pareja medido de lado a 1,3 m puede estar corrido 10–20 cm.

Con 66 cm entre conos y 26,5 cm de ancho del robot, quedan ~11 cm de margen por lado, así que esos errores juntos alcanzan para tocar un cono.

**`--corregir`** lo resuelve mirando de frente, ya alineado: con los dos conos en la foto, usa el centro de la pareja; con uno solo, pone el centro a media separación de él (desde el 1 dic, la separación que midió al alinearse), hacia el lado al que se venía corriendo. Si está a más de 3 cm, se corre esa distancia (máximo 30 cm) y vuelve a mirar, como mucho 2 veces. **No se pudo probar en el F3-03**; se prueba en la casa.

### Lo que se encontró el 1 dic en los registros

Revisando cuadro por cuadro las alineaciones en la puerta, apareció la causa principal del punto 3. ALINEAR promedia bien la pareja mientras mira quieto. Pero después, mientras gira, la cámara deja de ver el cono derecho y arma la pareja con «un cono entero y un pedazo». Esa vista da la pareja ~20 cm más cerca de lo que está (1,05–1,08 m en vez de ~1,25 m), y el programa la usaba para **reemplazar** el centro que había promediado:

| Corrida | El centro se movió | Al terminar ALINEAR, el robot quedó | Resultado |
|---|---|---|---|
| 16:25 | 19 cm a la izquierda | 23 cm a la izquierda del centro bueno | Tocó un cono |
| 16:49 | 16 cm a la izquierda | 20 cm a la izquierda | Tocó el cono izquierdo |
| 17:01 | 16 cm a la izquierda | 8 cm a la izquierda (corriéndose volvió a ver los dos conos y el centro se arregló) | Perfecta |

**Arreglo (1 dic, aprobado por David):** en ALINEAR, una vista de «cono entero y pedazo» ya no cambia el centro (como ya se hace en CONOS desde las 16:25). Las vistas de la pareja entera sí lo siguen cambiando, porque mientras se corre de lado sirven para corregir lo que patina: si se ignoran todas, en la simulación con patinaje y cajas bajó de 15/20 a 1/20.

En la simulación, con conos que solo se ven enteros desde 3–4,5 m, el arreglo sube la ruta sin lluvia de 11/20 a 20/20 y la lluvia B de 11/20 a 20/20 (lluvia A, de 2/20 a 3/20). En los demás casos (conos enteros, patinaje, cajas, la casa) da exactamente lo mismo que antes. Pruebas: 64 pasan (1 nueva). `navegacion.py` md5 `eb1044cf`; la versión de antes está en `Proyecto/Respaldos/2026-12-01_antes_centro_alinear/`.

**Idea de David (sin programar):** si al confirmar con la cámara se ve un solo cono, retroceder un poco (máximo ~25 cm, porque detrás de la puerta hay un desnivel al zacate) hasta ver los dos. En los registros, a ~1 m de la pareja la cámara ve los dos conos si el robot está a menos de ~18 cm del centro; retrocediendo 25 cm, hasta ~32 cm. Con el arreglo el robot ya debería quedar a menos de 18 cm, así que se deja para después: se programa solo si en la prueba de la casa el aviso dice «la cámara ve un cono».

## Simulación

La simulación (en la PC, no está en el repo) corre el mismo `navegacion.py` con un robot y una cámara imitados. Desde el 30 nov incluye lo que se vio en las pruebas: el ArUco que falta en algunas fotos, las ruedas que tardan en arrancar después de un `0,0,0`, la asimetría del ArUco como se midió, cajas en el camino y, si se pide, que de lado el robot solo se mueva el 65 % de lo que cree (la grieta). **No tiene paredes** ni imagen movida por la velocidad.

20 corridas por caso:

| Caso | Versión de las 17:01 | Versión final (`--corregir`) |
|---|---|---|
| F3-03 con parejas inclinadas y patinaje de lado | 15/20, 15 roces de cono | 20/20, 0 roces |
| Ruta completa sin lluvia | 20/20, 178 s | 20/20, 180 s, 0 roces |
| Lluvia A | 19/20, 181 s, 2 roces | 19/20, 184 s, 0 roces |
| Lluvia B | 20/20, 205 s | 20/20, 207 s, 0 roces |
| Sin lluvia, con patinaje y cajas antes de las parejas 4 y 5 | 5/20, 23 roces | 15/20, 0 roces |
| Lluvia A, igual | 3/20, 33 roces | 15/20, 4 roces |
| Lluvia B, igual | 2/20, 22 roces | 12/20, 5 roces |

Con cajas justo enfrente de las parejas falla igual en las tres rutas: se queda en MIEDO dando vueltas en el laboratorio hasta el tope de 300 s. En el F3-03 real eso no pasó en ninguna de las cinco corridas.

## Rutas de lluvia

**Qué tienen:** el mismo código y las mismas opciones que la ruta normal. El mapa es el de la pista corregido, «colgado» de la pareja 2: cuando el robot la cruza, el mapa se pone donde de verdad la cruzó. Antes de la pareja 2 no hay mapa y el robot se guía solo con los giros. Desde la pareja 2, todo es igual que sin lluvia.

```bash
cd ~/Navegacion
# A: pasillo largo frente a la rampa, mirando hacia la rampa
python3 navegacion.py --seguir --parejas 5 --giros izq,izq,izq,der,der --mapa lluviaA --alinear --corregir --centrar --rapido
# B: pasillo a la izquierda de la rampa, en línea con la pareja 2, mirándola
python3 navegacion.py --seguir --parejas 5 --giros izq,izq,izq,der,der --mapa lluviaB --alinear --corregir --centrar --rapido
```

**Simulación:** si los conos se ven enteros como en el F3-03, A y B llegan igual que la ruta normal (tabla de arriba). Se probó también el caso difícil: conos que solo se ven enteros desde 3–4,5 m y de más lejos solo a pedazos (en las corridas reales el robot vio el primer cono entero a 3–4,4 m):

| Ruta | Antes del arreglo del 1 dic | Con el arreglo |
|---|---|---|
| Sin lluvia | 11/20 | 20/20 |
| Lluvia A | 2/20 | 3/20 |
| Lluvia B | 11/20 | 20/20 |

Antes del arreglo, sin lluvia y en B fallaba la puerta del F3-03: ALINEAR quedaba corrido y el robot pasaba por fuera de la pareja, el mismo error de los registros reales (ver «Lo que se encontró el 1 dic»).

**El punto débil es la opción A.** Después de cruzar su pareja, el robot gira a la izquierda para buscar la pareja 2, que en la simulación queda a ~5 m. Si de tan lejos solo ve pedazos, no la encuentra: sin mapa no sabe cuál pedazo seguir y se queda buscando. En B no pasa, porque la pareja 2 está derecho al frente.

**Recomendación:** si llueve, pedirle al profe la opción B. Si tiene que ser la A, preguntarle también por la zanja del pasillo, que las ruedas mecanum no pueden cruzar.

## Cómo se corre

```bash
cd ~/Navegacion
# presentación (sin lluvia)
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
# prueba de --corregir en la casa (una pareja y el ArUco)
python3 navegacion.py --seguir --parejas 1 --alinear --corregir --ver
```

Necesita la Teensy con `30nov_lado_b`. Antes de correr, revisar que la Pi tenga la versión final: `md5sum navegacion.py parejas.py` tiene que dar `75e5f5e7` y `968fba76`.

**Registros (1 dic, noche):** cada corrida guarda su propia carpeta, `registros/nav_AAAAMMDD_HHMMSS/`, con el CSV, las fotos y `nav_AAAAMMDD_HHMMSS_terminal.txt`. Ese archivo es una copia de todo lo que sale en la terminal, con el comando en la primera línea; si el programa se cae, también guarda el error. Solo cambiaron las líneas 1409–1411 y 1417 de `navegacion.py`, y se agregó la clase `Salida` al final, así que los números de línea de los documentos siguen iguales. Los registros viejos se ordenan con `python3 ordenar_registros.py --mover` (sin `--mover` solo muestra lo que haría).

**Separación medida (1 dic, noche):** el instructivo dice 50 cm entre conos y en el F3-03 se midieron 66 cm. `parejas.py` ahora devuelve la separación de cada pareja y ALINEAR guarda la que ve mientras mira quieto; `--corregir` usa esa en lugar de los 66 cm fijos. Con 66 cm fijos y conos a 50 cm, el centro con un solo cono quedaba 8 cm corrido. Los números de línea no cambiaron.

**Versiones (1 dic, noche):** `Proyecto/Versiones_presentacion/` (en el repo, `Versiones_presentacion/`) tiene tres carpetas listas para copiar a la Pi: la del 30 nov a las 17:01, la de la presentación (esta) y una con todos los cambios de la noche (mirar el camino antes de moverse, retroceder si no cabe y confirmar con los dos conos). Cada una trae su comando y su md5.

## Pruebas en la PC

`python -m unittest discover -s Navegacion`: 64 pruebas pasan (1 se salta). Las nuevas revisan, entre otras cosas, ACOPLAR con obstáculos, la pareja perdida de cerca, ALINEAR (con y sin caja cerca), CENTRAR, `--rapido`, el cruce alineado, `--corregir` y que en ALINEAR un cono y pedazo no cambie el centro.

## Lo que falta

- [ ] Probar `--alinear --corregir` en la casa (1–2 dic), ya con el arreglo del centro. Fijarse si el aviso dice «la cámara ve los dos conos» o «un cono». Si `--corregir` da problemas, se quita la opción.
- [ ] Copiar la versión final a la Pi y revisar el md5.
- [ ] Rutas de lluvia: solo probadas en la simulación.
- [ ] Medir en la presentación, en LLEGO, cuánto queda del frente a la pared y cuánto está corrido del centro del ArUco (para el informe).
- [x] Subir la versión final y estos documentos al repo (1 dic).
