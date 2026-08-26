from typing import Dict, Type

class ExerciseRegistry:
    def __init__(self):
        self._exercises: Dict[str, Type] = {}

    def register_exercise(self, name: str, exercise_cls: Type):
        if name in self._exercises:
            raise ValueError(f"Exercise '{name}' is already registered.")
        self._exercises[name] = exercise_cls

    def get_exercise(self, name: str) -> Type:
        exercise_cls = self._exercises.get(name)
        if exercise_cls is None:
            raise ValueError(f"Exercise '{name}' is not registered.")
        return exercise_cls

    def list_exercises(self) -> Dict[str, Type]:
        return self._exercises.copy()