"""Model services shared by AI Studio and recipe-based planning."""

from .client import ModelClient
from .configuration import load_models, model_clients, model_description
from .effort import EFFORTS, with_efforts
from .service import ModelService, PROVIDERS

LocalModel = ModelClient

__all__ = [
    "EFFORTS", "LocalModel", "ModelClient", "ModelService", "PROVIDERS",
    "load_models", "model_clients", "model_description", "with_efforts",
]
