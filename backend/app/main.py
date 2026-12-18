from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.config import settings

app = FastAPI(title="Smart PAC API", version="0.1.0",
              description="Clinical decision support for preoperative anaesthesia assessment. PROTOTYPE - not clinically validated.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": {"code": "validation_error", "message": "Request failed validation", "errors": jsonable(exc.errors())}})


def jsonable(errors):
    return [{k: (str(v) if k == "ctx" else v) for k, v in e.items() if k != "input"} for e in errors]


@app.get("/api/health")
def health():
    return {"status": "ok", "env": settings.env, "unreviewed_rules_enabled": settings.allow_unreviewed_rules}
