import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from . import ai, config, logic, seed
from .db import Base, Session, engine
from .routes_accounts import router as accounts
from .routes_complaints import router as complaints
from .routes_manage import router as manage

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("civic")


async def _escalation_loop():
    def tick():
        with Session() as db:
            return logic.escalate_overdue(db)

    while True:
        try:
            await run_in_threadpool(tick)
        except Exception:
            log.exception("escalation check failed")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with Session() as db:
        seed.run(db)
    log.info("AI mode: %s", await run_in_threadpool(ai.load))
    task = asyncio.create_task(_escalation_loop())
    yield
    task.cancel()


app = FastAPI(title="Civic Intelligence Platform", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")
for router in (accounts, complaints, manage):
    app.include_router(router, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True, "ai": ai.mode(), "demo": config.DEMO_MODE}


if config.FRONTEND_DIST.exists():
    app.frontend("/", directory=config.FRONTEND_DIST, fallback="index.html")
