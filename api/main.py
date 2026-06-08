from fastapi import FastAPI

from api.routers import context_packs, exports, inbox, privacy, recipes


app = FastAPI(title="Personal Open Notebook API")

app.include_router(inbox.router, prefix="/api/inbox", tags=["inbox"])
app.include_router(context_packs.router, prefix="/api/context-packs", tags=["context-packs"])
app.include_router(recipes.router, prefix="/api/recipes", tags=["recipes"])
app.include_router(privacy.router, prefix="/api/privacy", tags=["privacy"])
app.include_router(exports.router, prefix="/api/exports", tags=["exports"])


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
