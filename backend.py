# backend.py
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, Column, String, Float, Integer
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel
from typing import List, Optional
import json
from fastapi.staticfiles import StaticFiles
import os

# --- 1. НАСТРОЙКА БАЗЫ ДАННЫХ SQLITE ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./fleet_data.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class VehicleDB(Base):
    __tablename__ = "fleet"
    id = Column(String, primary_key=True, index=True)
    v_class = Column(String)
    model = Column(String)
    traction_class = Column(String)
    power = Column(String)
    status = Column(String)
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)

Base.metadata.create_all(bind=engine)

# --- 2. PYDANTIC СХЕМЫ ---
class VehicleSchema(BaseModel):
    id: str
    v_class: str
    model: str
    traction_class: str
    power: str
    status: str
    lat: Optional[float] = None
    lon: Optional[float] = None
    class Config:
        orm_mode = True

class TelemetryUpdate(BaseModel):
    lat: float
    lon: float
    status: str

# --- 3. FASTAPI ПРИЛОЖЕНИЕ ---
app = FastAPI(title="СППР АПК Backend API")

if not os.path.exists("static"):
    os.makedirs("static")

# Разрешаем FastAPI раздавать файлы из папки static
app.mount("/static", StaticFiles(directory="static"), name="static")

# ВАЖНО: Разрешаем CORS, чтобы JS из Streamlit мог делать запросы
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # В продакшене тут будет URL фронтенда
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/fleet", response_model=List[VehicleSchema])
def get_fleet(db: Session = Depends(get_db)):
    return db.query(VehicleDB).all()

@app.post("/init_db")
def initialize_database(db: Session = Depends(get_db)):
    # Данные для ваших новых полей в Омской области
    fleet_data = [
        {"id": "TES-101", "v_class": "ТЭС", "model": "RSM 2375", "t_class": "5.0", "p": "380", "lat": 54.938, "lon": 71.398},
        {"id": "M1-301", "v_class": "M1", "model": "КАМАЗ-65115", "t_class": "-", "p": "280", "lat": 54.939, "lon": 71.405},
        {"id": "STK-201", "v_class": "СТК", "model": "Torum 785", "t_class": "-", "p": "520", "lat": 54.935, "lon": 71.400},
        {"id": "M1-302", "v_class": "M1", "model": "ГАЗ-3309", "t_class": "-", "p": "136", "lat": 54.932, "lon": 71.410}
    ]

    for data in fleet_data:
        v = db.query(VehicleDB).filter(VehicleDB.id == data["id"]).first()
        if v:
            # Если трактор уже есть — просто обновляем ему координаты
            v.lat, v.lon = data["lat"], data["lon"]
        else:
            # Если нет — создаем
            new_v = VehicleDB(
                id=data["id"], v_class=data["v_class"], model=data["model"],
                traction_class=data["t_class"], power=data["p"], 
                status="В работе", lat=data["lat"], lon=data["lon"]
            )
            db.add(new_v)
    db.commit()
    return {"message": "БД синхронизирована с новыми координатами"}

@app.post("/update_telemetry/{vehicle_id}")
def update_telemetry(vehicle_id: str, data: TelemetryUpdate, db: Session = Depends(get_db)):
    vehicle = db.query(VehicleDB).filter(VehicleDB.id == vehicle_id).first()
    if vehicle:
        vehicle.lat = data.lat
        vehicle.lon = data.lon
        vehicle.status = data.status
        db.commit()
        return {"message": "OK"}
    return {"error": "Not found"}

# Эндпоинт для отдачи полей (GeoJSON)
@app.get("/fields")
def get_fields():
    try:
        with open("fields.geojson", "r", encoding="utf-8") as f:
            return JSONResponse(content=json.load(f))
    except FileNotFoundError:
        return {"error": "Файл fields.geojson не найден"}

# Добавьте в модели БД
class TaskDB(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    op_type = Column(String)
    field_name = Column(String)
    vehicle_id = Column(String)
    status = Column(String) # "Pending", "In Progress", "Completed"

# В функцию initialize_database обновите координаты на стоянку:
# Центр стоянки примерно [71.438, 54.932]
@app.post("/init_db")
def initialize_database(db: Session = Depends(get_db)):
    db.query(VehicleDB).delete()
    db.query(TaskDB).delete()
    
    parking_lat, parking_lon = 54.9325, 71.438
    
    initial_fleet = [
        VehicleDB(id="TES-101", v_class="M3", model="RSM 2375", traction_class="5.0", power="380", status="Готов", lat=parking_lat, lon=parking_lon),
        VehicleDB(id="STK-201", v_class="M2", model="Torum 785", traction_class="-", power="520", status="Готов", lat=parking_lat, lon=parking_lon),
        VehicleDB(id="M1-301", v_class="M1", model="КАМАЗ-65115", traction_class="-", power="280", status="Готов", lat=parking_lat, lon=parking_lon),
    ]
    db.add_all(initial_fleet)
    db.commit()
    return {"message": "Техника на стоянке, база готова"}

# Добавьте эндпоинты для задач
@app.post("/tasks/create")
def create_task(op: str, field: str, vid: str, db: Session = Depends(get_db)):
    new_task = TaskDB(op_type=op, field_name=field, vehicle_id=vid, status="Pending")
    db.add(new_task)
    db.commit()
    return {"status": "Task Created"}

@app.get("/tasks/active")
def get_active_tasks(db: Session = Depends(get_db)):
    return db.query(TaskDB).filter(TaskDB.status == "In Progress").all()