'use strict';

// Cada categoria tiene su propio color en el mapa
const colors = {
    'Infraestructura peatonal': '#be5636',
    'Transporte': '#365fba',
    'Espacios publicos': '#218461',
    'Servicios': '#8151a0',
    'Equipamiento': '#8b671d',
    'Recorridos': '#186e70'
};

let map = null;
let points = null;
let routes = null;
let data = [];
let visible = [];

// Usamos la fecha de Costa Rica para compararla con el filtro
function localDate(value) {
    if (!value) {
        return '';
    }

    const date = new Date(value);
    const formatter = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'America/Costa_Rica',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit'
    });

    return formatter.format(date);
}

// Armamos la ventanita que sale al pulsar un punto o recorrido
function popup(feature) {
    const properties = feature.properties;
    const box = document.createElement('div');
    const title = document.createElement('h3');
    title.textContent = properties.name;
    box.appendChild(title);

    let dateText = 'Sin fecha';

    if (properties.date) {
        const date = new Date(properties.date);
        dateText = date.toLocaleString('es-CR', {
            timeZone: 'America/Costa_Rica'
        });
    }

    const details = [
        properties.category,
        dateText,
        properties.description,
        'Origen: ' + properties.source
    ];

    for (let i = 0; i < details.length; i = i + 1) {
        const value = details[i];

        if (value) {
            const line = document.createElement('p');
            line.textContent = value;
            box.appendChild(line);
        }
    }

    // Despues de la informacion del punto, agregamos sus fotos o audios
    let media = [];

    if (properties.media) {
        media = properties.media;
    }

    for (let i = 0; i < media.length; i = i + 1) {
        const item = media[i];
        const block = document.createElement('div');
        block.className = 'popup-media';

        const caption = document.createElement('p');
        caption.textContent = item.name;
        block.appendChild(caption);

        if (item.type === 'image') {
            const image = document.createElement('img');
            image.src = item.url;
            image.alt = 'Fotografia de ' + properties.name;
            block.appendChild(image);
        } else if (item.type === 'audio') {
            const audio = document.createElement('audio');
            audio.src = item.url;
            audio.controls = true;
            audio.preload = 'none';
            block.appendChild(audio);
        }

        box.appendChild(block);
    }

    return box;
}

// Ajustamos el mapa para que se vean los datos que quedaron visibles
function center() {
    const collection = {
        type: 'FeatureCollection',
        features: visible
    };
    const layer = L.geoJSON(collection);
    const bounds = layer.getBounds();

    if (bounds.isValid()) {
        map.fitBounds(bounds, {
            padding: [35, 35],
            maxZoom: 17
        });
    }
}

// Volvemos a dibujar el mapa cuando cambia algun filtro
function render() {
    // Primero quitamos lo que se habia dibujado antes
    if (points !== null) {
        map.removeLayer(points);
    }

    if (routes !== null) {
        map.removeLayer(routes);
    }

    const groupControl = document.getElementById('group');

    if (groupControl.checked) {
        points = L.markerClusterGroup({
            maxClusterRadius: 40
        });
    } else {
        points = L.layerGroup();
    }

    routes = L.layerGroup();

    const since = document.getElementById('since').value;
    const category = document.getElementById('category').value;
    const showRoutes = document.getElementById('route').checked;
    visible = [];

    // Decide que registros cumplen los filtros seleccionados
    for (let i = 0; i < data.length; i = i + 1) {
        const feature = data[i];
        const properties = feature.properties;
        let show = true;

        if (since !== '' && properties.date) {
            const observationDate = localDate(properties.date);

            if (observationDate < since) {
                show = false;
            }
        }

        if (feature.geometry.type === 'Point') {
            if (category !== '' && properties.category !== category) {
                show = false;
            }
        } else {
            if (!showRoutes) {
                show = false;
            }
        }

        if (show) {
            visible.push(feature);
        }
    }

    let pointCount = 0;
    let trackCount = 0;
    const popupOptions = {
        minWidth: 230,
        maxWidth: 320,
        maxHeight: 400
    };

    // Dibujamos los puntos y recorridos que pasaron los filtros
    for (let i = 0; i < visible.length; i = i + 1) {
        const feature = visible[i];
        const properties = feature.properties;

        if (feature.geometry.type === 'Point') {
            pointCount = pointCount + 1;
            const coordinates = feature.geometry.coordinates;
            const longitude = coordinates[0];
            const latitude = coordinates[1];
            const color = colors[properties.category];

            const icon = L.divIcon({
                className: 'point-icon',
                html: '<span class="point-dot" style="background:' + color + '"></span>',
                iconSize: [18, 18],
                iconAnchor: [9, 9]
            });
            const marker = L.marker([latitude, longitude], {
                title: properties.name,
                icon: icon
            });

            marker.bindPopup(function () {
                return popup(feature);
            }, popupOptions);
            marker.addTo(points);
        } else {
            trackCount = trackCount + 1;
            const route = L.geoJSON(feature, {
                style: {
                    color: colors.Recorridos,
                    weight: 4,
                    opacity: 0.8
                }
            });

            route.bindPopup(function () {
                return popup(feature);
            }, popupOptions);
            route.addTo(routes);
        }
    }

    routes.addTo(map);
    points.addTo(map);
    document.getElementById('points').textContent = pointCount;
    document.getElementById('tracks').textContent = trackCount;

    const status = document.getElementById('status');

    if (visible.length > 0) {
        status.textContent = 'Selecciona un registro para conocer sus detalles.';
    } else {
        status.textContent = 'No hay observaciones para estos filtros. Proba mostrar todas las fechas.';
    }
}

// El audio deja de sonar cuando se cierra su ventana.
function pauseAudio(event) {
    const content = event.popup.getElement();
    const audios = content.querySelectorAll('audio');

    for (let i = 0; i < audios.length; i = i + 1) {
        audios[i].pause();
    }
}

// Borramos la fecha elegida para volver a mostrar los registros
function showAllDates() {
    document.getElementById('since').value = '';
    render();
}

// Si algo falla, dejamos un mensaje debajo del mapa.
function showError(error) {
    const status = document.getElementById('status');
    status.textContent = error.message + ' Para abrirlo localmente, usa el servidor indicado en README.md.';
}

// Revisamos que se haya podido cargar el archivo de datos
function checkResponse(response) {
    if (!response.ok) {
        throw new Error('No se pudo cargar el archivo de observaciones.');
    }

    return response.json();
}

function loadObservations(result) {
    data = result.features;
    // Con las categorias armamos la leyenda y las opciones del filtro
    const categoryNames = Object.keys(colors);
    const legend = document.getElementById('legend');
    const categoryControl = document.getElementById('category');

    for (let i = 0; i < categoryNames.length; i = i + 1) {
        const name = categoryNames[i];
        const color = colors[name];
        const row = document.createElement('div');
        row.className = 'legend-item';

        const dot = document.createElement('span');
        dot.className = 'swatch';
        dot.style.background = color;
        row.appendChild(dot);
        row.appendChild(document.createTextNode(name));
        legend.appendChild(row);

        if (name !== 'Recorridos') {
            const option = new Option(name, name);
            categoryControl.add(option);
        }
    }

    // Al cambiar uno de estos controles, volvemos a aplicar los filtros
    const controls = ['category', 'since', 'group', 'route'];

    for (let i = 0; i < controls.length; i = i + 1) {
        const control = document.getElementById(controls[i]);
        control.addEventListener('change', render);
    }

    document.getElementById('all').addEventListener('click', showAllDates);
    document.getElementById('center').addEventListener('click', center);
    render();
    center();
}

// Aqui creamos el mapa de Leaflet y pedimos los datos
function init() {
    try {
        if (!window.L || !L.markerClusterGroup) {
            throw new Error('No se pudieron cargar las bibliotecas del mapa. Revisa tu conexion.');
        }

        map = L.map('map');
        map.setView([10.020, -84.227], 16);
        map.on('popupclose', pauseAudio);

        // OpenStreetMap pone las calles y los lugares de fondo
        const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        });
        tiles.addTo(map);

        // Este archivo lo genera procesar_gpx.py.
        fetch('data/mapa.geojson')
            .then(checkResponse)
            .then(loadObservations)
            .catch(showError);
    } catch (error) {
        showError(error);
    }
}

init();
