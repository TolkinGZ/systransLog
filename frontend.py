# frontend.py
import streamlit as st
import pandas as pd
import requests
import streamlit.components.v1 as components

BACKEND_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="СППР АПК", layout="wide")
st.title("🚜 Интеллектуальная система управления парком техники АПК")
st.markdown("---")

# --- ФУНКЦИИ ОБЩЕНИЯ С BACKEND ---
def init_db():
    try:
        res = requests.post(f"{BACKEND_URL}/init_db")
    except Exception:
        pass 

def fetch_fleet_data():
    try:
        response = requests.get(f"{BACKEND_URL}/fleet")
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.ConnectionError:
        st.error("❌ Backend сервер недоступен! Запустите FastAPI.")
    return []

# Инициализируем БД и получаем данные
init_db()
fleet_data = fetch_fleet_data()

# --- ПОДГОТОВКА HTML КАРТЫ (Вынесено в переменную, чтобы не дублировать код) ---
maptalks_html = f"""
<!DOCTYPE html>
<html>
<head>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/maptalks/dist/maptalks.css">
    <script type="text/javascript" src="https://cdn.jsdelivr.net/npm/maptalks/dist/maptalks.min.js"></script>
    <style>
        html, body {{ margin: 0; padding: 0; height: 100%; width: 100%; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
        #container {{ display: flex; height: 620px; width: 100%; border-radius: 8px; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
        #map {{ flex-grow: 1; height: 100%; }}
        #sidebar {{ width: 280px; background: #ffffff; border-left: 1px solid #ddd; padding: 20px; display: flex; flex-direction: column; gap: 15px; z-index: 1; }}
        h3 {{ margin: 0 0 5px 0; color: #333; font-size: 14px; text-transform: uppercase; border-bottom: 2px solid #4CAF50; padding-bottom: 5px; }}
        select {{ width: 100%; padding: 8px; border-radius: 4px; border: 1px solid #ccc; font-size: 14px; cursor: pointer; }}
        .info-text {{ font-size: 12px; color: #666; font-style: italic; }}
    </style>
</head>
<body>
    <div id="container">
        <div id="map"></div>
        <div id="sidebar">
            <div>
                <h3>🗺️ Режим карты</h3>
                <select id="layerSelect">
                    <option value="hybrid">Гибрид (Спутник + Схема)</option>
                    <option value="satellite">Спутник (Google)</option>
                    <option value="roadmap">Схема (Google)</option>
                </select>
            </div>
            <div>
                <h3>🌾 Фокус на поле / объект</h3>
                <select id="fieldSelect">
                    <option value="">-- Показать все --</option>
                </select>
            </div>
            <div>
                <h3>🚜 Фокус на технике</h3>
                <select id="vehicleSelect">
                    <option value="">-- Выберите борт --</option>
                </select>
            </div>
            <div class="info-text">* Траектория движения отрисовывается в реальном времени.</div>
        </div>
    </div>
    <script>
        var fieldExtents = {{}}; 
        var tractors = {{}}; 
        var trails = {{}}; 

        var baseLayers = {{
            'hybrid': new maptalks.TileLayer('hybrid', {{ urlTemplate: 'https://mt1.google.com/vt/lyrs=y&x={{x}}&y={{y}}&z={{z}}', attribution: ' ' }}),
            'satellite': new maptalks.TileLayer('satellite', {{ urlTemplate: 'https://mt1.google.com/vt/lyrs=s&x={{x}}&y={{y}}&z={{z}}', attribution: ' ' }}),
            'roadmap': new maptalks.TileLayer('roadmap', {{ urlTemplate: 'https://mt1.google.com/vt/lyrs=m&x={{x}}&y={{y}}&z={{z}}', attribution: ' ' }})
        }};

        var map = new maptalks.Map('map', {{
            center: [71.410, 54.935], zoom: 14, pitch: 45, bearing: 10, baseLayer: baseLayers['hybrid']
        }});

        new maptalks.control.Zoom({{ position: 'top-left', slider: false, zoomLevel: false }}).addTo(map);
        new maptalks.control.Compass({{ position: 'top-right' }}).addTo(map);

        var fieldLayer = new maptalks.VectorLayer('fields').addTo(map);
        var pathLayer = new maptalks.VectorLayer('paths').addTo(map);
        var fleetLayer = new maptalks.VectorLayer('fleet').addTo(map);

        document.getElementById('layerSelect').addEventListener('change', function(e) {{ 
            map.setBaseLayer(baseLayers[e.target.value]); 
        }});

        fetch('{BACKEND_URL}/fields')
            .then(res => res.json())
            .then(geojson => {{
                if (!geojson.error) {{
                    var fieldSelect = document.getElementById('fieldSelect');
                    var fullExtent = null;
                    var geometries = maptalks.GeoJSON.toGeometry(geojson);
                    geometries.forEach((geo, index) => {{
                        var props = geo.getProperties() || {{}};
                        var name = props.name || ('Объект ' + (index + 1));
                        var uMapColor = (props._umap_options && props._umap_options.color) ? props._umap_options.color : '#2ecc71';
                        if (geo instanceof maptalks.Polygon || geo instanceof maptalks.MultiPolygon) {{
                            geo.setSymbol({{ 'polygonFill': uMapColor, 'polygonOpacity': 0.25, 'lineColor': uMapColor, 'lineWidth': 2 }});
                        }} else {{
                            geo.setSymbol({{ 'markerType': 'pin', 'markerFill': uMapColor, 'markerLineColor': '#fff', 'markerLineWidth': 2, 'markerWidth': 25, 'markerHeight': 35 }});
                        }}
                        geo.setInfoWindow({{ 'title': name, 'content': props.description || 'Объект uMap' }});
                        fieldLayer.addGeometry(geo);
                        var extent = geo.getExtent();
                        fieldExtents[name] = extent;
                        var option = document.createElement('option'); option.value = name; option.text = name;
                        fieldSelect.appendChild(option);
                        if (!fullExtent) fullExtent = extent; else fullExtent = fullExtent.combine(extent);
                    }});
                    if (fullExtent) map.fitExtent(fullExtent, 0, {{ animation: true, duration: 2000 }});
                }}
            }});

        function updateFleet() {{
            fetch('{BACKEND_URL}/fleet')
                .then(res => res.json())
                .then(data => {{
                    var vSelect = document.getElementById('vehicleSelect');
                    data.forEach(vehicle => {{
                        if (vehicle.lat !== null && vehicle.lon !== null) {{
                            var coord = [vehicle.lon, vehicle.lat]; 
                            var statusColor = (vehicle.status === 'В работе') ? '#2ecc71' : '#3498db';
                            if (vehicle.status === 'Ремонт' || vehicle.status === 'Критично') statusColor = '#e74c3c';
                            
                            if (!tractors[vehicle.id]) {{
                                var marker = new maptalks.Marker(coord, {{
                                    symbol: [
                                        {{ 'markerType': 'ellipse', 'markerFill': statusColor, 'markerFillOpacity': 1, 'markerLineColor': '#ffffff', 'markerLineWidth': 3, 'markerWidth': 45, 'markerHeight': 45, 'markerVerticalAlignment': 'middle', 'markerHorizontalAlignment': 'middle' }},
                                        {{ 'markerFile': '{BACKEND_URL}/static/tractor.png', 'markerWidth': 30, 'markerHeight': 30, 'markerVerticalAlignment': 'middle', 'markerHorizontalAlignment': 'middle' }}
                                    ]
                                }});
                                marker.setInfoWindow({{ 'title': 'ID: ' + vehicle.id, 'content': 'Статус: ' + vehicle.status }});
                                marker.addTo(fleetLayer);
                                tractors[vehicle.id] = marker;
                                var option = document.createElement('option'); option.value = vehicle.id; option.text = vehicle.id;
                                vSelect.appendChild(option);
                                trails[vehicle.id] = new maptalks.LineString([coord], {{ symbol: {{ 'lineColor': statusColor, 'lineWidth': 2, 'lineDasharray': [10, 10], 'lineOpacity': 0.6 }} }}).addTo(pathLayer);
                            }} else {{
                                var marker = tractors[vehicle.id];
                                var sym = marker.getSymbol(); sym[0].markerFill = statusColor; marker.setSymbol(sym);
                                marker.animateTo({{ center: coord }}, {{ duration: 2000, easing: 'linear' }});
                                if (trails[vehicle.id]) {{
                                    var path = trails[vehicle.id].getCoordinates(); path.push(new maptalks.Coordinate(coord));
                                    trails[vehicle.id].setCoordinates(path);
                                    var lineSym = trails[vehicle.id].getSymbol(); lineSym.lineColor = statusColor; trails[vehicle.id].setSymbol(lineSym);
                                }}
                                if (vehicle.id === document.getElementById('vehicleSelect').value) map.setCenter(coord);
                            }}
                        }}
                    }});
                }});
        }}

        document.getElementById('fieldSelect').addEventListener('change', function(e) {{
            var name = e.target.value;
            if (name && fieldExtents[name]) {{
                var ext = fieldExtents[name];
                if (ext.xmin === ext.xmax) map.animateTo({{ center: [ext.xmin, ext.ymin], zoom: 18, pitch: 45 }}, {{ duration: 1500 }});
                else map.fitExtent(ext, 0, {{ animation: true, duration: 1500 }});
            }}
        }});

        document.getElementById('vehicleSelect').addEventListener('change', function(e) {{
            var vid = e.target.value;
            if (vid && tractors[vid]) map.animateTo({{ center: tractors[vid].getCoordinates(), zoom: 18, pitch: 60, bearing: 20 }}, {{ duration: 2000 }});
        }});

        setInterval(updateFleet, 2000);
        updateFleet(); 
    </script>
</body>
</html>
"""

# --- ОТРИСОВКА ИНТЕРФЕЙСА ПО ВКЛАДКАМ ---
if fleet_data:
    tab_table, tab_map, tab_tasks = st.tabs([
        "📋 Реестр техники", 
        "🌐 Геоинформационный мониторинг", 
        "🎯 Постановка задач"
    ])

    # 1. ВКЛАДКА РЕЕСТР (Только таблица)
    with tab_table:
        st.subheader("Список доступных технических средств")
        df = pd.DataFrame(fleet_data)
        df_display = df.rename(columns={
            "id": "Бортовой ID",
            "v_class": "Класс",
            "model": "Модель",
            "traction_class": "Тяговый класс",
            "power": "Мощность",
            "status": "Статус"
        })
        st.dataframe(df_display.drop(columns=['lat', 'lon']), use_container_width=True)
        st.info("Данные синхронизированы с базой данных парка.")

    # 2. ВКЛАДКА МОНИТОРИНГ (Только карта)
    with tab_map:
        st.subheader("Оперативный мониторинг (3D)")
        components.html(maptalks_html, height=650)

    # 3. ВКЛАДКА ЗАДАЧИ (Форма + Карта)
    with tab_tasks:
        st.subheader("Планирование и запуск операций")
        
        # Контейнер для формы
        with st.container():
            col1, col2 = st.columns(2)
            with col1:
                op_type = st.selectbox("Тип операции", ["Вспашка", "Уборка", "Посев"])
                field_name = st.selectbox("Выберите поле", ["Поле 2", "Объект 2"]) 
            
            with col2:
                # Логика рекомендации техники (Глава 1)
                rec_vid = "TES-101" if op_type == "Вспашка" else "STK-201"
                st.write("**Рекомендация системы:**")
                st.success(f"Назначить: {rec_vid}")
                
            if st.button("🚀 ЗАПУСТИТЬ ОПЕРАЦИЮ"):
                requests.post(f"{BACKEND_URL}/tasks/create?op={op_type}&field={field_name}&vid={rec_vid}")
                st.toast(f"Задача {op_type} запущена!", icon="🚜")
        
        st.markdown("---")
        st.write("**Текущая обстановка для контроля выполнения задачи:**")
        # Отображаем карту и здесь тоже
        components.html(maptalks_html, height=650)

else:
    st.warning("⚠️ Ожидание данных от Backend-сервера...")