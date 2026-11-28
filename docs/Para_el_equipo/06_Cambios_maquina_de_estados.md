# Del estado DEAMBULAR a tres estados de avance

Desde el 28 de noviembre, la terminal de la Raspberry Pi muestra **qué objetivo persigue el robot y qué activó el último cambio**. Antes, `DEAMBULAR` podía significar que iba a un punto del croquis, intentaba recuperar una pareja de conos o simplemente avanzaba buscando referencias. Ahora cada objetivo tiene su propio estado. [Cambio en el código](https://github.com/Dave-1303/Robotica-II-Robot-Mecanum/commit/c8c1298176eb96d2d3053c8a8bf9f9696353044c)

| Si ves este estado | Qué está haciendo el robot | Qué observar en la pista |
|---|---|---|
| `AVANZAR_RUTA` | Sigue el punto actual del croquis en el modo ruta. | Al reconocer la puerta prevista entra en `CONOS`. Si llega a menos de 20 cm de su centro estimado sin verla, gira en `BUSCAR`. |
| `EXPLORAR` | Avanza buscando una referencia en el modo `--seguir`. | Una pareja visible dentro del alcance activa `CONOS`. Una pareja recordada activa `IR_HACIA_PAREJA`. Tras 3 s sin referencia pasa a `BUSCAR`. |
| `IR_HACIA_PAREJA` | Se acerca a la posición donde recuerda haber visto una puerta. | La confirma cuando la cámara la sitúa a 4,5 m o menos del robot y a menos de 1 m del centro recordado. Si llega a menos de 20 cm del objetivo sin confirmarla, pasa a `BUSCAR`. |

## Salida normal y salida por lluvia

Coloquen el robot mirando hacia el hueco de la primera puerta en ambas salidas. Elijan el **lado de la segunda puerta visto en el sentido de cruce de la primera**. Desde la carpeta `Navegacion/` de la Pi, ejecuten uno de estos comandos.

```bash
python3 navegacion.py --seguir --salida normal   # segunda puerta a la derecha
python3 navegacion.py --seguir --salida lluvia   # segunda puerta a la izquierda
```

Para revisar la selección con la cámara y los motores quietos, añadan `--seco --ver` desde el escritorio de la Pi. Si copian los archivos a mano, incluyan `parejas.py` junto a `navegacion.py`, `vision.py` y `comportamientos.py`.

1. **Primera puerta.** En `ESPERAR_PUERTA` el robot observa quieto. Compara todas las combinaciones de conos con separación de 30–90 cm y centro a 4,5 m o menos. Acepta centros a ±25° del frente y puertas cuya línea entre conos esté a ±35° de la transversal. Da preferencia a las que tienen un cono a cada lado del eje frontal y elige la más cercana dentro de esa prioridad.
2. **Primer giro.** La primera observación aceptada fija el eje de salida con la perpendicular a la puerta, orientada hacia delante. Tras cruzarla, `BUSCAR_SALIDA` gira en el sitio hacia el lado elegido. Compara los centros respecto al eje que pasa por la primera puerta, incluso mientras gira la cámara. Para la segunda puerta exige más de 20 cm de desplazamiento hacia el lado configurado y elige la candidata más cercana. En cualquiera de las dos elecciones, si las dos mejores candidatas de igual prioridad difieren en distancia por 20 cm o menos, espera otra imagen.
3. **Referencia perdida.** Si el giro de 13 s termina sin una candidata válida, la terminal muestra `ESPERAR_PUERTA` y el comando queda en `0,0,0`. La cámara sigue activa. Durante el seguimiento en `CONOS`, si pierde la referencia a más de 1 m, detiene el avance. Si ya estaba a 1 m o menos, puede terminar el cruce por estima. Si la estima no confirma el cruce, limita ese avance al tiempo previsto para recorrer la última distancia al centro más 35 cm, a 100 mm/s.
4. **Entrega al recorrido habitual.** Tras cruzar la segunda puerta, continúa el modo `--seguir` habitual. `--parejas N` incluye la primera puerta en el total. Con `--parejas 1` pasa a buscar la base después del primer cruce. Para arrancar desde media pista con el comportamiento anterior, usen `--seguir` solo.

La terminal y el CSV identifican el giro con avisos como `BUSCAR_SALIDA <- CONOS | activacion=cruzo pareja 1, salida lluvia: buscar a la izquierda`. Dos recorridos simulados con una puerta distractora llegaron a `LLEGO`, uno por lado. En pista queda verificar que la puerta elegida corresponda a la real y que el eje estimado tolere el error de la cámara. La protección junto al pasto depende de detener el avance cuando falta la referencia visual. El sistema no detecta el borde del pasillo.

## Qué pasa si no encuentra la puerta

En ambos modos, `BUSCAR` gira en el sitio a 30 °/s durante un máximo de 13 s, aproximadamente una vuelta. Si aparece la pareja esperada durante el giro, entra en `CONOS` y trata de cruzarla.

- **En ruta**, si termina el giro dentro de la zona de la puerta sin confirmarla, registra el punto como **omitido** y sigue al siguiente. Si la búsqueda termina lejos de la puerta, **reintenta el mismo punto**.
- **En `--seguir`**, si termina el giro sin una referencia dentro del alcance, vuelve a `EXPLORAR`. Al detectar el ArUco de la base a menos de 3 m sin una pareja candidata, puede pasar a `ACOPLAR`.

También hay una salida por **falta de progreso** en `AVANZAR_RUTA` e `IR_HACIA_PAREJA`. Cada vez que la distancia estimada al objetivo disminuye al menos 10 cm, se reinicia un reloj. Si pasan 8 s sin ese avance, el robot entra en `BUSCAR`. La estima usa los encoders y, si falta su telemetría, puede usar el movimiento ordenado. Para diagnosticar una rueda atascada, revisen también los avisos de la Teensy.

## Cómo leer una corrida en la Pi

La línea de transición muestra primero el estado nuevo, luego el anterior y finalmente la activación. Este ejemplo ilustra una búsqueda de P1 que terminó sin encontrar la puerta.

```text
[10:20:00] BUSCAR <- AVANZAR_RUTA | activacion=zona de P1 alcanzada sin confirmar la puerta
[10:20:13] AVANZAR_RUTA <- BUSCAR | activacion=P1 omitido tras buscar sin confirmar la puerta
```

La palabra `omitido` explica por qué el robot sigue hacia P2. Un cruce confirmado deja el aviso `cruzo P1`. La terminal repite la activación junto al estado aproximadamente cada medio segundo. El archivo `Navegacion/registros/nav_<fecha>.csv` conserva `estado`, `activacion` y los avisos de cada ciclo.

Si aparece `MIEDO`, el robot está esquivando un obstáculo. Cuando se despeja el frente, retoma el avance según el objetivo pendiente. Si la Teensy frena por un IR o por una falla de rueda, la navegación en movimiento pasa a `ESPERA` y ordena `0,0,0`. La activación dice `Teensy detenida`. Busquen el aviso `INTERRUMPIDO,IR,...` o `FALLA,PWM_ALTO_SIN_ENCODER,...` para identificar la causa.

## Qué se probó y qué falta en pista

La batería incluye seis pruebas de los estados de avance y siete de la salida en espejo. Las trece pasaron. Además, en 500 escenas sintéticas el selector habitual eligió la misma pareja que antes del cambio. Las pruebas de estados se pueden repetir desde la raíz del repositorio con este comando.

```bash
python3 -m unittest discover -s Navegacion -v
```

En el robot falta comprobar si **10 cm en 8 s** distingue un bloqueo de un giro lento y si el radio de **20 cm** funciona con el error real de la estima. Para la prueba de puerta omitida, comparen una corrida con la pareja visible en P1 y otra con esa zona vacía. Revisen el aviso antes de pasar a P2 y guarden los dos CSV. [Descripción completa de los estados y comandos para la Pi](03_Maquina_de_estados.md)
