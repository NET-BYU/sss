"""
Finds people in a frame so the live demo can hide the background.

Uses OpenCV's PP-HumanSeg model from the OpenCV model zoo, run with OpenCV's
own DNN module, so it needs no extra Python packages. setup.sh downloads it.
It takes about 20 ms per frame on a Raspberry Pi 5.
"""

from pathlib import Path

import cv2
import numpy as np
from loguru import logger

MODEL_PATH = (
    Path(__file__).parent / "models" / "human_segmentation_pphumanseg_2023mar.onnx"
)
MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "human_segmentation_pphumanseg/human_segmentation_pphumanseg_2023mar.onnx"
)

# The model looks at a 192x192 picture
MODEL_SIZE = (192, 192)


class PeopleMask:
    """Person segmentation: how likely each pixel is to be part of a person"""

    def __init__(self, model_path=MODEL_PATH):
        """
        Constructor

        Args:
            model_path (Path): ONNX model file
        """
        self.net = cv2.dnn.readNet(str(model_path))

    @classmethod
    def load(cls):
        """
        Load the model if it has been downloaded.

        Returns:
            PeopleMask | None: The person finder, or None if the model is missing
        """
        if not MODEL_PATH.exists():
            logger.info(f"No person model at {MODEL_PATH}; run demos/live/setup.sh")
            return None
        try:
            return cls()
        except cv2.error:
            logger.exception("Could not load the person model")
            return None

    def find(self, frame):
        """
        Find people in a frame.

        Args:
            frame (np.ndarray): BGR frame

        Returns:
            np.ndarray: float32 array the size of the frame, from 0 (background)
                to 1 (person)
        """
        # The model expects RGB scaled to [-1, 1]
        rgb = cv2.cvtColor(cv2.resize(frame, MODEL_SIZE), cv2.COLOR_BGR2RGB)
        blob = cv2.dnn.blobFromImage(rgb.astype(np.float32) / 127.5 - 1.0)
        self.net.setInput(blob)
        background, person = self.net.forward()[0]
        # Two-class scores to a probability (softmax of two values)
        chance = 1 / (1 + np.exp(background - person))
        return cv2.resize(chance, (frame.shape[1], frame.shape[0]))
