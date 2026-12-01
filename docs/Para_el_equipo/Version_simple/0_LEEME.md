# Versión simple: cómo explicar el código (presentación del 2 dic)

Cinco documentos cortos, uno por parte del robot. Cada uno trae el pedazo de código que se usa y las líneas donde está, para poder abrir el archivo y señalarlo. Al final de cada uno hay preguntas que puede hacer el profe, con una respuesta corta.

1. [Quién hace qué y el ciclo principal](1_Arquitectura_y_ciclo.md)
2. [Locomoción: la Teensy](2_Locomocion_Teensy.md)
3. [Percepción: la IdeaBoard, DEAMBULAR y MIEDO](3_Percepcion_y_Tarea8.md)
4. [Visión: conos, parejas y ArUco](4_Vision.md)
5. [La máquina de estados](5_Maquina_de_estados.md)

Los números de línea son de la versión final del 1 dic, la que está en el repo y en la Pi. Si el código cambia, cambian.

| Archivo | md5 (inicio) |
|---|---|
| `Navegacion/navegacion.py` | `eb1044cf` (1 dic) |
| `Navegacion/vision.py` | `9ec51b30` |
| `Navegacion/parejas.py` | `574ed693` |
| `Navegacion/comportamientos.py` | `dc873cae` |
| `Locomocion_Final/Locomocion_Final.ino` | `37892416` (grabado como `30nov_lado_b`) |
| `Locomocion_Final/LocomocionInterrupts.h` | `a02ae5a1` |
| `Percepcion/Percepcion.ino` | `69de6f04` |

## El robot en un minuto

- **Tres placas.** La Teensy mueve las ruedas, la IdeaBoard mide distancias con los sensores y la Raspberry Pi decide, con la cámara y la máquina de estados.
- **Diez veces por segundo** la Pi toma una foto, busca los conos y el ArUco, revisa la matriz de distancias, decide el estado y manda `vx, vy, w`.
- **La Teensy** convierte `vx, vy, w` en la velocidad de cada rueda (cinemática del mecanum) y la sostiene con un PI por rueda.
- **El recorrido:** el robot va a la pareja de conos más cercana que no ha cruzado, la cruza y gira buscando la siguiente. Después de la última busca el ArUco y se estaciona frente a él.
- **Obstáculos:** DEAMBULAR y MIEDO de la Tarea 8 (Braitenberg).
- **Sin IA:** los conos se reconocen por el color, la forma y la distancia entre ellos.

Comando de la presentación:

```bash
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

El detalle y la historia de cada regla están en los documentos 1 a 9 de `Para_el_equipo/`.
