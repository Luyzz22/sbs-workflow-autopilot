from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from .audit.router import router as audit_router
from .workflows.router import router as workflows_router
from .approvals.router import router as approvals_router
from .evidence.router import router as evidence_router
from .steps.router import router as steps_router
from .connectors.router import router as connectors_router

app = FastAPI(title="SBS Workflow Autopilot API", version="0.1.0")

app.include_router(steps_router)
app.include_router(connectors_router)

app.include_router(audit_router)
app.include_router(workflows_router)
app.include_router(approvals_router)
app.include_router(evidence_router)

TENANT_HEADER = "x-tenant-id"
EXEMPT_PATHS = {"/health", "/ready"}

@app.middleware("http")
async def require_tenant_id(request: Request, call_next):
    if request.url.path in EXEMPT_PATHS:
        return await call_next(request)

    tenant_id = request.headers.get(TENANT_HEADER)
    if not tenant_id:
        # deterministisch 400 statt Exception bubbling -> 500
        return JSONResponse(
            status_code=400,
            content={"detail": f"Missing required header: {TENANT_HEADER}"}
        )

    request.state.tenant_id = tenant_id
    response = await call_next(request)
    response.headers[TENANT_HEADER] = tenant_id
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/ready")
def ready():
    return {"status": "ready"}

@app.get("/whoami")
def whoami(request: Request):
    return {"tenant_id": getattr(request.state, "tenant_id", None)}
