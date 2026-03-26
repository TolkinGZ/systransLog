# simulator.py
import requests
import time
import numpy as np

BACKEND_URL = "http://127.0.0.1:8000"

# 1. Параметры поля (Поле 2 из uMap)
FIELD_BOUNDARIES = {
    "lat_min": 54.936, 
    "lat_max": 54.940,
    "lon_min": 71.396, 
    "lon_max": 71.416
}

# 2. Функция генерации траектории "Змейка"
def generate_snake_path(boundaries, step_lon=0.001, step_lat=0.0002):
    """
    Генерирует координаты для прохода поля "змейкой".
    step_lon: расстояние между рядами (ширина захвата орудия)
    step_lat: частота точек внутри одного ряда
    """
    path = []
    # Генерируем ряды по долготе (движемся слева направо)
    lons = np.arange(boundaries["lon_min"], boundaries["lon_max"], step_lon)
    
    for i, lon in enumerate(lons):
        # Генерируем точки внутри ряда по широте (вверх-вниз)
        lats = np.arange(boundaries["lat_min"], boundaries["lat_max"], step_lat)
        
        # Если ряд нечетный — разворачиваем его (едем в обратную сторону)
        if i % 2 != 0:
            lats = lats[::-1]
            
        for lat in lats:
            path.append((lat, lon))
    return path

# 3. Основной цикл симуляции
def run_simulation():
    print("🚜 Симулятор телеметрии запущен (Режим: Змейка).")
    print("Нажмите Ctrl+C для остановки.")

    # Генерируем путь один раз
    path = generate_snake_path(FIELD_BOUNDARIES)
    
    # Бесконечный цикл: когда трактор дойдет до конца, он начнет сначала
    while True:
        for lat, lon in path:
            try:
                # Формируем пакет данных
                payload = {
                    "lat": float(lat),
                    "lon": float(lon),
                    "status": "В работе"
                }

                # Отправляем на Backend для TES-101
                res = requests.post(f"{BACKEND_URL}/update_telemetry/TES-101", json=payload)
                
                if res.status_code == 200:
                    print(f"TES-101 в работе -> Lat: {lat:.5f}, Lon: {lon:.5f}")
                else:
                    print(f"Ошибка сервера: {res.status_code}")
                
            except Exception as e:
                print(f"Ошибка связи с Backend: {e}")

            # Пауза между шагами. 
            # В maptalks мы поставили анимацию 2000мс, поэтому здесь 2 секунды — идеально.
            time.sleep(2)

        print("🏁 Проход поля завершен. Начинаем новый цикл...")

if __name__ == "__main__":
    run_simulation()