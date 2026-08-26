from app.application.services.exercise_service import ExerciseService
from app.application.services.pose_service import PoseService
from app.application.use_cases.detect_exercise import DetectExercise
import pytest

@pytest.fixture
def exercise_service():
    return ExerciseService()

@pytest.fixture
def pose_service():
    return PoseService()

@pytest.fixture
def detect_exercise(exercise_service, pose_service):
    return DetectExercise(exercise_service, pose_service)

def test_exercise_service_initialization(exercise_service):
    assert exercise_service is not None

def test_pose_service_initialization(pose_service):
    assert pose_service is not None

def test_detect_exercise_initialization(detect_exercise):
    assert detect_exercise is not None

# Add more tests for specific functionalities of ExerciseService and PoseService as needed.