# Versiones para la presentación (2 dic)

Cada carpeta tiene los cuatro archivos de `Navegacion/` que van en la Pi (`navegacion.py`, `vision.py`, `parejas.py` y `comportamientos.py`) y un `LEEME.txt` con el comando y el md5. La 2 trae además `informe_corrida.py` y `croquis_F3-03.png`: desde el 2 dic arma el informe en PDF de la corrida al salir con Ctrl+C.

| Carpeta | Qué es | `navegacion.py` | `parejas.py` | Comando |
|---|---|---|---|---|
| `1_30nov_1701_funciono` | La de la corrida del 30 nov, 17:01 (perfecta) | `5b374c3d` | `574ed693` | **Sin** `--corregir` |
| `2_solo_B` | **La de la presentación:** la final del 1 dic + separación medida + informe en PDF al terminar | `99eebd01` | `968fba76` | Con `--corregir` |
| `3_todos_los_cambios` | Todo lo del 1 dic en la noche (mirar el camino, retroceder, confirmar con los dos conos) | `5f20d777` | `1b4cec31` | Con `--corregir` |

`vision.py` (`9ec51b30`) y `comportamientos.py` (`dc873cae`) son iguales en las tres.

**Para cambiar de versión en la Pi:** copiar los archivos de la carpeta a `~/Navegacion/` y revisar con `md5sum navegacion.py parejas.py`.

**Plan:** mañana se usa la 2. Si choca mucho o hace falta más precisión, la 3. Si algo raro pasa con la 2, la 1 (sin `--corregir`).

En el repo esta carpeta está en `Versiones_presentacion/`. Los `LEEME.txt` nombran el respaldo original, que está en la PC de David (`Proyecto/Respaldos/`) y no en el repo.
