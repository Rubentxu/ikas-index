# Piloto de modelos en CPU

Tres WebM públicos de NASA desde Wikimedia Commons en 240p VP9. Se procesaron archivos locales, sin probar la adquisición de YouTube. No se distribuyen vídeos ni transcripciones.

| Fuente | Fragmentos | Tiempo de carga con voz e índice |
|---|---:|---:|
| [Ask an Astronaut](https://commons.wikimedia.org/wiki/File:Ask_an_Astronaut-_Post_a_Video_Response%21.webm) | 6 | 6,35 s |
| [Desayuno espacial](https://commons.wikimedia.org/wiki/File:Desayuno_espacial.webm) | 63 | 30,60 s |
| [Peanut Butter and Jelly in Space](https://commons.wikimedia.org/wiki/File:Peanut_Butter_and_Jelly_in_Space.webm) | 20 | 7,43 s |

En Linux Python 3.12, con pesos ya descargados, se bloqueó la creación de sockets con seccomp y se comprobó el bloqueo. Se usaron faster-whisper 1.2.1, Base multilingüe int8, PyAV 16.1.0 y MiniLM multilingüe cuantizado en ONNX Runtime. La combinación con PyAV 19.1.0 fallaba al abrir audio. Se desactivó la telemetría de ONNX Runtime. La aplicación normal no incluye el aislamiento de red de este ensayo.

[media.json](media.json) guarda duraciones, huella y primeras tres coincidencias por pregunta. Para repetir, importa los tres ficheros en un índice vacío con los modelos del asistente, ejecuta search con k=3 y repite con IK_ONNX vacío. El primer vídeo esperado en las cuatro consultas positivas es respectivamente Peanut, Ask, Desayuno y Peanut. La búsqueda léxica acertó 0/4 y la híbrida 3/4. El minuto correcto requiere otra comprobación. Solo la cuarta apuntó directamente al pasaje esperado como primer resultado, en 23,8 s. La crema de cacahuete se confundió con la del café. Tras subir el umbral local de 0,35 a 0,45 desapareció el falso positivo sobre Kubernetes. Las dos negativas quedaron vacías. Muestra de ajuste pequeña, sin conjunto independiente.

En otra prueba, llama-server b13368 con Qwen2.5 1.5B Instruct Q4_K_M generó resúmenes de los tres SRT usando IK_SCHEMA=1. Sin restricciones, las entidades mal formadas bloqueaban la carga. No se validó ninguna relación en los tres vídeos. En dos resúmenes respondió en inglés. Una traducción cambió los ingredientes y una respuesta dedujo pan de una negación. Tras separar la interpretación y reordenar el contexto, la pregunta sobre los sándwiches devolvió extractos sin afirmaciones. No se recomienda este modelo para generar notas sin revisión.

[cli.json](cli.json) y [mcp.json](mcp.json) son repeticiones automatizadas de los pilotos sobre la transcripción anterior y las fuentes de ensayo. No representan nuevas sesiones autónomas de agentes.
