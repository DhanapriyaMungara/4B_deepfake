"""
SecureX PS-CYBER-02 Multimodal Deepfake Detection & Authenticity Verification Engine.

All detection agents operate locally on CPU by default, preserve raw uncalibrated
scores separately from calibrated probabilities, and gracefully report unavailable
or inconclusive states instead of fabricating results.
"""

from .orchestrator import MediaOrchestrator

__all__ = ["MediaOrchestrator"]
