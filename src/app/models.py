import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class WorkoutSet(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    date: datetime.date = Field(index=True)
    time: str
    exercise_name: str = Field(index=True)
    equipment_type: str
    weight: float
    barbell_weight_included: bool = True
    set_number: int
    reps: int
    rir: Optional[float] = None
    rpe: Optional[float] = None
    calculated_volume: Optional[float] = None
    estimated_1rm: Optional[float] = None
    notes: Optional[str] = None

class CardioSession(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    date: datetime.date = Field(index=True)
    activity_type: str = Field(index=True)
    duration_minutes: float
    distance_km: Optional[float] = None
    avg_heart_rate: Optional[int] = None
    calories_burned: Optional[float] = None
    notes: Optional[str] = None

class DailyMetric(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    date: datetime.date = Field(index=True, unique=True)
    morning_weight_kg: Optional[float] = None
    steps: Optional[int] = None
    sleep_hours: Optional[float] = None
    sleep_score: Optional[int] = None
    resting_heart_rate: Optional[int] = None
    
    # Sunday measurements
    neck_cm: Optional[float] = None
    chest_cm: Optional[float] = None
    waist_cm: Optional[float] = None
    hips_cm: Optional[float] = None
    bicep_l_cm: Optional[float] = None
    bicep_r_cm: Optional[float] = None
    thigh_l_cm: Optional[float] = None
    thigh_r_cm: Optional[float] = None
    calf_l_cm: Optional[float] = None
    calf_r_cm: Optional[float] = None
    notes: Optional[str] = None
