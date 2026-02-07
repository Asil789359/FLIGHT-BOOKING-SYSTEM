from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Taxi, Booking, User, BookingStatus
from routers.auth import get_current_user

router = APIRouter()

# Pydantic models
class TaxiResponse(BaseModel):
    id: int
    driver_name: str
    vehicle_type: str
    vehicle_number: str
    base_fare: float
    per_km_rate: float
    is_available: bool
    current_location: Optional[str]

    class Config:
        from_attributes = True

class TaxiBooking(BaseModel):
    taxi_id: int
    pickup_location: str
    dropoff_location: str
    pickup_time: datetime
    passenger_count: int = 1
    special_requests: Optional[str] = None

class TaxiFareEstimate(BaseModel):
    pickup_location: str
    dropoff_location: str
    vehicle_type: Optional[str] = None

# Routes
@router.get("/available", response_model=List[TaxiResponse])
async def get_available_taxis(
    vehicle_type: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(Taxi).filter(Taxi.is_available == True)
    
    if vehicle_type:
        query = query.filter(Taxi.vehicle_type == vehicle_type)
    
    if location:
        query = query.filter(Taxi.current_location.ilike(f"%{location}%"))
    
    taxis = query.all()
    return taxis

@router.get("/{taxi_id}", response_model=TaxiResponse)
async def get_taxi(taxi_id: int, db: Session = Depends(get_db)):
    taxi = db.query(Taxi).filter(Taxi.id == taxi_id).first()
    if not taxi:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Taxi not found"
        )
    return taxi

@router.get("/", response_model=List[TaxiResponse])
async def get_all_taxis(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    taxis = db.query(Taxi).offset(skip).limit(limit).all()
    return taxis

@router.post("/estimate-fare")
async def estimate_fare(
    fare_request: TaxiFareEstimate,
    db: Session = Depends(get_db)
):
    # For demo purposes, we'll use a simple distance calculation
    # In a real app, you'd use Google Maps API or similar
    
    # Find available taxis of the requested type
    query = db.query(Taxi).filter(Taxi.is_available == True)
    
    if fare_request.vehicle_type:
        query = query.filter(Taxi.vehicle_type == fare_request.vehicle_type)
    
    taxi = query.first()
    if not taxi:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No available taxis found"
        )
    
    # Simple distance estimation (in real app, use actual distance calculation)
    # For demo, we'll assume 10km distance
    estimated_distance = 10.0  # km
    
    estimated_fare = taxi.base_fare + (taxi.per_km_rate * estimated_distance)
    
    return {
        "estimated_distance_km": estimated_distance,
        "estimated_fare": estimated_fare,
        "base_fare": taxi.base_fare,
        "per_km_rate": taxi.per_km_rate,
        "vehicle_type": taxi.vehicle_type
    }

@router.post("/book")
async def book_taxi(
    booking: TaxiBooking,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if taxi exists and is available
    taxi = db.query(Taxi).filter(Taxi.id == booking.taxi_id).first()
    if not taxi:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Taxi not found"
        )
    
    if not taxi.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Taxi is not available"
        )
    
    # Generate booking reference
    import random
    import string
    booking_ref = "TX" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    
    # Calculate fare (simplified - in real app, calculate actual distance)
    estimated_distance = 10.0  # km (placeholder)
    total_amount = taxi.base_fare + (taxi.per_km_rate * estimated_distance)
    
    # Create booking
    db_booking = Booking(
        user_id=current_user.id,
        booking_reference=booking_ref,
        taxi_id=booking.taxi_id,
        booking_type="taxi",
        status=BookingStatus.PENDING,
        pickup_location=booking.pickup_location,
        dropoff_location=booking.dropoff_location,
        pickup_time=booking.pickup_time,
        total_amount=total_amount,
        passenger_count=booking.passenger_count,
        special_requests=booking.special_requests
    )
    
    # Mark taxi as unavailable
    taxi.is_available = False
    taxi.current_location = booking.pickup_location
    
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    
    return {
        "message": "Taxi booked successfully",
        "booking_reference": booking_ref,
        "total_amount": total_amount,
        "status": "pending_payment",
        "driver_name": taxi.driver_name,
        "vehicle_number": taxi.vehicle_number
    }
