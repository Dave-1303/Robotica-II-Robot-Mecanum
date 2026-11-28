# Del estado DEAMBULAR a tres estados de avance

Desde el 28 de noviembre, la terminal de la Raspberry Pi muestra **qué objetivo persigue el robot y qué activó el último cambio**. Antes, `DEAMBULAR` podía significar que iba a un punto del croquis, intentaba recuperar una pareja de conos o simplemente avanzaba buscando referencias. Ahora cada objetivo tiene su propio estado. [Cambio en el código](https://github.com/Dave-1303/Robotica-II-Robot-Mecanum/commit/c8c1298176eb96d2d3053c8a8bf9f9696353044c)

| Si ves este estado | Qué está haciendo el robot | Qué observar en la pista |
|---|---|---|
| `AVANZAR_RUTA` | Sigue el punto actual del croquis en el modo ruta. | Al reconocer la puerta prevista entra en `CONOS`. Si llega a menos de 20 cm de su centro estimado sin verla, gira en `BUSCAR`. |
| `EXPLORAR` | Avanza buscando una referencia en el modo `--seguir`. | Una pareja visible dentro del alcance activa `CONOS`. Una pareja recordada activa `IR_HACIA_PAREJA`. Tras 3 s sin referencia pasa a `BUSCAR`. |
| `IR_HACIA_PAREJA` | Se acerca a la posición donde recuerda haber visto una puerta. | La confirma cuando la cámara la sitúa a 4,5 m o menos del robot y a menos de 1 m del centro recordado. Si llega a menos de 20 cm del objetivo sin confirmarla, pasa a `BUSCAR`. |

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

Pasaron seis pruebas automáticas y dos recorridos simulados llegaron a `LLEGO`, uno por modo. Las pruebas se pueden repetir desde la raíz del repositorio con este comando.

```bash
python3 -m unittest discover -s Navegacion -v
```

En el robot falta comprobar si **10 cm en 8 s** distingue un bloqueo de un giro lento y si el radio de **20 cm** funciona con el error real de la estima. Para la prueba de puerta omitida, comparen una corrida con la pareja visible en P1 y otra con esa zona vacía. Revisen el aviso antes de pasar a P2 y guarden los dos CSV. [Descripción completa de los estados y comandos para la Pi](03_Maquina_de_estados.md)
