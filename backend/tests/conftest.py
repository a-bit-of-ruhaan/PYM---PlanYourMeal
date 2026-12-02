import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "phase-two-test-secret-that-is-long-enough-for-hs256",
)
os.environ.setdefault("GEMINI_API_KEY", "phase-two-test-api-key")
