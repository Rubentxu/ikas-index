# Instalación de Ikas Index en Linux

## Asistente de escritorio

1. Cierra Obsidian, extrae el ZIP completo y abre Instalar.py con Python. Si se abre como texto, elige «Ejecutar como programa» o ejecuta `python3 Instalar.py`. Necesitas Python 3.12+, Tk, venv y SQLite FTS5. En Debian con Python compatible los paquetes son python3-tk y python3-venv.
2. Elige la carpeta de la bóveda que contiene .obsidian. El asistente busca las bóvedas registradas sin leer las notas. Si no aparece, pulsa «Buscar carpeta».
3. Para texto y subtítulos deja la casilla vacía. Para audio y búsqueda multilingüe márcala al instalar o actualizar. Equivale a añadir `--models` a install.sh. Requiere Internet durante la preparación, unos 272 MiB de pesos más las dependencias binarias compatibles de PyPI. Se verifican seis SHA-256 y se prueban los dos modelos antes de cambiar el motor. Si falla, reintenta en modo básico. El motor es compartido. Al actualizar sin marcar se vuelve al modo básico. Los índices antiguos requieren reconstruir cada fuente con rebuild para añadir vectores.
4. Pulsa «Instalar o actualizar». Tras la comprobación abre Obsidian, activa el plugin en Ajustes → Plugins de la comunidad y abre Conexión. Para volver a la versión anterior cierra Obsidian y pulsa «Restaurar anterior». Esto no revierte cambios de tus notas o índices.
5. Los resúmenes y traducciones necesitan IK_CHAT en el entorno de Obsidian. La descarga de vídeos de YouTube necesita además FFmpeg y está sujeta al acceso que permita el sitio. No hace falta para abrir un archivo WebM local.

## Qué descargar

| Si quieres… | Elige |
|---|---|
| Probar el plugin por primera vez | Ikas-Index-0.5.0.zip, que incluye motor, instalador y plugin |
| Usar solo la CLI, el SDK o MCP | ikas_index-0.5.0-py3-none-any.whl |
| Instalar el plugin manualmente con el motor 0.5.0 ya disponible | ikas-index-obsidian-0.5.0.zip |

El plugin es para Obsidian de escritorio desde la versión indicada en manifest.json. Este instalador se dirige a Linux con Bash, Python 3.12 o posterior, venv con pip y SQLite con FTS5. Para el ZIP completo puedes instalar el motor básico sin descargar dependencias. Activa los plugins de la comunidad únicamente si confías en el código. Los plugins de escritorio tienen acceso a los archivos del equipo.

## Primera prueba en un vault de ensayo

1. Crea y abre una bóveda vacía en Obsidian. Después cierra la aplicación. La carpeta debe contener .obsidian.
2. Descarga el ZIP completo y SHA256SUMS de la misma versión. Comprueba el ZIP antes de extraerlo. Si la suma difiere, detente. Los hashes permiten detectar corrupción y cambios. No autentican al editor si sustituyen ambos archivos.

```bash
grep '  Ikas-Index-0.5.0.zip$' SHA256SUMS | sha256sum -c - &&
unzip Ikas-Index-0.5.0.zip
```

3. Entra en la carpeta extraída. Usa la ruta real de tu vault, con comillas.

```bash
cd ikas-index
VAULT="$HOME/Documentos/Notas de prueba"
bash install.sh "$VAULT"
bash install.sh --check "$VAULT"
```

4. Abre Obsidian, activa **Ikas Index** en los plugins de la comunidad y abre los ajustes del plugin. Comprueba el ejecutable y anota la ruta del índice para utilizarla también en CLI y MCP.
5. Con la paleta de comandos, añade la ruta absoluta de examples/demo.srt. Busca «MCP y skills». El primer resultado debe empezar a 01:12. Pulsa **Citar** con una nota abierta. Comprueba el texto y su destino antes de insertar. El comando de comprobación del instalador no realiza estas acciones.

El instalador conserva todas las notas y no activa el plugin por su cuenta. Instala el motor en ~/.local/share/ikas-index/ y copia main.js, styles.css y manifest.json a .obsidian/plugins/ikas-index. El ejecutable estable es ~/.local/share/ikas-index/venv/bin/ikas-index. Se rechazan enlaces simbólicos en los directorios de configuración y destino del plugin. Para otra bóveda en el mismo equipo usa `bash install.sh --plugin-only "/ruta/otra bóveda"` y configura un índice independiente.

## Actualización y vuelta atrás

Cierra Obsidian y los clientes que usen el motor. Guarda aparte los datos de cada IK_HOME y tu vault. Extrae la nueva versión en una carpeta limpia. El instalador solo crea una copia de la versión anterior del motor y los tres archivos del plugin que gestiona. Las bases de datos no se revierten automáticamente.

```bash
bash install.sh --update "$VAULT"
bash install.sh --check "$VAULT"
```

La primera instalación y las actualizaciones usan un entorno de Python dedicado. Cada actualización prepara y comprueba el nuevo entorno antes de cambiar el enlace al ejecutable. Las dependencias opcionales de audio se reinstalan por separado en el nuevo entorno. Los datos adicionales del plugin, como data.json, se conservan. Se registra la copia anterior por vault en ~/.local/share/ikas-index/backup-*. Guarda la ruta impresa por el instalador.

Para deshacer la última actualización desde la misma carpeta de distribución ejecuta

```bash
bash install.sh --rollback "$VAULT"
bash install.sh --check "$VAULT"
```

Con varias bóvedas, actualiza primero el motor y el plugin de la principal. Luego ejecuta `bash install.sh --update --plugin-only "/ruta/secundaria"` para cada secundaria. Para volver atrás, restaura primero la principal y después cada secundaria. El motor y el plugin deben coincidir. Las copias quedan en disco hasta que el usuario decida retirarlas. Si se corta la alimentación durante un cambio, conserva las carpetas backup-* y revisa el estado antes de reintentar.

## Solo motor

En una carpeta que contenga el wheel de la distribución:

```bash
python3 -m venv "$HOME/.local/share/ikas-index/venv"
V="$HOME/.local/share/ikas-index/venv/bin"
"$V/python" -m pip install --no-index --no-deps ./ikas_index-0.5.0-py3-none-any.whl
"$V/ikas-index" doctor
"$V/ikas-index" discover
```

Para utilizar el mismo índice en Obsidian y un cliente MCP configura IK_HOME con el valor que muestra el plugin. Consulta [operaciones y permisos](AGENTES.md). Para audio, modelos y YouTube consulta [el motor local](MOTOR.md).

## Resolución de problemas

| Síntoma | Acción |
|---|---|
| No existe .obsidian | Abre la bóveda en Obsidian al menos una vez y usa el directorio de la bóveda como argumento. |
| Falta venv, pip o FTS5 | Instala el paquete de venv de la misma versión de Python y comprueba que la compilación de SQLite incorpore FTS5. |
| El motor no arranca desde Obsidian | Comprueba la ruta con --check. En Flatpak y otros entornos aislados, la aplicación puede carecer de acceso al Python y al sistema de archivos del host. Esta distribución no concede permisos extra. |
| Fallo de integridad | Descarga el paquete y extráelo de nuevo en una carpeta limpia. No mezcles ficheros de dos versiones. |
| Versión de motor diferente | Actualiza desde el vault principal antes de instalar el plugin secundario. |

Para desinstalar el plugin, desactívalo en Obsidian y retíralo con el gestor de plugins. Conserva el vault y los datos del índice. Antes de retirar el motor comprueba que ningún otro vault, servicio o cliente MCP lo utilice.

## Preparar una versión desde el repositorio

Preparación local, sin publicación automática. En el repositorio usa Python 3.12+, pip, setuptools 68+, wheel y los requisitos de pruebas y compilación indicados en [PRUEBAS.md](PRUEBAS.md). La instalación desde el checkout sin wheel requiere los componentes de construcción ya instalados. Revisa las versiones del contrato de descubrimiento y del servidor MCP junto con pyproject.toml, manifest.json, package.json y package-lock.json.

```bash
python3 -m unittest -q
python3 check_mcp.py
IK_MCP_COMPACT=1 python3 check_mcp.py
(cd obsidian && npm ci && npm test)
python3 scripts/release.py --out dist/release
python3 scripts/test_release.py dist/release
python3 scripts/release.py --out dist/replica
diff dist/release/SHA256SUMS dist/replica/SHA256SUMS
```

Cada destino debe estar vacío. El empaquetador lee archivos del árbol de trabajo, comprueba los números de versión y genera el wheel sin red. En un checkout Git exige que los archivos elegibles estén bajo seguimiento. Revisa el diff y verifica que el árbol corresponda al commit que vas a publicar. El empaquetado usa marcas de tiempo constantes y orden estable. La comparación de reproducibilidad exige el mismo código y las mismas versiones de herramientas.

El ensayo de distribución comprueba hashes, contenido del ZIP de plugin, instalación en un HOME temporal, segundo vault, actualización, rollback, conservación de notas y rechazo de un plugin alterado. Ejecuta también la validación en la aplicación de escritorio descrita en PRUEBAS.md. Antes de publicar, revisa los entregables y conserva las evidencias del commit exacto. Publica como borrador los dos ZIP, el wheel, SHA256SUMS y los tres archivos sueltos del plugin. Documenta dependencias, cambios y limitaciones en las notas de versión. Las instrucciones no registran el plugin en ningún catálogo.

En un checkout limpio del commit que se quiere liberar, `bash scripts/draft.sh dist/release` comprueba la instalación y reconstruye los paquetes para comparar sus sumas. Solo al añadir `--draft` como segundo argumento utiliza GitHub CLI autenticado, comprueba el SHA de main y crea el borrador con los siete adjuntos previstos. Este paso remoto no se ha ejecutado. La revisión final y la publicación son manuales. No se utiliza GitHub Actions. La distribución es manual, sin registro en Community Plugins, y el motor requiere actualización coordinada con el plugin.
