import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware

from app.api.public import beta, tracking
from app.api.v1 import account, auth, messages, tracked_messages
from app.core.config import get_settings
from app.services.maintenance import sweep

settings = get_settings()
logger = logging.getLogger(__name__)


async def _housekeeping(interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            await run_in_threadpool(sweep)
        except Exception:
            logger.exception("housekeeping sweep failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    interval = settings.sweep_interval_seconds
    task = asyncio.create_task(_housekeeping(interval)) if interval > 0 else None
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Email Engagement API", version="0.1.0", lifespan=lifespan)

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
app.include_router(account.router)
app.include_router(beta.router)
app.include_router(tracking.router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
