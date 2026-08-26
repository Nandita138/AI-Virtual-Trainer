from typing import List

from pydantic import BaseModel, Field


class ExerciseRequest(BaseModel):
    exercise: str = Field(..., min_length=1)


class ExerciseResponse(BaseModel):
    exercise: str
    exercise_valid: bool
    confidence: float
    reps: int
    processed_frames: int
    duration_seconds: float
    warnings: List[str] = Field(default_factory=list)
