# СППР АПК: Интеллектуальная система управления парком техники

### Описание
Данный программный комплекс является практической реализацией кандидатской диссертации по специальности 2.9.9. 
Система представляет собой гибридную СППР для оперативного управления транспортно-логистическими процессами в АПК.

### Технологический стек
- **Backend:** FastAPI, SQLAlchemy (SQLite)
- **Frontend:** Streamlit, maptalks (JS)
- **Simulation:** NumPy, Requests

### Как запустить
1. Установите зависимости: `pip install -r requirements.txt`
2. Запустите Backend: `uvicorn backend:app --reload`
3. Запустите Frontend: `streamlit run frontend.py`
4. Запустите Симулятор: `python simulator.py`