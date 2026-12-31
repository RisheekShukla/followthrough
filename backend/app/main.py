import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware

from app.api.public import beta, tracking
from app.api.v1 import account, auth, messages, tracked_messages
from app.core.config import get_settings
from app.services import alerts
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

_error_quiet = alerts.Quiet(settings.alert_error_quiet_minutes * 60)


@app.middleware("http")
async def report_unexpected_errors(request: Request, call_next):
    """Email the people who run the service when a request fails in a way nobody planned for.

    The alert names the kind of error, the line of our code and the route pattern. It leaves
    out the error text, the address requested and who asked, since those can hold tracking
    tokens or personal data.
    """
    try:
        return await call_next(request)
    except Exception as error:
        if alerts.enabled():
            where = "unknown"
            trace = error.__traceback__
            while trace:
                filename = trace.tb_frame.f_code.co_filename.replace("\\", "/")
                if "/app/app/" in filename or filename.startswith("app/"):
                    where = f"{filename.rsplit('/app/', 1)[-1]}:{trace.tb_lineno}"
                trace = trace.tb_next
            route = getattr(request.scope.get("route"), "path", "unknown")
            kind = type(error).__name__
            count = _error_quiet.allow(f"{kind}|{where}")
            if count:
                alerts.send_in_background(
                    alerts.crash(kind, where, f"{request.method} {route}", count)
                )
        raise


app.include_router(auth.router)
app.include_router(tracked_messages.router)
app.include_router(messages.router)
app.include_router(account.router)
app.include_router(beta.router)
app.include_router(tracking.router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
