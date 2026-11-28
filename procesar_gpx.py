"""Convierte capturas GPX a GeoJSON e incluye sus fotografías y audios."""

from pathlib import Path
import json
import math
import shutil
import subprocess
from urllib.parse import quote, unquote, urlsplit
import xml.etree.ElementTree as ET

# Usamos la carpeta de este script como punto de partida
BASE = Path(__file__).resolve().parent
NS = {"g": "http://www.topografix.com/GPX/1/1"}


# Saca el texto de una etiqueta, por ejemplo el nombre o la fecha
def text(node, key):
    tag = "g:" + key
    value = node.findtext(tag, default="", namespaces=NS)
    return value


# Revisamos que la latitud y la longitud tengan valores validos
def coordinates(node):
    latitude = float(node.attrib["lat"])
    longitude = float(node.attrib["lon"])

    if not math.isfinite(latitude) or not math.isfinite(longitude):
        raise ValueError("Coordenadas inválidas")

    if latitude < -90 or latitude > 90:
        raise ValueError("Coordenadas inválidas")

    if longitude < -180 or longitude > 180:
        raise ValueError("Coordenadas inválidas")

    return [longitude, latitude]


# Escogemos la categoria segun las palabras que tenga el nombre
def category(name):
    name = name.lower()

    if "acera" in name or "puente" in name:
        return "Infraestructura peatonal"

    if "bus" in name or "reductor" in name:
        return "Transporte"

    if "parque" in name or "plaza" in name:
        return "Espacios públicos"

    if "clínica" in name or "panadería" in name:
        return "Servicios"

    return "Equipamiento"


# Los enlaces del GPX dicen que fotos o audios tiene cada registro
def multimedia(node, gpx_path, source, web_dir):
    media = []
    image_extensions = [".jpg", ".jpeg", ".png", ".webp"]
    audio_extensions = [".3gp", ".3gpp", ".amr", ".mp3", ".wav", ".ogg", ".m4a", ".aac"]
    links = node.findall("g:link", NS)

    for link in links:
        href = link.get("href", "")
        normalized_href = href.replace("\\", "/")
        parsed = urlsplit(normalized_href)
        relative = Path(unquote(parsed.path))
        extension = relative.suffix.lower()

        # Si el enlace es de otra cosa, lo saltamos.
        if extension not in image_extensions and extension not in audio_extensions:
            continue

        file = gpx_path.parent.joinpath(relative).resolve()

        # Solo aceptamos archivos que estén dentro de la carpeta de capturas
        if parsed.scheme or parsed.netloc or relative.is_absolute():
            raise ValueError("Referencia multimedia no permitida: " + href)

        if not file.is_relative_to(source):
            raise ValueError("Referencia multimedia no permitida: " + href)

        if not file.is_file():
            message = "Falta el archivo " + href + " mencionado en " + gpx_path.name
            raise ValueError(message)

        relative_file = file.relative_to(source)
        # Estas copias son las que se van a publicar con el mapa
        output = web_dir.joinpath("media", relative_file)

        if extension in image_extensions:
            kind = "image"
        else:
            kind = "audio"

        # Pasamos los audios a MP3 para reproducirlos en el navegador
        if kind == "audio" and extension != ".mp3":
            import imageio_ffmpeg

            # La copia para el mapa conserva el nombre y agrega la extensión MP3
            output = output.with_name(output.name + ".mp3")
            output.parent.mkdir(parents=True, exist_ok=True)
            command = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-nostdin",
                "-v", "error",
                "-y",
                "-i", str(file),
                "-vn",
                "-c:a", "libmp3lame",
                "-q:a", "4",
                str(output)
            ]

            try:
                subprocess.run(command, check=True, capture_output=True)
            except subprocess.CalledProcessError as error:
                output.unlink(missing_ok=True)
                raise ValueError("No se pudo convertir el audio " + file.name) from error
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, output)

        relative_output = output.relative_to(web_dir).as_posix()
        # La página usará esta información para mostrar el archivo
        item = {
            "type": kind,
            "name": file.name,
            "url": quote(relative_output)
        }
        media.append(item)

    return media


def build(source=BASE.joinpath("trazas"), web_dir=BASE.joinpath("web")):
    source = Path(source).resolve()
    web_dir = Path(web_dir).resolve()
    features = []
    duplicates = 0
    # Buscamos GPX dentro de las subcarpetas de trazas
    gpx_files = sorted(source.rglob("*.gpx"))

    for path in gpx_files:
        raw = path.read_bytes()

        if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
            raise ValueError("GPX con declaraciones no permitidas: " + path.name)

        root = ET.fromstring(raw)

        if root.tag != "{http://www.topografix.com/GPX/1/1}gpx":
            raise ValueError("Se esperaba GPX 1.1: " + path.name)

        filename = path.relative_to(source).as_posix()
        seen = set()
        # Cada wpt es un punto que se marco en OSMTracker
        waypoints = root.findall("g:wpt", NS)

        for point_index in range(len(waypoints)):
            point = waypoints[point_index]
            coord = coordinates(point)
            name = text(point, "name")
            date = text(point, "time")
            point_xml = ET.tostring(point).strip()
            key = (coord[0], coord[1], name, date, point_xml)

            # Si el punto esta repetido exactamente, lo contamos una sola vez
            if key in seen:
                duplicates = duplicates + 1
                continue

            seen.add(key)
            display_name = name

            if display_name == "":
                display_name = "Punto sin nombre"

            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": coord
                },
                "properties": {
                    "id": filename + ":p" + str(point_index),
                    "name": display_name,
                    "date": date,
                    "category": category(name),
                    "source": filename,
                    "description": text(point, "desc"),
                    "media": multimedia(point, path, source, web_dir)
                }
            }
            features.append(feature)

        # Ahora leemos los recorridos y un recorrido puede tener varias partes
        tracks = root.findall("g:trk", NS)

        for track_index in range(len(tracks)):
            track = tracks[track_index]
            segments = []
            dates = []
            track_segments = track.findall("g:trkseg", NS)

            for segment in track_segments:
                points = segment.findall("g:trkpt", NS)

                if len(points) >= 2:
                    segment_coordinates = []

                    # Guardamos las posiciones en el orden en que se capturaron
                    for point in points:
                        coord = coordinates(point)
                        segment_coordinates.append(coord)
                        date = text(point, "time")

                        if date != "":
                            dates.append(date)

                    segments.append(segment_coordinates)

            if len(segments) > 0:
                start_date = ""
                end_date = ""

                # Estas fechas nos sirven para saber cuando empezo y termino
                if len(dates) > 0:
                    start_date = min(dates)
                    end_date = max(dates)

                feature = {
                    "type": "Feature",
                    "geometry": {
                        "type": "MultiLineString",
                        "coordinates": segments
                    },
                    "properties": {
                        "id": filename + ":t" + str(track_index),
                        "name": "Recorrido peatonal",
                        "date": start_date,
                        "end_date": end_date,
                        "category": "Recorridos",
                        "source": filename,
                        "media": multimedia(track, path, source, web_dir)
                    }
                }
                features.append(feature)

    # Retira las copias de multimedia que ya no aparecen en las capturas
    used = set()

    for feature in features:
        for item in feature["properties"]["media"]:
            used.add(item["url"])

    media_directory = web_dir.joinpath("media")

    for file in media_directory.rglob("*"):
        if file.is_file():
            relative_file = file.relative_to(web_dir).as_posix()
            file_url = quote(relative_file)

            if file_url not in used:
                file.unlink()

    # Juntamos los puntos y recorridos en una sola lista para la pagina
    collection = {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {"exact_duplicates_omitted": duplicates}
    }

    return collection


# main
if __name__ == "__main__":
    try:
        data = build()
    except (ValueError, OSError, ImportError) as error:
        raise SystemExit("Error: " + str(error)) from error

    # Guardamos el resultado en el archivo que luego carga el mapa
    destination = BASE.joinpath("web", "data", "mapa.geojson")
    destination.parent.mkdir(parents=True, exist_ok=True)
    json_text = json.dumps(data, ensure_ascii=False, indent=2)
    destination.write_text(json_text, encoding="utf-8")

    # Al terminar, mostramos cuantos puntos y recorridos se encontraron
    point_count = 0

    for feature in data["features"]:
        if feature["geometry"]["type"] == "Point":
            point_count = point_count + 1

    track_count = len(data["features"]) - point_count
    duplicates = data["metadata"]["exact_duplicates_omitted"]
    message = str(point_count) + " puntos; " + str(track_count) + " trazas; "
    message = message + str(duplicates) + " duplicados exactos omitidos."
    print(message)
