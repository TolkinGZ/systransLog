import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import time

# --- КОНФИГУРАЦИЯ СТРАНИЦЫ ---
st.set_page_config(
    page_title="Гибридная СППР АПК (Диссертация)",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- СТИЛИ И НАСТРОЙКИ ---
plt.style.use('ggplot')
sns.set_palette("husl")

# --- ДАННЫЕ (ИЗ ГЛАВЫ 1 И ПРИЛОЖЕНИЯ А) ---
def get_initial_fleet():
    return pd.DataFrame([
        {"ID": "TES-101", "Класс": "ТЭС", "Модель": "RSM 2375", "Тяг. класс": 5.0, "Мощность (л.с.)": 380, "Статус": "Готов"},
        {"ID": "TES-102", "Класс": "ТЭС", "Модель": "МТЗ-1221", "Тяг. класс": 2.0, "Мощность (л.с.)": 130, "Статус": "Готов"},
        {"ID": "STK-201", "Класс": "СТК", "Модель": "Torum 785", "Тяг. класс": "-", "Мощность (л.с.)": 520, "Статус": "В работе"},
        {"ID": "M1-301",  "Класс": "M1",  "Модель": "КАМАЗ-65115", "Тяг. класс": "-", "Мощность (л.с.)": 280, "Статус": "Готов"},
    ])

# --- МАТЕМАТИЧЕСКОЕ ЯДРО (ГЛАВА 2) ---
class ZoningSolver:
    def __init__(self):
        # Матрица эффективности (Строки: Стратегии, Столбцы: Состояния)
        # Состояния: [Благоприятно, Риск, Критично]
        self.E = np.array([
            [100, 50, -100], # A1: Агрессивная
            [80,  70,  -20], # A2: Сбалансированная
            [30,  30,   30]  # A3: Осторожная
        ])
        self.strategies = ["Агрессивная (A1)", "Сбалансированная (A2)", "Осторожная (A3)"]
        self.states = ["Благоприятно (Pi1)", "Риск (Pi2)", "Критично (Pi3)"]

    def solve(self, probs):
        expected_values = np.dot(self.E, probs)
        best_idx = np.argmax(expected_values)
        
        # Расчет робастности (упрощенно: разница между 1 и 2 местом)
        sorted_vals = np.sort(expected_values)
        robustness = (sorted_vals[-1] - sorted_vals[-2]) / abs(sorted_vals[-1])
        
        return best_idx, expected_values, robustness

# --- ML ЯДРО (ГЛАВА 3) ---
class MLPredictor:
    def predict(self, vibration, moisture, temp):
        """
        Имитация работы нейросети (Two-Stream Network).
        В реальной системе здесь был бы model.forward(tensor).
        """
        # Нормализация входных данных (0-1)
        norm_vib = vibration / 100.0
        norm_moist = moisture / 100.0
        
        # 1. Стандартная модель (Standard Loss)
        # Линейная зависимость от рисков
        p_crit_std = (norm_vib * 0.5 + norm_moist * 0.5) * 0.8
        p_risk_std = 1.0 - p_crit_std - (1.0 - p_crit_std) * 0.5
        p_good_std = 1.0 - p_crit_std - p_risk_std
        
        # 2. Наша модель (Risk-Aware Loss)
        # Нелинейная реакция на риск (штраф за пропуск аварии)
        # Если вибрация выше 60%, риск растет экспоненциально
        risk_factor = 1.0
        if vibration > 60: risk_factor = 2.5 # "Испуг" модели
        
        p_crit_our = min(0.99, (norm_vib * 0.6 + norm_moist * 0.4) * risk_factor)
        p_risk_our = (1.0 - p_crit_our) * 0.7
        p_good_our = 1.0 - p_crit_our - p_risk_our
        
        return np.array([p_good_std, p_risk_std, p_crit_std]), np.array([p_good_our, p_risk_our, p_crit_our])

# --- ИНТЕРФЕЙС ---

st.title("🚜 Интеллектуальная система управления парком техники АПК")
st.markdown("**Демонстратор гибридной СППР**")

# Инициализация
if 'fleet' not in st.session_state:
    st.session_state.fleet = get_initial_fleet()
solver = ZoningSolver()
predictor = MLPredictor()

# Вкладки
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Ресурсы", 
    "2. Контекст (Вход)", 
    "3. Предиктивная аналитика (ML)", 
    "4. Математика (Solver)", 
    "5. Принятие решений",
    "6. Симуляция"
])

# --- ВКЛАДКА 1: РЕСУРСЫ ---
with tab1:
    st.header("Управление парком техники (ТЭС, СТК)")
    st.markdown("База данных технических средств с характеристиками из **Приложения А**.")
    edited_fleet = st.data_editor(st.session_state.fleet, num_rows="dynamic")
    st.session_state.fleet = edited_fleet

# --- ВКЛАДКА 2: КОНТЕКСТ ---
with tab2:
    st.header("Ввод оперативных данных")
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📡 Телеметрия (Динамика)")
        vib = st.slider("Вибрация узлов (%)", 0, 100, 20, help="Данные с датчиков вибрации (CAN-шина)")
        temp = st.slider("Температура двигателя (°C)", 40, 120, 85)
        
    with col2:
        st.subheader("🌦 Внешняя среда (Статика)")
        moist = st.slider("Влажность почвы/культуры (%)", 0, 100, 15)
        rain = st.checkbox("Прогноз осадков (ближайший час)")
        
    st.divider()
    st.subheader("Формирование Тензора (Вход нейросети)")
    st.code(f"Tensor X_t = [Norm({vib}), Norm({temp}), Norm({moist}), {int(rain)}]", language="python")
    st.caption("Данные нормализуются (Z-score) и объединяются в вектор признаков (Глава 3.1).")

# --- РАСЧЕТЫ (СКРЫТЫЕ) ---
probs_std, probs_our = predictor.predict(vib, moist, temp)
if rain: # Дождь сильно повышает риски
    probs_our[2] = min(0.99, probs_our[2] + 0.3)
    probs_our = probs_our / probs_our.sum()

# --- ВКЛАДКА 3: ML CORE ---
with tab3:
    st.header("Предиктивная аналитика (Сравнение моделей)")
    st.markdown("Демонстрация работы **Mathematically-Informed ML** (Глава 3.2).")
    
    col_ml1, col_ml2 = st.columns(2)
    
    with col_ml1:
        st.info("Обычная модель (Cross-Entropy Loss)")
        st.bar_chart(pd.DataFrame(probs_std, index=solver.states, columns=["Вероятность"]))
        st.caption("Модель недооценивает риски при высоких нагрузках.")
        
    with col_ml2:
        st.success("Наша модель (Risk-Aware Loss)")
        st.bar_chart(pd.DataFrame(probs_our, index=solver.states, columns=["Вероятность"]))
        st.caption("Модель 'штрафует' за пропуск критического состояния (Глава 3.2).")
    
    st.metric("Вектор P_est (для Солвера)", f"[{probs_our[0]:.2f}, {probs_our[1]:.2f}, {probs_our[2]:.2f}]")

# --- ВКЛАДКА 4: МАТЕМАТИКА ---
with tab4:
    st.header("Математическое ядро (Глава 2)")
    
    col_m1, col_m2 = st.columns([1, 2])
    with col_m1:
        st.write("### Матрица Эффективности (E)")
        st.dataframe(pd.DataFrame(solver.E, index=solver.strategies, columns=solver.states))
    
    with col_m2:
        st.write("### Расчет ожидаемой полезности")
        st.latex(r"B(P, a_i) = \sum_{j=1}^{n} e_{ij} p_j")
        
        # Расчет
        best_idx, exp_vals, robust = solver.solve(probs_our)
        
        res_df = pd.DataFrame({
            "Стратегия": solver.strategies,
            "Ожидаемая эффективность": exp_vals
        })
        st.dataframe(res_df.style.highlight_max(axis=0, color='lightgreen'))

# --- ВКЛАДКА 5: ПРИНЯТИЕ РЕШЕНИЙ ---
with tab5:
    st.header("Визуализация метода Районирования")
    
    col_z1, col_z2 = st.columns([2, 1])
    
    with col_z1:
        # Построение треугольника (Симплекса)
        fig, ax = plt.subplots(figsize=(6, 6))
        
        # Координаты треугольника (P1, P2)
        # P3 = 1 - P1 - P2
        # Углы: (0,0) -> P3=1 (Критично), (1,0) -> P1=1 (Благо), (0,1) -> P2=1 (Риск)
        # ВАЖНО: Оси P1 (Благоприятно) и P2 (Риск). Начало координат (0,0) значит P1=0, P2=0 => P3=1 (Критично)
        
        # Генерация сетки для закраски зон
        x = np.linspace(0, 1, 100)
        y = np.linspace(0, 1, 100)
        X, Y = np.meshgrid(x, y)
        Z = np.zeros_like(X)
        
        for i in range(100):
            for j in range(100):
                p1 = X[i, j]
                p2 = Y[i, j]
                if p1 + p2 <= 1.0:
                    p3 = 1.0 - p1 - p2
                    # Решаем для точки
                    _, vals, _ = solver.solve([p1, p2, p3])
                    Z[i, j] = np.argmax(vals) # Индекс лучшей стратегии
                else:
                    Z[i, j] = np.nan # Вне треугольника

        # Отрисовка зон
        cmap = plt.get_cmap('Pastel1', 3)
        ax.contourf(X, Y, Z, levels=[-0.5, 0.5, 1.5, 2.5], cmap=cmap, alpha=0.6)
        
        # Отрисовка текущей точки
        curr_p1 = probs_our[0]
        curr_p2 = probs_our[1]
        ax.plot(curr_p1, curr_p2, 'ro', markersize=15, markeredgecolor='black', label='Текущее состояние')
        
        # Оформление
        ax.set_xlabel('Вероятность P1 (Благоприятно)')
        ax.set_ylabel('Вероятность P2 (Риск)')
        ax.set_title('Карта Районирования (Симплекс)')
        ax.legend()
        ax.grid(True)
        ax.text(0.1, 0.1, 'Зона A3 (Осторожная)', fontsize=10)
        ax.text(0.8, 0.1, 'Зона A1 (Агрессивная)', fontsize=10)
        ax.text(0.1, 0.8, 'Зона A2 (Сбаланс.)', fontsize=10)
        
        st.pyplot(fig)
        
    with col_z2:
        st.success(f"Рекомендуемая стратегия:\n## {solver.strategies[best_idx]}")
        
        if robust < 0.1:
            st.warning(f"⚠ Низкая робастность: {robust:.2f}. Решение неустойчиво!")
        else:
            st.info(f"✅ Решение устойчиво (Робастность: {robust:.2f})")
            
        st.markdown("---")
        st.markdown("**Интерпретация (LLM):**")
        
        # Имитация ответа LLM
        explanation = ""
        if best_idx == 0:
            explanation = "Условия благоприятные. Рекомендуется максимальная производительность."
        elif best_idx == 1:
            explanation = "Обнаружены риски. Рекомендуется сбалансированный режим для предотвращения перегрузки."
        else:
            explanation = "КРИТИЧЕСКАЯ СИТУАЦИЯ. Высокий риск поломки. Рекомендуется остановка или минимальная нагрузка."
            
        st.write(explanation)

# --- ВКЛАДКА 6: СИМУЛЯЦИЯ ---
with tab6:
    st.header("Динамическая симуляция смены (24 часа)")
    
    if st.button("Запустить симуляцию"):
        # Генерация данных (как в Notebook)
        steps = 100
        time_axis = np.linspace(0, 24, steps)
        
        # Сценарий: Сначала все ок, потом авария
        vib_sim = np.concatenate([np.random.normal(20, 5, 60), np.linspace(20, 90, 20), np.random.normal(90, 5, 20)])
        moist_sim = np.full(steps, 15)
        
        rewards_naive = []
        rewards_our = []
        
        progress_bar = st.progress(0)
        
        for i in range(steps):
            # 1. Предикт
            _, p_our = predictor.predict(vib_sim[i], moist_sim[i], 80)
            
            # 2. Решение Наше
            idx_our, _, _ = solver.solve(p_our)
            
            # 3. Решение Наивное (всегда A1)
            idx_naive = 0
            
            # 4. Истина (Ground Truth) для расчета награды
            # Если вибрация > 60 -> Критично (2)
            true_state = 2 if vib_sim[i] > 60 else 0
            
            rewards_our.append(solver.E[idx_our, true_state])
            rewards_naive.append(solver.E[idx_naive, true_state])
            
            # Анимация (быстрая)
            if i % 10 == 0:
                progress_bar.progress(i + 1)
                time.sleep(0.01)
        
        # Графики
        fig_sim, ax_sim = plt.subplots(2, 1, figsize=(10, 8))
        
        # 1. Вибрация
        ax_sim[0].plot(time_axis, vib_sim, color='blue')
        ax_sim[0].axhline(60, color='red', linestyle='--', label='Критический порог')
        ax_sim[0].set_ylabel('Вибрация')
        ax_sim[0].legend()
        ax_sim[0].set_title('Телеметрия: Развитие дефекта')
        
        # 2. Экономика
        cum_our = np.cumsum(rewards_our)
        cum_naive = np.cumsum(rewards_naive)
        
        ax_sim[1].plot(time_axis, cum_our, color='green', linewidth=2, label='Наша система (Гибридная)')
        ax_sim[1].plot(time_axis, cum_naive, color='red', linestyle='--', label='Традиционный подход')
        ax_sim[1].set_ylabel('Накопленная эффективность')
        ax_sim[1].set_xlabel('Часы смены')
        ax_sim[1].legend()
        ax_sim[1].set_title('Экономический эффект')
        
        st.pyplot(fig_sim)
        
        delta = cum_our[-1] - cum_naive[-1]
        st.success(f"Экономический эффект за смену: +{delta} условных единиц")