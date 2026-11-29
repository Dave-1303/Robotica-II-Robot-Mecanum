# Documentos para el equipo (26–28 nov)

Para ponerse al día, empiecen por el [documento 7](07_Cambios_y_pruebas_del_28nov.md): los cambios y las pruebas del 28 nov, con la versión que llegó sola desde la puerta del F3-03. El 6 explica los estados de avance que agregó César. Los documentos 1 a 5 recogen el contexto y las pruebas de los días 26 y 27.

| # | Archivo | De qué trata | Le interesa sobre todo a |
|---|---|---|---|
| 1 | `01_Locomocion_y_baterias.md` | Qué funciona del movimiento, por qué de lado no, el plan B y el plan con baterías | todos; Daniel por el control |
| 2 | `02_Vision.md` | Cómo la cámara encuentra los conos, las parejas y el ArUco | todos; César |
| 3 | `03_Maquina_de_estados.md` | La máquina de estados del proyecto, estado por estado, y cómo se ubica el robot en el recorrido (el «mapeo») | todos |
| 4 | `04_Cambios_al_codigo_de_Cesar_y_Daniel.md` | Qué se cambió de sus códigos y qué se usó de sus máquinas de estados | César y Daniel |
| 5 | `05_Pruebas_del_27nov.md` | Las primeras pruebas de la navegación en el robot: recorrido, obstáculos, lo que falló y cómo se arregló | todos |
| 6 | [Cambios de la máquina de estados](06_Cambios_maquina_de_estados.md) | Cómo reconocer el objetivo de avance, interpretar una búsqueda y verificar el resultado en la terminal | todos |
| 7 | [Cambios y pruebas del 28 nov](07_Cambios_y_pruebas_del_28nov.md) | Batería 2S, búsqueda por tramos, giros y mapa, cono suelto y pedazos, ArUco y ARRIMAR; los cuatro recorridos completos en el F3-03 | todos |

## Sobre el código

- Los números de línea son de los archivos al **27 nov** (en la tarde). Si alguien cambia un archivo, las líneas se corren.
- El 26 nov se subieron al repo la carpeta `Navegacion/`, `Vision/calibrar_naranja.py` y las versiones actuales de `Locomocion_Final.ino` y de `Percepcion/`, junto con estos documentos (en `docs/Para_el_equipo/`).
- El 27 nov se subieron el plan B, la opción `--ver` y la regla de los conos cortados (commit `79fa022`). El cambio de MIEDO del 27 nov en la tarde (50/60 cm y el frente de dos matrices) ya está en el repo.
- El 28 nov se subió la versión que llegó sola desde la puerta del F3-03 (commit `25886c7`: `navegacion.py`, `vision.py`, `test_navegacion.py` y `Locomocion_Final.ino` con la batería 2S), junto con estos documentos. **La versión para la ruta completa desde la rampa todavía no está en el repo:** se prueba el lunes 30 nov.
- Dónde está cada cosa:
  - `Locomocion_Final/`: Teensy (movimiento).
  - `Percepcion/`: IdeaBoard (sensores y matriz de distancias).
  - `Navegacion/`: Raspberry Pi (`vision.py`, `comportamientos.py`, `navegacion.py`).
  - `Vision/calibrar_naranja.py`: herramienta para ajustar el color naranja con la cámara.

## Decisiones para la reunión

1. **Movimiento de lado.** Hoy el robot no arranca de lado. ¿Plan B (no usar movimiento lateral), batería nueva de 7,4 V, o las dos? Propuesta: el plan B ya y la batería si da tiempo de probarla bien (ver documento 1). **27 nov:** el plan B ya está hecho y probado en la casa; la batería falta comprarla.
2. **Máquina de estados.** ¿Se queda la del documento 3 (ESPERA, DEAMBULAR, MIEDO, CONOS, ACOPLAR, LLEGÓ)? ¿Hace falta un estado ESCAPE? Hoy los IR de la Teensy ya frenan el robot si algo queda a pocos centímetros.
3. **Tipo de mapeo.** Lo que hay: una ruta de puntos sacada del croquis, la posición por estima (encoders) y correcciones con las parejas de conos (documento 3, sección «Cómo se ubica el robot»). ¿Se queda así?
4. **Qué medir y probar en el laboratorio F3-03 (viernes o sábado).** Según el correo del profe, ahí ya están los conos, las cajas de obstáculos y el ArUco que se van a usar, y se puede ir a probar el robot antes:
   - dónde está cada pareja de conos y la base;
   - el ArUco de la base: tomarle fotos con la cámara del robot, medir el lado del cuadro negro y ver qué ID detecta OpenCV;
   - el color naranja con la luz del laboratorio y del pasillo.
   
   Los conos no hace falta medirlos: los que tiene David son los del profe, prestados (24 cm de alto), y son los mismos de la presentación.
5. **Quién hace qué** de aquí a la presentación y al informe y el video.

## Fechas

- **Presentación:** miércoles 2 dic, en el laboratorio F3-03, de 8:30 a 12:00. No hay hora fija para cada subgrupo; se presenta cuando el grupo quiera dentro de ese rato.
- **Informe y video:** viernes 4 dic.
- Los asistentes de los laboratorios están hasta la semana 18.
