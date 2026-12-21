from enum import StrEnum

class Permission(StrEnum):
    READ = "read"
    VISION = "vision"
    WORLD_WRITE = "world:write"
    DEVICE_EVENT = "device:event"
    AGENT_RUN = "agent:run"
    EXTERNAL_ACTION = "external:action"

# Potentially consequential actions are deliberately not granted by default.
DEFAULT_PERMISSIONS = {Permission.READ, Permission.VISION, Permission.WORLD_WRITE, Permission.DEVICE_EVENT}
def require_permission(granted: set[Permission], required: Permission) -> None:
    if required not in granted:
        raise PermissionError(f"Permission required: {required.value}")
