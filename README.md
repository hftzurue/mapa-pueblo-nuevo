# Mapa peatonal de Pueblo Nuevo

Mapa temático de movilidad peatonal de Pueblo Nuevo, Gato Verde y sus alrededores, en Alajuela. Permite consultar puntos y recorridos registrados con OSMTracker, junto con sus fotografías y audios.

Este proyecto forma parte de un trabajo del curso de Sistemas de Información Geográfica (SIG). El mapa utiliza Leaflet y la cartografía de OpenStreetMap.

## Funciones

- Mostrar puntos con su nombre, categoría, fecha y descripción.
- Dibujar los recorridos capturados con GPS.
- Mostrar fotografías y reproducir audios asociados a los registros.
- Agrupar puntos cercanos para facilitar la consulta.
- Filtrar los puntos por categoría y los registros por fecha.
- Mostrar u ocultar los recorridos y centrar el mapa en los datos visibles.

## Cómo funciona

Las capturas de OSMTracker se guardan en `trazas/`. El script `procesar_gpx.py` lee los archivos GPX, extrae sus puntos y recorridos, y busca las fotografías y los audios enlazados en cada registro.

El resultado se guarda en `web/data/mapa.geojson`, que es el archivo que consulta el mapa. Las fotografías se copian sin modificar a `web/media/` y los audios se preparan en formato MP3 para reproducirlos en el navegador. Los archivos originales permanecen en `trazas/`.

Al subir cambios a la rama predeterminada del repositorio, GitHub Actions ejecuta el procesamiento y publica la carpeta `web/` mediante GitHub Pages.

## Organización

```text
.github/
  workflows/
    procesar.yml        Procesamiento y publicación automática.
trazas/                 Capturas originales: GPX, fotografías y audios.
web/
  index.html            Página del mapa.
  app.js                Mapa, filtros y ventanas de información.
  style.css             Estilos de la página.
  data/
    mapa.geojson        Datos generados por el script.
  media/                Multimedia preparada para publicar; se genera al procesar.
procesar_gpx.py         Procesamiento de las capturas.
README.md               Descripción e instrucciones del proyecto.
```

## Ejecutar en la computadora

Se necesita Python 3.9 o posterior y conexión a internet para cargar las bibliotecas y el mapa base.

Desde una terminal ubicada en la carpeta del proyecto, ejecutar:

```sh
python -m pip install imageio-ffmpeg
python procesar_gpx.py
python -m http.server 8000 --directory web
```

Abrir [http://localhost:8000](http://localhost:8000) y mantener la terminal abierta mientras se consulta el mapa. En Windows también se puede usar `py` en lugar de `python`.

El primer comando instala el conversor de audio. El segundo actualiza los datos y prepara la multimedia. El tercero inicia el servidor local para abrir la página correctamente. Abrir `index.html` con doble clic puede bloquear la carga del GeoJSON por las restricciones del navegador.

Si los datos ya están procesados, basta con iniciar el servidor. Se debe ejecutar nuevamente `procesar_gpx.py` cuando se agreguen o modifiquen capturas.

## Agregar capturas de OSMTracker

1. Exportar la captura con su archivo GPX 1.1 y sus fotografías y audios.
2. Descomprimirla dentro de una subcarpeta de `trazas/`, conservando los nombres y la organización originales.
3. Subir los archivos al repositorio. GitHub Actions se encargará de actualizar y publicar el mapa.

Ejemplo de una captura:

```text
trazas/
  recorrido-2/
    captura.gpx
    foto.jpg
    voz.3gpp
```

Se deben incluir los archivos multimedia que menciona el GPX; dejar únicamente el GPX o el ZIP sin descomprimir no permite procesar la captura completa. La relación entre los registros y sus archivos se obtiene de los enlaces del GPX.

Si falta un adjunto o falla una conversión, el script muestra un error y se detiene antes de reemplazar el GeoJSON. Las copias de `web/media/` que ya no utiliza ninguna captura se eliminan al procesar.

La subida directa desde OSMTracker debe configurarse en el teléfono con acceso al repositorio del grupo.

## Publicar con GitHub Pages

1. Mantener esta estructura en la raíz del repositorio, incluyendo `.github/workflows/procesar.yml`.
2. Entrar en **Settings → Pages → Build and deployment** y seleccionar **GitHub Actions** en **Source**.
3. Revisar la ejecución **Procesar GPX y publicar mapa** en la pestaña **Actions**. También se puede iniciarla desde **Run workflow**, seleccionando la rama predeterminada.
4. Cuando termine correctamente, consultar el enlace público en **Settings → Pages**.