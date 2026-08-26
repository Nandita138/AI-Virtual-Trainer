from app.application.services.pose_service import PoseService
from app.application.services.exercise_service import ExerciseService
from app.domain.models import ExerciseData
from app.domain.protocols import ExerciseAnalyzerProtocol

class DetectExercise:
    def __init__(self, pose_service: PoseService, exercise_service: ExerciseService):
        self.pose_service = pose_service
        self.exercise_service = exercise_service

    def execute(self, video_path: str) -> ExerciseData:
        poses = self.pose_service.detect_poses(video_path)
        exercise_data = self.exercise_service.analyze_exercises(poses)
        return exercise_data

    def register_exercise_analyzer(self, analyzer: ExerciseAnalyzerProtocol):
        self.exercise_service.register_analyzer(analyzer)