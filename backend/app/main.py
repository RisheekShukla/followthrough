from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.api.public import tracking
from app.api.v1 import auth, messages, tracked_messages
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title="Email Engagement API", version="0.1.0")

# Used only to carry OAuth state and nonce during the Google sign-in handshake.
# Login sessions themselves are server-side rows (see app.core.auth).
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="oauth_state",
    max_age=600,
    same_site="lax",
    https_only=settings.is_production,
)

app.include_router(auth.router)
app.include_router(tracked_messages.router)
app.include_router(messages.router)
app.include_router(tracking.router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
