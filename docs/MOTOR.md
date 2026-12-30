# Ikas Index · Motor local

Aplicación independiente para decidir qué vídeos abrir, recuperar pasajes y guardar notas. Python 3.12 o posterior, SQLite y ficheros locales. La CLI y el servidor MCP comparten el mismo SDK. No arranca un servidor web.

## Prueba en un minuto

Desde la carpeta descomprimida, en Bash, sin instalar dependencias ni descargar modelos. Los subtítulos de ejemplo son ficticios.

```bash
(
  export IK_HOME="$(mktemp -d)"
  python3 -m ikas_index load examples/demo.srt
  python3 -m ikas_index ask '¿Qué dijeron sobre MCP y skills?'
  python3 -m ikas_index graph MCP
)
python3 -m unittest -v
```

El primer resultado de la pregunta empieza en 72,5 s. Sin modelos, la ficha contiene el primer fragmento y hasta cuatro extractos adicionales. Las entidades se detectan por mayúsculas, con posibles falsos positivos. La consulta recupera texto por términos y entidades compartidas. Un TXT con marcas de tiempo conserva los inicios. Para exportar SRT se necesita también el fin del último segmento.

## Preparación para YouTube en Linux

Usa vídeos que tengas permiso para procesar. Instala FFmpeg y ffprobe en el PATH. Según la fuente y la versión de yt-dlp, puede hacer falta un runtime JavaScript y los componentes del extractor de YouTube. Consulta [yt-dlp](https://github.com/yt-dlp/yt-dlp). Los paquetes opcionales requieren conexión para su instalación.

```bash
V="$HOME/.local/share/ikas-index/venv"
python3 -m venv "$V"
source "$V/bin/activate"
python -m pip install '.[audio]'
mkdir -p ~/.config/ikas-index
cp -n examples/{models.env,feeds.txt} ~/.config/ikas-index/
ikas-index doctor
```

Prepara una vez los pesos de [faster-whisper](https://github.com/SYSTRAN/faster-whisper) en el mismo usuario. Este comando descarga el modelo si falta. También puedes usar una ruta a un modelo CTranslate2 ya descargado en IK_WHISPER.

```bash
python -c 'from faster_whisper import WhisperModel; WhisperModel("turbo", device="cpu", compute_type="int8")'
```

En ejecución el transcriptor exige pesos locales. Para tu RTX 4060 Ti, prueba IK_DEVICE=cuda e IK_COMPUTE=float16 si tienes las bibliotecas GPU compatibles. Empieza por CPU int8 si compartes la gráfica con el LLM. No se ha medido el rendimiento en ese equipo. El audio se transcribe en el idioma original. Esta versión no incorpora traducción. Para priorizar subtítulos JSON3 de YouTube antes de Whisper configura IK_SUB_LANG=es o IK_SUB_LANG=en.

## Activar el análisis semántico

Edita ~/.config/ikas-index/models.env y descomenta IK_CHAT e IK_EMBED con los identificadores reales que sirva tu gateway local. Se pueden usar por separado. Chat requiere POST /v1/chat/completions con response_format json_object. Embeddings requiere POST /v1/embeddings con lotes de textos. IK_TOKEN es opcional. Usa valores sin espacios ni expansiones de shell. Protege el fichero si contiene un token.

```bash
set -a
source ~/.config/ikas-index/models.env
set +a
ikas-index ingest 'https://www.youtube.com/watch?v=ID_DEL_VIDEO'
ikas-index list
ikas-index ask '¿Qué dijeron sobre MCP y skills?' -k 5
ikas-index search 'herramientas' -k 3
ikas-index graph MCP
```

Sustituye la URL por un vídeo individual. El único destino admitido para inferencia es HTTP en 127.0.0.1 o [::1], sin redirecciones ni proxy del entorno. Configura el gateway para que nunca derive peticiones a la nube. YouTube requiere red. Con transcripciones importadas y modelos preparados puedes trabajar desconectado. doctor comprueba presencia de ejecutables y configuración, sin verificar pesos, CUDA o disponibilidad del gateway.

## Del índice a los apuntes

```bash
ikas-index load charla.srt --title 'Charla' --channel 'Equipo'
ID='sustituye-por-el-id-de-list'
ikas-index show "$ID"
ikas-index fragments "$ID"
ikas-index srt "$ID" > charla-exportada.srt
ikas-index note "$ID" > "$ID.md"
ikas-index rebuild "$ID"
```

load acepta --url con la URL canónica del vídeo para enlazar los segundos. La nota Markdown contiene frontmatter y wikilinks. Guarda la salida en tu carpeta de notas de ZenNotes y revisa el contenido generado antes de publicarlo. No hay sincronización mediante API. rebuild reutiliza los fragmentos guardados al cambiar de modelo. Si cambias de encoder, reconstruye las fichas antiguas para recuperar su búsqueda semántica. Los vectores se comparan solo si coincide el nombre del encoder.

## Automatización opcional

Edita ~/.config/ikas-index/feeds.txt. Pon una URL de canal terminada en /videos, playlist o vídeo por línea. Prueba primero en primer plano.

```bash
ikas-index sync ~/.config/ikas-index/feeds.txt --limit 5 --after 20261201 --match 'duration < 3600'
mkdir -p ~/.config/systemd/user
cp -n examples/ikas-index.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ikas-index.timer
journalctl --user -u ikas-index.service
```

El servicio usa los primeros diez elementos de cada fuente, sin filtros por defecto. Ajusta ExecStart para conservar los filtros. El temporizador requiere que el gestor de servicios del usuario esté activo y que el gateway esté disponible. La salida de sync es JSON por línea. Si falla algún vídeo continúa con los demás y devuelve código 1. Por la mañana usa list para ver las últimas fichas primero.

SQLite hace de archivo de procesados. Solo se marca el ID al confirmar la transacción completa. Así se puede reintentar un fallo posterior a la descarga. El MP3 y la transcripción JSON se conservan en IK_HOME (por defecto ~/.local/share/ikas-index) junto a index.db. Reserva espacio y evita dos ingestas simultáneas del mismo vídeo. El índice impide duplicar registros, pero puede repetirse trabajo. Las importaciones nuevas con URL usan el ID de YouTube. Sin URL se usa una huella del contenido y canal. Las filas antiguas con huella no se migran automáticamente.

## SDK y MCP

```python
from ikas_index import Index
index = Index()
try:
    print(index.ask("¿Qué dijeron sobre MCP y skills?", k=4))
finally:
    index.db.close()
```

Ejemplo de configuración para clientes MCP por stdio. Sustituye la ruta absoluta. El cliente debe heredar IK_HOME y las variables de modelos o declararlas en env. El servidor no lee models.env automáticamente.

```json
{"mcpServers":{"ikas-index":{"command":"/home/USUARIO/.local/share/ikas-index/venv/bin/ikas-index","args":["mcp"]}}}
```

Herramientas de consulta disponibles: previews(), locate(question), list, show(id), fragments(id), graph(name), search(question) y ask(question). No se expone descarga, acceso arbitrario a rutas ni ejecución de comandos. Conecta solo clientes de confianza. Un agente remoto podría enviar al exterior los textos recuperados.

## Cómo interpretar las respuestas

El grafo usa el canal de la ficha, menciones por fragmento y relaciones entre entidades. La búsqueda suma cobertura léxica y coseno de vectores normalizados. Desde los tres mejores fragmentos incorpora candidatos que comparten entidades o están a un salto de una relación. El umbral semántico 0,35 es provisional. Los vecinos son pistas y pueden ser irrelevantes. graph limita cada grupo a 100 registros. El índice recorre los fragmentos en memoria en cada consulta, adecuado para probar con colecciones pequeñas.

En ask, source empieza en 1 dentro de sources. El campo n empieza en 0 dentro del vídeo. Se exige que la cita aparezca literalmente en el fragmento. Esto no demuestra que la interpretación sea correcta. Revisa el pasaje antes de reutilizarlo. Si faltan citas válidas se muestran extractos. Los resúmenes y relaciones son inferencias del modelo.

## Encaje con IkasForge

Propuesta para una futura subaplicación de fuentes. Aula o Director pueden consultar por MCP o lanzar la CLI con argumentos separados y consumir JSON. Para una lección conservar id, n, start, end, quote y url junto a la revisión humana. Para fijar una versión de la fuente, archivar además el SRT exportado. No se han modificado IkasForge ni sus proyectos.

## Alcance de las pruebas

La suite usa SQLite real, un proceso MCP por stdio, un SRT de ejemplo y un gateway HTTP simulado. Simula descarga y transcripción al comprobar reintentos. Pendiente validar YouTube, FFmpeg con audio real, pesos Whisper, calidad de modelos, un cliente MCP externo y el timer en el equipo destino.

## Versión 0.2.0 · Caso Stefan 3D AI

Usa la URL individual o la que incluye la lista. ingest conserva solo el ID del vídeo. sync sigue siendo la operación explícita para listas.

```bash
export IK_GLOSSARY="$PWD/examples/gamedev.json"
URL='https://www.youtube.com/watch?v=YKhldkWFodg&list=PLCLsIrPIRTHtK4rLJhxLIGRYGpcik4w8m&index=84'
python3 -m ikas_index inspect "$URL"
python3 -m ikas_index locate 'iluminacion'
python3 -m ikas_index ingest "$URL"
```

Si falla la extracción de metadatos y se puede leer la ficha pública, ingest devuelve preview_only y termina con código 2. sync registra una incidencia. Las fichas se consultan con previews. El lector de capítulos depende del formato HTML de YouTube. Una ficha parcial nunca marca el vídeo como completado. Un fallo posterior al obtener los metadatos puede seguir devolviendo código 1.

Si dispones de una transcripción, guarda el texto con marcas como 1:18 en una línea y el texto en la siguiente, o juntos en la misma línea. Usa una transcripción sin cabeceras ni capítulos intercalados. El último segmento queda con final desconocido. La aplicación no controla tu navegador. En esta evaluación el navegador sirvió como vía de adquisición externa.

```bash
python3 -m ikas_index load transcripcion.txt --url "$URL"
python3 -m ikas_index search 'oclusión ambiental' -k 1
python3 benchmark.py transcripcion.txt
```

El glosario es opcional, de castellano a inglés y específico de gráficos. Exporta una ruta absoluta en el cliente MCP. Para repetir la evaluación sin modelos, elimina IK_CHAT e IK_EMBED del entorno. El script usa una base temporal nueva. La distribución incluye resultados y consultas, sin audio ni subtítulos del autor.

## Modelos locales de 0.5

El asistente prepara Systran/faster-whisper-base y Xenova/paraphrase-multilingual-MiniLM-L12-v2 en el entorno del motor. El paquete básico sigue sin necesitar estas dependencias. Para un entorno propio instala los extras audio y semantic. IK_WHISPER acepta la ruta del modelo CTranslate2. IK_ONNX acepta un directorio con tokenizer.json y model_quantized.onnx de ese MiniLM. IK_EMBED tiene prioridad. IK_ONNX vacío permite comparar con búsqueda léxica si tampoco se configura IK_EMBED. Cada índice guarda la huella del codificador. Reconstruye las fuentes si cambias de modelo.

Para un servidor llama.cpp compatible con JSON Schema, define IK_URL=http://127.0.0.1:8893/v1, IK_CHAT con el alias real e IK_SCHEMA=1. Otros gateways pueden necesitar el valor predeterminado sin esquema estricto. Arranca Obsidian con esas variables si usas el plugin. El modelo de chat se instala por separado. Sin él puedes buscar y citar.

La operación translate toma el ID y el número n que devuelve search. Devuelve la transcripción, los tiempos y la traducción sin escribir en SQLite.

```bash
echo '{"id":"ID_DE_LA_FUENTE","n":0,"language":"español"}' | ikas-index call translate
```
