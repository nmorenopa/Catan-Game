from fastapi import FastAPI
from routes import router

app = FastAPI(title="Catan API")
app.include_router(router)
