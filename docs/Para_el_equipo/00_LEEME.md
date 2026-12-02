# Documentos para el equipo (26 nov – 1 dic)

**Para entender cómo funciona hoy el robot, empiecen por el [documento 8](08_Version_final.md):** qué hace cada parte, el comando de la presentación, los estados y las reglas que salieron de las pruebas. El [documento 9](09_Cambios_y_pruebas_del_30nov.md) cuenta las pruebas del 30 nov en el F3-03 y en la casa, y por qué se cambió cada cosa. Los documentos 1 a 7 son la historia hasta el 28 nov.

**Para explicar el código en la presentación:** la carpeta [`Version_simple/`](Version_simple/0_LEEME.md) tiene cinco documentos cortos (ciclo principal, Teensy, IdeaBoard y Tarea 8, visión y máquina de estados), con el código y sus números de línea (versión del 1 dic).

**Para entender el código a fondo:** la carpeta [`Version_STE/`](Version_STE/0_LEEME.md) es un manual en formato STE con los mismos temas: términos, idea general en prosa, código con números de línea y una tabla que explica cada línea.

**Para explicar una corrida real:** [`Corrida_30nov_1701/`](Corrida_30nov_1701/Corrida_30nov_1701.md) sigue paso a paso la última corrida del 30 nov (la de las 17:01), con el mapa del recorrido, las 30 fotos del registro y el motivo de cada cambio de estado.

**Para repasar antes de la presentación:** [`Resumen_presentacion/`](Resumen_presentacion/Resumen_presentacion.md) junta lo más importante de los capítulos STE, el diagrama de la máquina de estados y la corrida del 30 nov. La carpeta `Word/` tiene el resumen, la corrida y los capítulos STE en Word para imprimir.

| # | Archivo | De qué trata | Le interesa sobre todo a |
|---|---|---|---|
| 1 | `01_Locomocion_y_baterias.md` | El movimiento, la batería 2S y cómo se logró moverse de lado | todos; Daniel por el control |
| 2 | `02_Vision.md` | Cómo la cámara encuentra los conos, las parejas y el ArUco (y la asimetría del ArUco) | todos; César |
| 3 | `03_Maquina_de_estados.md` | La máquina de estados hasta el 28 nov, en detalle (ciclo principal, MIEDO, estima) | todos |
| 4 | `04_Cambios_al_codigo_de_Cesar_y_Daniel.md` | Qué se cambió de sus códigos y qué se usó de sus máquinas de estados | César y Daniel |
| 5 | `05_Pruebas_del_27nov.md` | Las primeras pruebas de la navegación en el robot | todos |
| 6 | [Cambios de la máquina de estados](06_Cambios_maquina_de_estados.md) | Los estados de avance y la salida de César (`--salida`) | todos |
| 7 | [Cambios y pruebas del 28 nov](07_Cambios_y_pruebas_del_28nov.md) | Batería 2S, búsqueda por tramos, giros y mapa, cono suelto y pedazos, ARRIMAR; recorridos desde la puerta del F3-03 | todos |
| 8 | [**Versión final**](08_Version_final.md) | **Cómo funciona hoy:** comando de la presentación, estados, reglas, ALINEAR, CENTRAR, lluvia | **todos, primero este** |
| 9 | [Cambios y pruebas del 30 nov](09_Cambios_y_pruebas_del_30nov.md) | Ruta completa desde la rampa, mapa corregido, alinearse, centrarse, velocidad y la puerta | todos |

## Sobre el código

- **La versión final (1 dic) está en el repo**, en el espejo de OneDrive (`Proyecto/GitHub/Robotica-II-Robot-Mecanum/`) y en la Pi.
- Dónde está cada cosa:
  - `Locomocion_Final/`: Teensy (movimiento). El programa grabado es `30nov_lado_b` (contesta `VERSION?`).
  - `Percepcion/`: IdeaBoard (sensores y matriz de distancias).
  - `Navegacion/`: Raspberry Pi (`navegacion.py`, `vision.py`, `comportamientos.py`, `parejas.py`). Pruebas: `python -m unittest discover -s Navegacion` (64 pruebas).
  - `Vision/calibrar_naranja.py`: herramienta para ajustar el color naranja con la cámara.
- Los números de línea que salen en los documentos 1 a 7 son de versiones viejas. Busquen por el nombre de la función o de la constante.

## Para la presentación

1. Cargar la batería 2S (no bajar de 6,6 V) y el power bank de la Pi.
2. Revisar el cartón de visera de los IR: con sol en la rampa, el IR1 marcaba obstáculo y la Teensy no dejaba arrancar (`ARRANQUE,BLOQUEADO`).
3. Poner el robot ~3,1 m antes de la pareja de la rampa, mirándola de frente.
4. Correr el comando del documento 8 por SSH con `nohup` o `tmux`, sin `--ver`, y apretar el pulsador del robot.
5. Pedir que nadie se pare en el camino.
6. Grabar video y medir con cinta, al final, cuánto quedó del frente del robot a la pared y del centro del ArUco.

## Fechas

- **Presentación:** miércoles 2 dic, en el laboratorio F3-03, de 8:30 a 12:00. No hay hora fija para cada subgrupo.
- **Informe y video:** viernes 4 dic.
