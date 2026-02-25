from __future__ import annotations

import numpy as np


class EnergyVAD:
    def __init__(self, threshold: float = 0.02):
        self.threshold = threshold
        self.noise_floor = 0.008
        self.noise_alpha = 0.97
        self.snr_multiplier = 2.0
        self.dynamic_offset = 0.002

    def is_speaking(self, frame_array: np.ndarray) -> bool:
        if frame_array.size == 0:
            return False
        arr = frame_array.astype(np.float32, copy=False).reshape(-1)

        # Normalize different PCM ranges (float -1..1 or int16-like ranges) to 0..1 RMS.
        peak = float(np.max(np.abs(arr))) if arr.size else 0.0
        if peak <= 1.5:
            normalized = arr
        else:
            normalized = arr / 32768.0
        rms = float(np.sqrt(np.mean(np.square(normalized)))) if normalized.size else 0.0

        # Backward compatibility: old configs used int16-style absolute thresholds (e.g., 900).
        threshold = self.threshold
        if threshold > 1.0:
            threshold = threshold / 32768.0

        threshold = float(threshold)
        dynamic_threshold = max(threshold, (self.noise_floor * self.snr_multiplier) + self.dynamic_offset)
        speaking = rms >= dynamic_threshold

        # Adapt noise floor on non-speech frames; this helps suppress steady fan hum.
        if not speaking:
            self.noise_floor = (self.noise_alpha * self.noise_floor) + ((1.0 - self.noise_alpha) * rms)
            self.noise_floor = float(max(0.001, min(0.2, self.noise_floor)))

        return speaking
