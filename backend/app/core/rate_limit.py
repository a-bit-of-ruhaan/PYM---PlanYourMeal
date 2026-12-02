from slowapi import Limiter

from app.api.dependencies import authenticated_rate_key

limiter = Limiter(
    key_func=authenticated_rate_key,
    default_limits=["120/minute"],
)
