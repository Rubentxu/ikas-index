# Evaluación de Ikas Index 0.2.0

Vídeo YKhldkWFodg de Stefan 3D AI. URL original con lista y posición 84. La página ofreció cinco capítulos en español. El panel del navegador proporcionó 125 segmentos en inglés entre 00:00 y 16:18, con una duración mostrada de 16:20.

## Qué ocurrió

La versión 0.1.0 falló con el almacén de certificados de yt-dlp. El uso del almacén del sistema mantuvo la verificación TLS y dejó ver la petición de inicio de sesión de YouTube. La nueva versión guardó la ficha y devolvió código 2. Se comprobó que la búsqueda de iluminación en ese estado solo daba un salto a 00:48 y que no generaba afirmaciones. La adquisición de la transcripción se hizo por separado desde el panel del navegador. Se importaron sus segmentos en el índice local. No se verificaron descarga de audio, calidad de Whisper, embeddings ni generación con LLM reales.

## Método y resultados

Se fijaron intervalos de interés mediante lectura de los subtítulos. Un acierto exige que el primer resultado empiece dentro del intervalo. Para el control negativo no debe haber resultados. La base anterior recibió SRT con los mismos inicios para separar el problema del formato del de recuperación. El TXT original no conservaba tiempos en 0.1.0. La versión nueva recibió TXT temporizado y el glosario incluido. No se usaron modelos en el ensayo.

| Grupo | 0.1.0 con SRT | 0.2.0 inicial | 0.2.0 final |
|---|---:|---:|---:|
| Seis consultas en español | 1/6 | 6/6 | 6/6 |
| Cinco consultas en inglés | 4/5 | 4/5 | 5/5 |
| Control negativo | 1/1 | 1/1 | 1/1 |

El último ajuste desempata por repetición del término. En la búsqueda sobre bloom, 12:13 ya anuncia el tema, pero 12:29 explica el efecto. El intervalo elegido prioriza la explicación. Los resultados del SDK coincidieron con las doce llamadas de búsqueda MCP por stdio. Los JSON de evidence contienen los tiempos, los criterios y los enlaces. Los identificadores n son índices de segmentos y cambian si la fuente se segmenta de otra forma.

El glosario y el desempate se han ajustado con este caso. Es una prueba de regresión, sin conjunto independiente. Una coincidencia temporal tampoco demuestra que la aplicación pueda sintetizar las 25 recomendaciones. Los subtítulos no capturan las comparaciones visuales. Para medir generalización conviene congelar este glosario, usar vídeos inéditos y puntuar tanto saltos correctos como respuestas sin evidencia.
