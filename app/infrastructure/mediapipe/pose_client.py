from mediapipe import solutions as mp_solutions

class PoseClient:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PoseClient, cls).__new__(cls)
            cls._instance.pose = mp_solutions.pose.Pose(static_image_mode=False,
                                                         model_complexity=2,
                                                         enable_segmentation=False,
                                                         min_detection_confidence=0.5,
                                                         min_tracking_confidence=0.5)
        return cls._instance

    def detect_pose(self, image):
        results = self.pose.process(image)
        return results.pose_landmarks if results.pose_landmarks else None

    def close(self):
        self.pose.close()