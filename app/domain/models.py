from pydantic import BaseModel
from typing import List, Optional

class PoseData(BaseModel):
    keypoints: List[float]
    confidence: float

class ExerciseDetectionResult(BaseModel):
    exercise_name: str
    repetitions: int
    pose_data: List[PoseData]
    timestamp: Optional[str] = None

class ExerciseModel(BaseModel):
    name: str
    description: str
    target_muscles: List[str]
    difficulty_level: str
    video_url: Optional[str] = None