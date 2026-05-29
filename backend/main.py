from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers.drawing import router as drawing_router


app = FastAPI(title="Air Canvas API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


app.include_router(drawing_router, prefix="/api")
