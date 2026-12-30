# Validación reproducible

Desde la raíz, en Linux con Python 3.12+, Node 24 y npm, ejecuta

```bash
python3 -m unittest -v
python3 -m venv .venv
.venv/bin/python -m pip install . 'mcp>=1.20,<2'
.venv/bin/python check_mcp.py
IK_MCP_COMPACT=1 .venv/bin/python check_mcp.py
cd obsidian
npm ci
npm test
```

El cliente oficial prueba inicialización, descubrimiento y ejecución de recetas en un subproceso. La suite Node usa el plugin compilado con el ejecutable real, SQLite y una simulación DOM del editor. Verifica selección, búsqueda, previsualización, conflicto, inserción, aislamiento de carpeta, cambio de ruta y retirada. Las pruebas Python incluyen un gateway HTTP simulado. No se han ejecutado modelos reales en esta versión.

El conjunto evidence/0.3.0.json contiene los resultados temporales de repetir el benchmark de 0.2.0 con la transcripción del mismo vídeo y examples/gamedev.json. Las doce consultas son de regresión. La distribución excluye el contenido de la transcripción. El ensayo de frames usó vídeo sintético y un TXT temporizado con una referencia visual.

## Aceptación aún pendiente en Obsidian real

| Prueba | Criterio observable |
|---|---|
| Carga | Al activar el plugin se ven nueve comandos y el icono. Al desactivarlo se retiran. |
| Selección | Una selección con MCP y skills devuelve el pasaje de 01:12 del SRT de ejemplo. |
| Confirmación | Antes de confirmar el buffer sigue intacto. Después se añade una sola cita, que se puede deshacer. |
| Conflicto | Si cambia el contenido, destino o vista mientras se revisa, se aborta la inserción. |
| Bases | La vista muestra las fichas creadas, preserva sus datos y no reemplaza ficheros existentes. |
| Reproducción | Con vídeo local y subtítulos correspondientes, cada botón salta al segundo correcto y se mueve el resaltado. |
| Privacidad | Ninguna nota ajena a la carpeta autorizada aparece en recall. Al retirar las notas dejan de estar disponibles. |
| Agente | Con la misma ruta IK_HOME, una propuesta MCP en perfil curate aparece en la revisión del plugin sin cambios previos en Markdown. |

Registra versión del escritorio, sistema operativo, resultado por fila y evidencia. El build y el DOM simulado no dan por aprobadas estas comprobaciones.
