from .base import BackendUnavailable
from .lightweight import LightweightBackend
def create_backend(config,**kwargs):
    kind=config.get("backend","lightweight")
    if kind=="lightweight": return LightweightBackend(config)
    if kind=="isaac_sim":
        from .isaac_sim import IsaacSimBackend
        return IsaacSimBackend(config,**kwargs)
    raise BackendUnavailable(f"未知 backend: {kind}")
