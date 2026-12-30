# Ikas Index 0.5.0

Biblioteca local consultable desde Obsidian, CLI, SDK Python y MCP. Guarda las fuentes en SQLite. Elige qué fragmentos pasan a tus notas. Los agentes pueden preparar propuestas y el usuario decide qué insertar.

[Guía de instalación y actualización](docs/INSTALACION.md) · [Qué funciona y qué falta](docs/ALCANCE.md) · [Resultados de escritorio y agentes](docs/PRUEBAS.md)

## Instalación en Linux

Descomprime **Ikas-Index-0.5.0.zip** y abre **Instalar.py** con Python 3 y Tk. Elige la carpeta de tus notas y pulsa **Instalar o actualizar**. El modo básico funciona sin red. La casilla opcional instala Whisper Base y MiniLM para importar multimedia local y buscar entre idiomas. Para generar resúmenes o traducciones hace falta configurar por separado un modelo de conversación local. [Resultados y límites de los modelos](evidence/0.5/README.md).

### Instalación por terminal

Necesitas Python 3.12 o posterior con venv, SQLite con FTS5 y Obsidian de escritorio 1.8.7 o posterior. Prueba primero en un vault de ensayo. Desde la distribución descomprimida, en la carpeta que contiene este README, ejecuta

```bash
bash install.sh "/ruta/absoluta/al/vault"
bash install.sh --check "/ruta/absoluta/al/vault"
```

El instalador usa el entorno dedicado de ~/.local/share/ikas-index/venv, instala la rueda local y copia tres ficheros en .obsidian/plugins/ikas-index. Si ya hay un plugin en esa ruta se detiene. Desde un clon Git se construye el paquete desde el código fuente con setuptools y wheel. Para una versión anterior usa --update antes de la ruta. Para restaurarla usa --rollback. No activa plugins ni cambia las políticas de Obsidian. En Flatpak el proceso debe tener permiso para acceder al ejecutable y al índice. El funcionamiento bajo Flatpak está pendiente de validación.

1. Abre los ajustes de Obsidian, activa Ikas Index en los plugins de la comunidad y comprueba la ruta del ejecutable. El índice por defecto es privado para ese vault. Abre **Conexión** para comprobar la versión y copiar la configuración MCP de lectura. Para compartir el índice con la CLI usa la misma ruta en IK_HOME.
2. En la paleta elige **Ikas Index → Añadir fuente**. Deja vacía la URL e importa la ruta absoluta de examples/demo.srt. Abre una nota Markdown y selecciona «MCP y skills».
3. En el menú contextual elige **Buscar en Ikas Index**. El resultado esperado empieza en 01:12. Pulsa **Citar**, revisa el texto y confirma el destino. Si modificas la nota durante la revisión, el plugin rechaza la inserción. Para deshacer usa la acción normal del editor.
4. En **Biblioteca** puedes crear una ficha después de revisar el Markdown. Se crea Ikas/ID.md sin sobrescribir ficheros. **Crear vista de biblioteca** genera Ikas/Biblioteca.base para el plugin Bases. La vista solo incluye las fichas que decidas guardar.
5. Para incluir notas en las búsquedas indica una subcarpeta relativa en ajustes y sincronízala. La sincronización observa altas, cambios, renombrados y bajas. Al arrancar comprueba todo el conjunto y luego usa fecha y tamaño para evitar lecturas. El comando de sincronización fuerza un repaso completo. **Retirar notas del índice** borra la copia lógica de las notas del índice actual. Los ficheros originales permanecen intactos.

**Privacidad.** El índice local contiene texto sin cifrar. Las notas autorizadas podrán aparecer en las respuestas MCP. Un agente conectado a un servicio remoto puede enviarlas fuera de tu máquina. Configura únicamente clientes de confianza. Mantén un índice por vault y haz copias de seguridad de todo IK_HOME con el motor detenido. Las preferencias del plugin se guardan en localStorage del vault. Cambiar la ruta del índice no elimina la copia anterior.

## Sin Obsidian

```bash
export IK_HOME="$(mktemp -d)"
python3 -m ikas_index load examples/demo.srt
python3 -m ikas_index discover
python3 -m ikas_index call execute < examples/recipe.json
echo '{"question":"MCP","seconds":60}' | python3 -m ikas_index call playlist
```

Los comandos básicos no requieren modelos. Puedes importar SRT, VTT sencillo, TXT temporizado y Markdown. PDF requiere pdftotext. El audio y vídeo local requieren faster-whisper y pesos locales. YouTube requiere acceso a la red. Sigue la [guía del motor](docs/MOTOR.md) para yt-dlp, FFmpeg, modelos, glosario bilingüe y systemd. En la distribución, si quieres instalar extras online, ejecuta desde la raíz del código fuente

```bash
~/.local/share/ikas-index/venv/bin/python -m pip install '.[audio]'
```

Para dar preferencia a subtítulos JSON3 antes del audio, establece IK_SUB_LANG con el idioma concreto en el proceso que inicia el motor. La cola del plugin se procesa bajo demanda. Cada llamada a work consume un trabajo. Los estados partial y failed necesitan revisión. Reanuda running solo si ya no hay ningún trabajador ejecutándose.

## Documentación

- [Operaciones, recetas y permisos](docs/AGENTES.md)
- [Evaluación de propuestas y límites por función](docs/ALCANCE.md)
- [Ensayo inicial con una transcripción de YouTube](EVALUACION.md)
- [Configuración MCP](examples/mcp.json)
- [Pruebas, distribución y criterios pendientes](docs/PRUEBAS.md)
