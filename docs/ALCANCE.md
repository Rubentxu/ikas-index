# Encaje y decisiones de producto

El punto de partida es 0.3.0. Conservamos la base SQLite y el motor de consultas sin introducir otro servicio ni otro editor. Las tablas de estudio, cola y notas se crean de forma aditiva. El SDK de Obsidian se usa en TypeScript para la interacción con el editor. El núcleo sigue siendo Python.

| Necesidad | Implementación en 0.5.0 | Límite o prueba pendiente |
|---|---|---|
| Captura rápida | Selección de enlace, inspección, cola y archivos locales | Web Clipper puede guardar Markdown en la carpeta autorizada. Sin extensión de navegador propia ni lector RSS. |
| Evitar costes de descarga | Caché, capítulos, preferencia opcional por subtítulos | Sin estimador de costes ni retranscripción selectiva. La autenticación de YouTube puede impedir la adquisición. |
| Vídeo sincronizado | Modal de transcripción, selector de multimedia del vault, salto al pulsar y resaltado por tiempo | Se asocia el archivo manualmente. YouTube se abre por enlace temporal. Sin reproductor remoto embebido. |
| Notas personales | Búsqueda sobre selección, propuestas con destino, inserción por Editor, fichas y Bases | Sin edición automática de notas existentes. Inserción, conflicto y deshacer verificados en escritorio. |
| Índice bidireccional | Markdown → FTS5 dentro de carpeta optativa. Biblioteca → ficha o selección aprobada | Los renombrados se reflejan como baja y alta. No hay fusión automática ni ID persistente de notas movidas. |
| Localizar procedencia | recall, search, enlaces, contexto, fragmentos relacionados | Una coincidencia es un candidato. No demuestra el origen histórico de una nota. |
| Consumo selectivo | playlist con presupuesto, segmentos vistos, descartados y filtro de similitud | Devuelve una lista navegable de hasta 30 candidatos, sin reproducción continua ni clasificación automática de publicidad. |
| Novedad | compare ordena vocabulario compartido y exclusivo. review distingue visto, guardado y oculto | No infiere conocimientos dominados ni contradicciones. |
| Preguntas persistentes | Tareas abiertas con interrogación, listas numeradas, callouts, etiquetas, fechas e identificadores, suscripción y digest de pasajes pendientes | Recálculo bajo demanda. Sin notificaciones push. |
| Síntesis | Resumen, entidades y respuestas con referencias cuando se conecta un modelo | Sin evaluación de actualidad, verificación externa ni combinación automática de conclusiones. |
| Idiomas | Glosario, MiniLM local y traducción de fragmentos con IK_CHAT | La traducción puede cambiar el significado. El glosario de gráficos se evaluó en un vídeo conocido. |
| Escucha | Voz local española del navegador embebido si está disponible | No se ha probado la disponibilidad de voces en Electron. Sin generación de podcast. |
| Repaso | Tarjetas con evidencia y calendario de repaso simple | Sin sincronización Anki ni algoritmo FSRS. |
| Evidencia visual | frames ID ARCHIVO detecta frases indicativas y extrae imágenes puntuales con FFmpeg | No analiza imágenes, no aplica OCR ni distingue cambios de escena. El usuario debe asociar el vídeo correcto. |
| Agentes | Descubrimiento, perfiles, esquemas, recibos, recetas, SDK, CLI y MCP | No hay ejecución de código arbitrario ni aislamiento de workers. No se ha medido el ahorro de tokens. |
| Privacidad y portabilidad | Notas aceptadas en Markdown y persistencia local | Para recuperar anotaciones, tarjetas, colas, modelos de revisión y transcripciones respalda también el índice. Sin reconstrucción total desde Markdown. |

## Documentación primaria consultada

- [Vault](https://docs.obsidian.md/plugins/vault) y [guías de plugins](https://docs.obsidian.md/plugins/releasing/guidelines). La inserción usa el editor de la nota abierta. La creación de fichas usa Vault.create.
- [Comandos de Obsidian](https://docs.obsidian.md/plugins/ui/commands) para acciones de paleta y menú.
- [Sintaxis de Bases](https://obsidian.md/help/bases/syntax) para la vista de fichas.
- [Web Clipper](https://obsidian.md/help/web-clipper) para capturar páginas como notas Markdown.
- [Herramientas MCP](https://modelcontextprotocol.io/specification/latest/server/tools) para descubrimiento y llamadas estructuradas. Se implementa un subconjunto por stdio.

## Límites aún abiertos en 0.4

- Alimentación continua. Hay procesamiento de listas mediante sync y temporizador opcional, sin conector RSS, captura móvil propia ni presupuestos adaptativos de CPU y VRAM.
- Relevancia. La búsqueda de fuentes todavía recorre los fragmentos. La proximidad mitiga cortes de subtítulos pero faltan pruebas con colecciones grandes, recuperación multilingüe sin glosarios y corpus inédito. La detección de novedad no distingue qué ha aprendido el usuario.
- Procedencia. Falta versionado de afirmaciones, detección contrastada de contradicciones y verificación externa de vigencia. El modo de comparación es léxico. Un conflicto de URL ahora deja intactos el original y sus anotaciones.
- Aprendizaje. No están resueltas las listas continuas con duración pedagógica, el resumen audiovisual ni TTS exportable. No se prueban voces locales ni aceleración CUDA.
- Integraciones. Se preserva el alcance centrado en conocimiento personal. No se crean tareas ni asociaciones con repositorios de desarrollo. Bases y el editor siguen siendo la interfaz de la biblioteca.
