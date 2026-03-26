import sys
import numpy as np
import pandas as pd
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QTabWidget, QLabel, QComboBox, 
                             QTableWidget, QTableWidgetItem, QSlider, QGroupBox, 
                             QFormLayout, QPushButton, QTextEdit, QHeaderView)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QColor

# Библиотеки для графиков
import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

# --- НАСТРОЙКИ И ДАННЫЕ ---

OPERATIONS = {
    "Вспашка (Основная обработка)": {"risk_factor": 1.0, "desc": "Зависит от влажности почвы. Требует мощных ТЭС."},
    "Посев зерновых": {"risk_factor": 1.2, "desc": "Критичны сроки. Средняя чувствительность к погоде."},
    "Уход за посевами (Опрыскивание)": {"risk_factor": 2.5, "desc": "Высокая чувствительность к ветру и осадкам. Требует АМО."},
    "Уборка урожая (Зерновые)": {"risk_factor": 2.0, "desc": "Критична влажность зерна. Задействованы СТК и М1."},
    "Транспортировка урожая": {"risk_factor": 0.8, "desc": "Логистика М1. Зависит от дорожных условий."}
}

FLEET_DATA = [
    # ТЭС (Тракторы)
    {
        "ID": "TES-101", "Класс": "ТЭС", "Модель": "RSM 2375", 
        "Тяг.класс": "5.0", "Мощность": "380", "Масса": "17.5", 
        "Ширина": "-", "Пропуск.сп": "-", "Бункер": "-", "Грузопод.": "-", 
        "Источник": "CAN, GNSS", "Статус": "Готов"
    },
    {
        "ID": "TES-102", "Класс": "ТЭС", "Модель": "Кировец К-7М", 
        "Тяг.класс": "5.0", "Мощность": "420", "Масса": "19.0", 
        "Ширина": "-", "Пропуск.сп": "-", "Бункер": "-", "Грузопод.": "-", 
        "Источник": "CAN, GNSS", "Статус": "В работе"
    },
    {
        "ID": "TES-103", "Класс": "ТЭС", "Модель": "МТЗ-1221", 
        "Тяг.класс": "2.0", "Мощность": "130", "Масса": "5.3", 
        "Ширина": "-", "Пропуск.сп": "-", "Бункер": "-", "Грузопод.": "-", 
        "Источник": "GNSS", "Статус": "Готов"
    },
    # СТК (Комбайны)
    {
        "ID": "STK-201", "Класс": "СТК", "Модель": "Torum 785", 
        "Тяг.класс": "-", "Мощность": "520", "Масса": "16.8", 
        "Ширина": "9.0", "Пропуск.сп": "12.0", "Бункер": "12.0", "Грузопод.": "-", 
        "Источник": "CAN, YieldMap", "Статус": "Готов"
    },
    {
        "ID": "STK-202", "Класс": "СТК", "Модель": "Acros 595", 
        "Тяг.класс": "-", "Мощность": "325", "Масса": "14.2", 
        "Ширина": "7.0", "Пропуск.сп": "10.0", "Бункер": "9.0", "Грузопод.": "-", 
        "Источник": "CAN", "Статус": "В работе"
    },
    # М1 (Транспорт)
    {
        "ID": "M1-301", "Класс": "M1", "Модель": "КАМАЗ-65115", 
        "Тяг.класс": "-", "Мощность": "280", "Масса": "10.5", 
        "Ширина": "-", "Пропуск.сп": "-", "Бункер": "20.0", "Грузопод.": "15.0", 
        "Источник": "GNSS", "Статус": "Готов"
    },
    # АМО (Орудия)
    {
        "ID": "AMO-401", "Класс": "АМО", "Модель": "Плуг ПЛН-8-40", 
        "Тяг.класс": "Req>5.0", "Мощность": "-", "Масса": "2.8", 
        "Ширина": "3.2", "Пропуск.сп": "-", "Бункер": "-", "Грузопод.": "-", 
        "Источник": "-", "Статус": "Готов"
    },
    {
        "ID": "AMO-402", "Класс": "АМО", "Модель": "Сеялка Amazone", 
        "Тяг.класс": "Req>3.0", "Мощность": "-", "Масса": "8.0", 
        "Ширина": "12.0", "Пропуск.сп": "-", "Бункер": "8.0", "Грузопод.": "-", 
        "Источник": "ISOBUS", "Статус": "Готов"
    },
    {
        "ID": "AMO-403", "Класс": "АМО", "Модель": "Опрыскиватель ОП-2500", 
        "Тяг.класс": "Req>1.4", "Мощность": "-", "Масса": "1.8", 
        "Ширина": "24.0", "Пропуск.сп": "-", "Бункер": "2.5", "Грузопод.": "-", 
        "Источник": "ISOBUS", "Статус": "Готов"
    },
]

# --- ЯДРО РАСЧЕТОВ (SOLVER & ML) ---

class LogicCore:
    def __init__(self):
        self.base_matrix = np.array([
            [100, 50, -100], # Агрессивная
            [80,  70,  -20], # Сбалансированная
            [30,  30,   30]  # Осторожная
        ])
        self.states = ["Благоприятно", "Риск", "Критично"]
        self.strategies = ["Агрессивная", "Сбалансированная", "Осторожная"]

    def get_matrix(self, operation_name):
        # Адаптация матрицы под операцию
        risk_coef = OPERATIONS[operation_name]["risk_factor"]
        matrix = self.base_matrix.copy()
        # Увеличиваем штрафы в критических состояниях в зависимости от операции
        matrix[0, 2] *= risk_coef 
        matrix[1, 2] *= risk_coef
        return matrix

    def predict_probs(self, vib, temp, moisture, wind, operation_name):
        # Имитация ML-модели (Risk-Aware)
        risk_coef = OPERATIONS[operation_name]["risk_factor"]
        
        # Нормализация
        n_vib = vib / 100.0
        n_temp = (temp - 40) / 80.0
        n_env = (moisture + wind) / 200.0
        
        # Расчет вероятности кризиса (нелинейный)
        p_crit = (n_vib * 0.4 + n_temp * 0.3 + n_env * 0.3) * risk_coef
        if p_crit > 0.95: p_crit = 0.95
        
        p_risk = (1.0 - p_crit) * 0.6
        p_good = 1.0 - p_crit - p_risk
        
        return np.array([p_good, p_risk, p_crit])

    def solve(self, matrix, probs):
        expected_vals = np.dot(matrix, probs)
        best_idx = np.argmax(expected_vals)
        
        # Робастность
        sorted_vals = np.sort(expected_vals)
        robustness = (sorted_vals[-1] - sorted_vals[-2]) / (abs(sorted_vals[-1]) + 1e-6)
        
        return best_idx, expected_vals, robustness

# --- GUI КОМПОНЕНТЫ ---

class MplCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = self.fig.add_subplot(111)
        super(MplCanvas, self).__init__(self.fig)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.core = LogicCore()
        self.setWindowTitle("СППР АПК: Интеллектуальное управление парком техники")
        self.resize(1200, 800)
        
        # Основной виджет и Layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        
        # Заголовок
        header = QLabel("Гибридная система поддержки принятия решений (Специальность 2.9.9)")
        header.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        # Вкладки
        tabs = QTabWidget()
        layout.addWidget(tabs)
        
        # Инициализация вкладок
        self.tab_fleet = QWidget()
        self.tab_context = QWidget()
        self.tab_analysis = QWidget()
        self.tab_simulation = QWidget()
        
        tabs.addTab(self.tab_fleet, "1. Парк техники")
        tabs.addTab(self.tab_context, "2. Операционный контекст")
        tabs.addTab(self.tab_analysis, "3. Анализ и Решение")
        tabs.addTab(self.tab_simulation, "4. Симуляция")
        
        self.setup_tab_fleet()
        self.setup_tab_context()
        self.setup_tab_analysis()
        self.setup_tab_simulation()
        
        # Таймер для обновления (если нужно)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_calculations)
        self.timer.start(500) # 2 раза в секунду обновление расчетов

    def setup_tab_fleet(self):
        layout = QVBoxLayout(self.tab_fleet)
        
        # Заголовки столбцов согласно Приложению А
        self.columns = [
            "ID", "Класс", "Модель", 
            "Тяг. класс (т.с.)", "Мощность (л.с.)", "Масса (т)", 
            "Ширина (м)", "Пропуск. сп. (кг/с)", "Бункер (м³)", 
            "Грузопод. (т)", "Источник данных", "Статус"
        ]
        
        # Настройка таблицы
        self.table_fleet = QTableWidget()
        self.table_fleet.setColumnCount(len(self.columns))
        self.table_fleet.setHorizontalHeaderLabels(self.columns)
        self.table_fleet.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table_fleet.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows) # Выделять всю строку
        
        # Заполнение данными
        self.load_fleet_data()
            
        layout.addWidget(self.table_fleet)
        
        # Кнопки управления
        btn_layout = QHBoxLayout()
        btn_add = QPushButton("Добавить технику")
        btn_add.clicked.connect(self.add_vehicle) # Подключаем функцию
        
        btn_del = QPushButton("Удалить выбранное")
        btn_del.clicked.connect(self.delete_vehicle) # Подключаем функцию
        
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_del)
        layout.addLayout(btn_layout)

    def load_fleet_data(self):
        """Загружает данные из списка FLEET_DATA в таблицу"""
        self.table_fleet.setRowCount(len(FLEET_DATA))
        # Ключи словаря, соответствующие столбцам
        keys = ["ID", "Класс", "Модель", "Тяг.класс", "Мощность", "Масса", 
                "Ширина", "Пропуск.сп", "Бункер", "Грузопод.", "Источник", "Статус"]
        
        for i, row_data in enumerate(FLEET_DATA):
            for j, key in enumerate(keys):
                item = QTableWidgetItem(str(row_data.get(key, "-")))
                # Можно сделать ID неизменяемым, если нужно:
                # if key == "ID": item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.table_fleet.setItem(i, j, item)

    def add_vehicle(self):
        """Добавляет новую пустую строку для ввода техники"""
        row_count = self.table_fleet.rowCount()
        self.table_fleet.insertRow(row_count)
        
        # Заполняем дефолтными значениями, чтобы не было пустых ячеек
        self.table_fleet.setItem(row_count, 0, QTableWidgetItem("NEW-001")) # ID
        self.table_fleet.setItem(row_count, 1, QTableWidgetItem("ТЭС"))     # Класс
        self.table_fleet.setItem(row_count, 11, QTableWidgetItem("Готов"))  # Статус
        
        # Остальные ячейки прочерки
        for j in range(2, 11):
            self.table_fleet.setItem(row_count, j, QTableWidgetItem("-"))
            
        # Прокручиваем к новой строке
        self.table_fleet.scrollToBottom()

    def delete_vehicle(self):
        """Удаляет выбранную строку"""
        current_row = self.table_fleet.currentRow()
        if current_row >= 0:
            # Удаляем из таблицы
            self.table_fleet.removeRow(current_row)
            # В реальном приложении здесь нужно было бы удалить и из списка FLEET_DATA,
            # но для демонстратора достаточно визуального удаления из таблицы.

    def setup_tab_context(self):
        layout = QHBoxLayout(self.tab_context)
        
        # Левая колонка: Настройки операции
        left_panel = QGroupBox("Настройка операции")
        left_layout = QFormLayout()
        
        self.combo_op = QComboBox()
        self.combo_op.addItems(OPERATIONS.keys())
        self.combo_op.currentTextChanged.connect(self.update_op_desc)
        
        self.lbl_op_desc = QLabel(OPERATIONS[list(OPERATIONS.keys())[0]]["desc"])
        self.lbl_op_desc.setWordWrap(True)
        
        self.combo_tech = QComboBox()
        self.combo_tech.addItems([f"{d['ID']} - {d['Модель']}" for d in FLEET_DATA])
        
        left_layout.addRow("Тип операции:", self.combo_op)
        left_layout.addRow("Описание:", self.lbl_op_desc)
        left_layout.addRow("Активная единица:", self.combo_tech)
        left_panel.setLayout(left_layout)
        
        # Правая колонка: Слайдеры (Телеметрия и Среда)
        right_panel = QGroupBox("Ввод данных (Симуляция датчиков)")
        right_layout = QFormLayout()
        
        self.slider_vib = QSlider(Qt.Orientation.Horizontal)
        self.slider_vib.setRange(0, 100)
        self.slider_vib.setValue(20)
        
        self.slider_temp = QSlider(Qt.Orientation.Horizontal)
        self.slider_temp.setRange(40, 120)
        self.slider_temp.setValue(80)
        
        self.slider_moist = QSlider(Qt.Orientation.Horizontal)
        self.slider_moist.setRange(0, 100)
        self.slider_moist.setValue(15)
        
        self.slider_wind = QSlider(Qt.Orientation.Horizontal)
        self.slider_wind.setRange(0, 30)
        self.slider_wind.setValue(5)
        
        right_layout.addRow("Вибрация (%):", self.slider_vib)
        right_layout.addRow("Температура ДВС (°C):", self.slider_temp)
        right_layout.addRow("Влажность почвы/зерна (%):", self.slider_moist)
        right_layout.addRow("Скорость ветра (м/с):", self.slider_wind)
        
        right_panel.setLayout(right_layout)
        
        layout.addWidget(left_panel, 1)
        layout.addWidget(right_panel, 1)

    def update_op_desc(self, text):
        self.lbl_op_desc.setText(OPERATIONS[text]["desc"])

    def setup_tab_analysis(self):
        layout = QVBoxLayout(self.tab_analysis)
        
        # Верхняя часть: Графики
        graphs_layout = QHBoxLayout()
        
        # График 1: Вероятности (ML)
        self.canvas_probs = MplCanvas(self, width=5, height=4, dpi=100)
        graphs_layout.addWidget(self.canvas_probs)
        
        # График 2: Треугольник (Районирование)
        self.canvas_triangle = MplCanvas(self, width=5, height=4, dpi=100)
        graphs_layout.addWidget(self.canvas_triangle)
        
        layout.addLayout(graphs_layout, 2)
        
        # Нижняя часть: Текстовый вывод (LLM)
        self.text_output = QTextEdit()
        self.text_output.setReadOnly(True)
        self.text_output.setStyleSheet("font-size: 14px; background-color: #f0f0f0;")
        layout.addWidget(self.text_output, 1)

    def setup_tab_simulation(self):
        layout = QVBoxLayout(self.tab_simulation)
        
        btn_run = QPushButton("Запустить суточную симуляцию")
        btn_run.clicked.connect(self.run_simulation)
        layout.addWidget(btn_run)
        
        self.canvas_sim = MplCanvas(self, width=10, height=5, dpi=100)
        layout.addWidget(self.canvas_sim)

    def update_calculations(self):
        # 1. Считываем данные
        op_name = self.combo_op.currentText()
        vib = self.slider_vib.value()
        temp = self.slider_temp.value()
        moist = self.slider_moist.value()
        wind = self.slider_wind.value()
        
        # 2. ML Предикт
        probs = self.core.predict_probs(vib, temp, moisture=moist, wind=wind, operation_name=op_name)
        
        # 3. Математика
        matrix = self.core.get_matrix(op_name)
        best_idx, exp_vals, robust = self.core.solve(matrix, probs)
        
        # 4. Обновление графиков
        self.plot_probs(probs)
        self.plot_triangle(probs, best_idx)
        
        # 5. Обновление текста (Имитация LLM)
        self.update_llm_text(op_name, best_idx, robust, probs)

    def plot_probs(self, probs):
        self.canvas_probs.axes.cla()
        colors = ['green', 'orange', 'red']
        self.canvas_probs.axes.bar(self.core.states, probs, color=colors)
        self.canvas_probs.axes.set_ylim(0, 1)
        self.canvas_probs.axes.set_title("Оценка состояния (ML-модуль)")
        self.canvas_probs.axes.grid(axis='y', linestyle='--', alpha=0.7)
        self.canvas_probs.draw()

    def plot_triangle(self, probs, best_idx):
        ax = self.canvas_triangle.axes
        ax.cla()
        
        # Рисуем треугольник (проекция P1, P2)
        ax.plot([0, 0, 1, 0], [0, 1, 0, 0], 'k-', linewidth=2)
        
        # Зоны (упрощенно)
        ax.fill_between([0, 1], [0, 0], [1, 0], color='green', alpha=0.1) # Зона 1
        ax.text(0.7, 0.1, "Агрессивная", fontsize=9)
        ax.text(0.1, 0.7, "Сбалансир.", fontsize=9)
        ax.text(0.1, 0.1, "Осторожная", fontsize=9)
        
        # Точка
        p1 = probs[0] # Благоприятно
        p2 = probs[1] # Риск
        # P3 = 1 - p1 - p2 (Критично - начало координат в этой проекции)
        
        # В этой проекции (как на скриншоте):
        # (0,0) -> P3=1 (Критично)
        # (1,0) -> P1=1 (Благоприятно)
        # (0,1) -> P2=1 (Риск)
        
        ax.plot(p1, p2, 'bo', markersize=10, label='Текущее состояние')
        
        ax.set_xlim(-0.1, 1.1)
        ax.set_ylim(-0.1, 1.1)
        ax.set_xlabel("P(Благоприятно)")
        ax.set_ylabel("P(Риск)")
        ax.set_title("Карта Районирования")
        ax.grid(True)
        self.canvas_triangle.draw()

    def update_llm_text(self, op_name, best_idx, robust, probs):
        strategy = self.core.strategies[best_idx]
        
        risk_level = "НИЗКИЙ"
        if probs[2] > 0.3: risk_level = "СРЕДНИЙ"
        if probs[2] > 0.6: risk_level = "КРИТИЧЕСКИЙ"
        
        text = f"""
        === ОТЧЕТ СИСТЕМЫ ПОДДЕРЖКИ ПРИНЯТИЯ РЕШЕНИЙ ===
        
        ОПЕРАЦИЯ: {op_name}
        ТЕКУЩИЙ УРОВЕНЬ РИСКА: {risk_level} (P_crit = {probs[2]:.2f})
        
        РЕКОМЕНДУЕМАЯ СТРАТЕГИЯ: {strategy}
        
        ОБОСНОВАНИЕ (LLM):
        На основе анализа телеметрии и внешних условий, система определила оптимальную стратегию.
        Метрика робастности решения: {robust:.2f}.
        """
        
        if best_idx == 2: # Осторожная
            text += "\nВНИМАНИЕ: Обнаружены критические отклонения параметров. Рекомендуется немедленная остановка или снижение нагрузки для предотвращения аварии."
        elif best_idx == 0:
            text += "\nУсловия благоприятные. Рекомендуется работа с максимальной производительностью."
            
        self.text_output.setText(text)

    def run_simulation(self):
        # Генерация данных для симуляции
        steps = 50
        x = np.linspace(0, 24, steps)
        
        # Сценарий: Рост вибрации к концу смены
        vib_sim = np.concatenate([np.random.normal(20, 5, 30), np.linspace(20, 90, 20)])
        
        rewards = []
        
        for v in vib_sim:
            # Упрощенный прогон
            probs = self.core.predict_probs(v, 80, 15, 5, "Вспашка (Основная обработка)")
            matrix = self.core.get_matrix("Вспашка (Основная обработка)")
            best_idx, _, _ = self.core.solve(matrix, probs)
            
            # Истинное состояние (для расчета награды)
            true_state = 2 if v > 60 else 0
            rewards.append(matrix[best_idx, true_state])
            
        ax = self.canvas_sim.axes
        ax.cla()
        ax.plot(x, np.cumsum(rewards), 'b-', label='Накопленная эффективность')
        ax.set_title("Результаты симуляции смены")
        ax.set_xlabel("Часы")
        ax.set_ylabel("Эффективность")
        ax.legend()
        ax.grid(True)
        self.canvas_sim.draw()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())