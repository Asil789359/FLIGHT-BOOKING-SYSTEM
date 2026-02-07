from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Flight, Booking, User, BookingStatus
from routers.auth import get_current_user

router = APIRouter()

# Pydantic models
class FlightResponse(BaseModel):
    id: int
    flight_number: str
    airline: str
    departure_city: str
    arrival_city: str
    departure_time: datetime
    arrival_time: datetime
    price: float
    available_seats: int
    total_seats: int

    class Config:
        from_attributes = True

class FlightSearch(BaseModel):
    departure_city: str
    arrival_city: str
    departure_date: str  # YYYY-MM-DD format
    passenger_count: int = 1

class FlightBooking(BaseModel):
    flight_id: int
    passenger_count: int = 1
    special_requests: Optional[str] = None

# Routes
@router.get("/search", response_model=List[FlightResponse])
async def search_flights(
    departure_city: str = Query(...),
    arrival_city: str = Query(...),
    departure_date: str = Query(...),
    passenger_count: int = Query(1, ge=1),
    db: Session = Depends(get_db)
):
    try:
        # Parse departure date
        search_date = datetime.strptime(departure_date, "%Y-%m-%d").date()
        
        # Search for flights on the given date
        start_of_day = datetime.combine(search_date, datetime.min.time())
        end_of_day = datetime.combine(search_date, datetime.max.time())
        
        flights = db.query(Flight).filter(
            and_(
                Flight.departure_city.ilike(f"%{departure_city}%"),
                Flight.arrival_city.ilike(f"%{arrival_city}%"),
                Flight.departure_time >= start_of_day,
                Flight.departure_time <= end_of_day,
                Flight.available_seats >= passenger_count,
                Flight.is_active == True
            )
        ).all()
        
        return flights
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Use YYYY-MM-DD"
        )

@router.get("/{flight_id}", response_model=FlightResponse)
async def get_flight(flight_id: int, db: Session = Depends(get_db)):
    flight = db.query(Flight).filter(Flight.id == flight_id).first()
    if not flight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Flight not found"
        )
    return flight

@router.get("/", response_model=List[FlightResponse])
async def get_all_flights(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    flights = db.query(Flight).filter(Flight.is_active == True).offset(skip).limit(limit).all()
    return flights

@router.post("/book")
async def book_flight(
    booking: FlightBooking,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if flight exists and has enough seats
    flight = db.query(Flight).filter(Flight.id == booking.flight_id).first()
    if not flight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Flight not found"
        )
    
    if flight.available_seats < booking.passenger_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough seats available"
        )
    
    # Generate booking reference
    import random
    import string
    booking_ref = "FL" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    
    # Create booking
    total_amount = flight.price * booking.passenger_count
    db_booking = Booking(
        user_id=current_user.id,
        booking_reference=booking_ref,
        flight_id=booking.flight_id,
        booking_type="flight",
        status=BookingStatus.PENDING,
        pickup_time=flight.departure_time,
        dropoff_time=flight.arrival_time,
        total_amount=total_amount,
        passenger_count=booking.passenger_count,
        special_requests=booking.special_requests
    )
    
    # Update available seats
    flight.available_seats -= booking.passenger_count
    
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    
    return {
        "message": "Flight booked successfully",
        "booking_reference": booking_ref,
        "total_amount": total_amount,
        "status": "pending_payment"
    }
