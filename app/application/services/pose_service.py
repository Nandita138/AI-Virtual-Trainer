from typing import List
import cv2
import mediapipe as mp
from app.domain.protocols import IPoseService
from app.domain.models import PoseData

class PoseService(IPoseService):
    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.pose_detector = self.mp_pose.Pose(static_image_mode=False, min_detection_confidence=0.5, min_tracking_confidence=0.5)

    def detect_pose(self, frame: List[int]) -> PoseData:
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose_detector.process(image)

        if results.pose_landmarks:
            return self._extract_pose_data(results.pose_landmarks)
        return None

    def _extract_pose_data(self, landmarks) -> PoseData:
        pose_data = []
        for landmark in landmarks.landmark:
            pose_data.append({
                'x': landmark.x,
                'y': landmark.y,
                'z': landmark.z,
                'visibility': landmark.visibility
            })
        return PoseData(landmarks=pose_data)