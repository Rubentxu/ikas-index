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

## Resultados de 0.4.0

| Prueba | Resultado | Qué se comprobó |
|---|---|---|
| Python | 31/31 | Incluye conflictos, filtros y conservación de anotaciones |
| Plugin compilado con jsdom | 2/2 | Casos repetibles sin Electron |
| Agente CLI y SDK | 10/17 → 17/17 | Misma transcripción y mismos criterios |
| Agente MCP | 23/23 | Cuatro perfiles, cliente oficial 1.29.0 sobre stdio, permisos y contexto |
| Controles adicionales de diagnóstico MCP | 5/5 | Descubrimiento, referencias, pasos inválidos, ID y operación desconocida |
| Vídeo conocido | 12/12 | Regresión histórica con glosario, no una evaluación ciega |

Los dos agentes trabajaron independientemente con bibliotecas temporales. En la versión inicial 23 pruebas MCP pasaban mientras cinco diagnósticos detectaban defectos. Se convirtieron en aserciones. Los datos de antes y después se guardan en evidence/0.4 y excluyen la transcripción. No sumes todas las filas como si fueran casos independientes.

Ejecuta desde la raíz con un intérprete que tenga el cliente oficial mcp instalado. Sin TXT se ejecuta el subconjunto sintético. Con el TXT temporizado del vídeo YKhldkWFodg como argumento adicional se ejecutan las pruebas del corpus original.

```bash
python3 pilots/cli_sdk.py
python3 pilots/mcp_agent.py
```

## Escritorio

Se usó la aplicación Obsidian 1.16.2 de la distribución oficial Linux amd64. SHA-256 del DEB e9423adc37eda5fd60abb335a4c3b5e008c204ec90dfb59b7ab68dc557bcaeaf. El ejecutable nativo falla al crear el socket Unix de instancia única en este entorno. Se cargaron los dos ASAR originales de la distribución con Electron 42.0.0 y pantalla virtual Xvfb en un perfil temporal. El lanzador de ensayo sustituyó la función de bloqueo de instancia única. El servidor de Obsidian CLI no se inició. El editor, el gestor de plugins, las vistas, la API del vault, el reproductor y Bases se ejecutaron en Obsidian, sin mocks. No se prueba la instalación nativa de Obsidian en el escritorio del usuario.

El piloto pilots/obsidian_desktop.py requiere Playwright, mcp, un único escritorio de pruebas ya abierto con CDP en 127.0.0.1:9339 y el plugin activado. Se niega a operar fuera de /tmp/ikvault con marcador .ikas-test-only. Usa exclusivamente un perfil desechable y el índice vacío generado para esa bóveda. No expongas el puerto de depuración fuera del laboratorio. Copia examples/demo.srt al vault, crea Consulta.md con el texto MCP y skills y genera un vídeo sintético en el mismo directorio.

```bash
ffmpeg -f lavfi -i testsrc2=size=320x180:rate=3:duration=140 -c:v libvpx -speed 8 /tmp/ikvault/video.webm
python3 pilots/obsidian_desktop.py
```

El ensayo modifica esa nota de prueba y crea Ikas/Biblioteca.base y una ficha Markdown. Requiere una carpeta Ikas inicialmente ausente. Las capturas se escriben en /tmp/ikshots.

| Recorrido | Evidencia observada |
|---|---|
| Arranque | Diez comandos, coincidencia de versiones, configuración MCP en lectura |
| Importación y búsqueda | Primer pasaje a 72,5 s, anotación recuperada desde Guardados |
| Propuesta de agente | MCP en curación usa el mismo índice. Markdown intacto antes de confirmar |
| Conflicto | Cambio concurrente rechazado, nueva revisión permite insertar y deshacer |
| Reproducción | WebM sintético, salto 01:12 y cambio de resaltado al segmento correcto |
| Biblioteca | Creación y apertura de la ficha en Bases con valor demo |
| Privacidad | Solo la ficha de Ikas se devuelve desde el índice de notas en el caso probado |
| Ciclo de vida | Los comandos desaparecen al desactivar y vuelven al reactivar |

No se han validado YouTube de extremo a extremo, síntesis de voz, modelos reales, otros sistemas operativos o el catálogo comunitario. El modo sin red presupone que los recursos ya están disponibles en local.
