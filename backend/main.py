from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
import uvicorn
from contextlib import asynccontextmanager

from database import get_db, engine
from models import Base
from routers import auth, flights, trains, taxis, bikes, payments, users
from config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(
    title="Travel Booking API",
    description="Comprehensive travel booking system for flights, trains, taxis, and bikes",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(flights.router, prefix="/api/flights", tags=["flights"])
app.include_router(trains.router, prefix="/api/trains", tags=["trains"])
app.include_router(taxis.router, prefix="/api/taxis", tags=["taxis"])
app.include_router(bikes.router, prefix="/api/bikes", tags=["bikes"])
app.include_router(payments.router, prefix="/api/payments", tags=["payments"])

@app.get("/")
async def root():
    return {"message": "Travel Booking API", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
