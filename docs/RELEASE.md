# Ikas Index 0.4.0

Para instalar en Linux descarga Ikas-Index-0.4.0.zip y SHA256SUMS. No necesitas Node para usar el plugin ya compilado. El paquete de Obsidian por separado requiere instalar el motor. Requisitos básicos de Python 3.12+, venv, pip, SQLite FTS5 y Obsidian de escritorio desde 1.8.7. Versión probada de la aplicación 1.16.2 en Linux bajo Electron de ensayo. No se ha certificado Flatpak.

- El panel Conexión detecta discrepancias y ofrece la configuración MCP de lectura para el índice de la bóveda.
- Añadir admite archivos del vault. Las búsquedas permiten anotar y las listas aceptan un presupuesto de 5, 10, 20, 30 o 60 minutos.
- Se preservan anotaciones al volver a marcar. Los resultados vistos ya no consumen el cupo de las listas pendientes. Las transcripciones distintas con la misma URL producen un conflicto explícito.
- El descubrimiento MCP distingue acceso directo y recetas. Los errores señalan paso y referencia.
- El instalador comprueba componentes, actualiza y restaura la versión anterior. Haz una copia de las notas y el índice antes de actualizar. La restauración del plugin y del motor no restaura el contenido de SQLite.

Consulta docs/INSTALACION.md y docs/PRUEBAS.md dentro del ZIP. La adquisición de audio y los modelos son opcionales. No se incluyen pesos ni una transcripción de terceros.
