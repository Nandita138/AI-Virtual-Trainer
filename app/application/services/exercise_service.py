from typing import List, Dict
from app.domain.models import Exercise
from app.domain.protocols import IExerciseService
from app.application.services.pose_service import PoseService

class ExerciseService(IExerciseService):
    def __init__(self, pose_service: PoseService):
        self.pose_service = pose_service
        self.exercise_registry = {}

    def register_exercise(self, name: str, analyzer):
        self.exercise_registry[name] = analyzer

    def analyze_exercise(self, video_frames: List, exercise_name: str) -> Dict:
        if exercise_name not in self.exercise_registry:
            raise ValueError(f"Exercise '{exercise_name}' is not registered.")
        
        analyzer = self.exercise_registry[exercise_name]
        poses = self.pose_service.detect_poses(video_frames)
        repetitions = analyzer.count_repetitions(poses)
        
        return {
            "exercise": exercise_name,
            "repetitions": repetitions
        }