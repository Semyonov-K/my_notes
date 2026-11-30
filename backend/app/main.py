from fastapi import FastAPI
from backend.app.api.users import router as users_router
from backend.app.api.notes import router as notes_router


app = FastAPI()
app.include_router(users_router)
app.include_router(notes_router)


@app.get("/")
async def root():
    return {"message": "Hello World"}
