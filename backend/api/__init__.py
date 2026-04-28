from .routes.auth import router as auth_router
from .routes.users import router as users_router
from .routes.attendance import router as attendance_router
from .routes.stream import router as stream_router

__all__ = ["auth_router", "users_router", "attendance_router", "stream_router"]