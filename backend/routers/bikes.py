from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from datetime import datetime, timedelta
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Bike, Booking, User, BookingStatus
from routers.auth import get_current_user

router = APIRouter()

# Pydantic models
class BikeResponse(BaseModel):
    id: int
    bike_number: str
    bike_type: str
    brand: str
    hourly_rate: float
    daily_rate: float
    is_available: bool
    location: str

    class Config:
        from_attributes = True

class BikeBooking(BaseModel):
    bike_id: int
    pickup_time: datetime
    dropoff_time: datetime
    pickup_location: Optional[str] = None
    special_requests: Optional[str] = None

class BikeAvailability(BaseModel):
    pickup_time: datetime
    dropoff_time: datetime
    location: Optional[str] = None
    bike_type: Optional[str] = None

# Routes
@router.get("/available", response_model=List[BikeResponse])
async def get_available_bikes(
    location: Optional[str] = Query(None),
    bike_type: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(Bike).filter(Bike.is_available == True)
    
    if location:
        query = query.filter(Bike.location.ilike(f"%{location}%"))
    
    if bike_type:
        query = query.filter(Bike.bike_type == bike_type)
    
    bikes = query.all()
    return bikes

@router.get("/{bike_id}", response_model=BikeResponse)
async def get_bike(bike_id: int, db: Session = Depends(get_db)):
    bike = db.query(Bike).filter(Bike.id == bike_id).first()
    if not bike:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bike not found"
        )
    return bike

@router.get("/", response_model=List[BikeResponse])
async def get_all_bikes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    bikes = db.query(Bike).offset(skip).limit(limit).all()
    return bikes

@router.post("/check-availability")
async def check_bike_availability(
    availability: BikeAvailability,
    db: Session = Depends(get_db)
):
    # Find bikes that are not booked during the requested period
    query = db.query(Bike).filter(Bike.is_available == True)
    
    if availability.location:
        query = query.filter(Bike.location.ilike(f"%{availability.location}%"))
    
    if availability.bike_type:
        query = query.filter(Bike.bike_type == availability.bike_type)
    
    # Check for existing bookings during the requested period
    available_bikes = []
    for bike in query.all():
        existing_booking = db.query(Booking).filter(
            and_(
                Booking.bike_id == bike.id,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.PENDING]),
                or_(
                    and_(
                        Booking.pickup_time <= availability.pickup_time,
                        Booking.dropoff_time >= availability.pickup_time
                    ),
                    and_(
                        Booking.pickup_time <= availability.dropoff_time,
                        Booking.dropoff_time >= availability.dropoff_time
                    ),
                    and_(
                        Booking.pickup_time >= availability.pickup_time,
                        Booking.dropoff_time <= availability.dropoff_time
                    )
                )
            )
        ).first()
        
        if not existing_booking:
            available_bikes.append(bike)
    
    return {
        "available_bikes": available_bikes,
        "total_count": len(available_bikes)
    }

@router.post("/book")
async def book_bike(
    booking: BikeBooking,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if bike exists and is available
    bike = db.query(Bike).filter(Bike.id == booking.bike_id).first()
    if not bike:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bike not found"
        )
    
    if not bike.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bike is not available"
        )
    
    # Check for existing bookings during the requested period
    existing_booking = db.query(Booking).filter(
        and_(
            Booking.bike_id == booking.bike_id,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.PENDING]),
            or_(
                and_(
                    Booking.pickup_time <= booking.pickup_time,
                    Booking.dropoff_time >= booking.pickup_time
                ),
                and_(
                    Booking.pickup_time <= booking.dropoff_time,
                    Booking.dropoff_time >= booking.dropoff_time
                ),
                and_(
                    Booking.pickup_time >= booking.pickup_time,
                    Booking.dropoff_time <= booking.dropoff_time
                )
            )
        )
    ).first()
    
    if existing_booking:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bike is already booked during this period"
        )
    
    # Generate booking reference
    import random
    import string
    booking_ref = "BK" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    
    # Calculate rental duration and cost
    duration = booking.dropoff_time - booking.pickup_time
    duration_hours = duration.total_seconds() / 3600
    
    # Use hourly rate for less than 24 hours, daily rate for longer periods
    if duration_hours < 24:
        total_amount = bike.hourly_rate * duration_hours
    else:
        duration_days = duration_hours / 24
        total_amount = bike.daily_rate * duration_days
    
    # Create booking
    db_booking = Booking(
        user_id=current_user.id,
        booking_reference=booking_ref,
        bike_id=booking.bike_id,
        booking_type="bike",
        status=BookingStatus.PENDING,
        pickup_location=booking.pickup_location or bike.location,
        dropoff_location=bike.location,  # Default to bike's home location
        pickup_time=booking.pickup_time,
        dropoff_time=booking.dropoff_time,
        total_amount=total_amount,
        passenger_count=1,
        special_requests=booking.special_requests
    )
    
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    
    return {
        "message": "Bike booked successfully",
        "booking_reference": booking_ref,
        "total_amount": total_amount,
        "duration_hours": duration_hours,
        "status": "pending_payment",
        "bike_number": bike.bike_number,
        "bike_type": bike.bike_type
    }
