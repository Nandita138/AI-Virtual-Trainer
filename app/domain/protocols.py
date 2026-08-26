from abc import ABC, abstractmethod

class PoseAnalyzer(ABC):
    @abstractmethod
    def analyze_pose(self, frame):
        pass

class ExerciseAnalyzer(ABC):
    @abstractmethod
    def validate_exercise(self, poses):
        pass

    @abstractmethod
    def count_repetitions(self, poses):
        pass

class ExerciseRegistry(ABC):
    @abstractmethod
    def register_exercise(self, exercise_name: str, analyzer: ExerciseAnalyzer):
        pass

    @abstractmethod
    def get_analyzer(self, exercise_name: str) -> ExerciseAnalyzer:
        pass