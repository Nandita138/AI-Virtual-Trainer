from typing import List, Dict, Any

class ExerciseRepository:
    def __init__(self):
        self.exercises = []

    def add_exercise(self, exercise: Dict[str, Any]) -> None:
        self.exercises.append(exercise)

    def get_all_exercises(self) -> List[Dict[str, Any]]:
        return self.exercises

    def clear_exercises(self) -> None:
        self.exercises.clear()