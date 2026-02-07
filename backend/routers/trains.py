from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Train, Booking, User, BookingStatus
from routers.auth import get_current_user

router = APIRouter()

# Pydantic models
class TrainResponse(BaseModel):
    id: int
    train_number: str
    train_name: str
    departure_station: str
    arrival_station: str
    departure_time: datetime
    arrival_time: datetime
    price: float
    available_seats: int
    total_seats: int
    class_type: str

    class Config:
        from_attributes = True

class TrainBooking(BaseModel):
    train_id: int
    passenger_count: int = 1
    special_requests: Optional[str] = None

# Routes
@router.get("/search", response_model=List[TrainResponse])
async def search_trains(
    departure_station: str = Query(...),
    arrival_station: str = Query(...),
    departure_date: str = Query(...),
    passenger_count: int = Query(1, ge=1),
    class_type: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    try:
        # Parse departure date
        search_date = datetime.strptime(departure_date, "%Y-%m-%d").date()
        
        # Search for trains on the given date
        start_of_day = datetime.combine(search_date, datetime.min.time())
        end_of_day = datetime.combine(search_date, datetime.max.time())
        
        query = db.query(Train).filter(
            and_(
                Train.departure_station.ilike(f"%{departure_station}%"),
                Train.arrival_station.ilike(f"%{arrival_station}%"),
                Train.departure_time >= start_of_day,
                Train.departure_time <= end_of_day,
                Train.available_seats >= passenger_count,
                Train.is_active == True
            )
        )
        
        if class_type:
            query = query.filter(Train.class_type == class_type)
        
        trains = query.all()
        return trains
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Use YYYY-MM-DD"
        )

@router.get("/{train_id}", response_model=TrainResponse)
async def get_train(train_id: int, db: Session = Depends(get_db)):
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Train not found"
        )
    return train

@router.get("/", response_model=List[TrainResponse])
async def get_all_trains(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    trains = db.query(Train).filter(Train.is_active == True).offset(skip).limit(limit).all()
    return trains

@router.post("/book")
async def book_train(
    booking: TrainBooking,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if train exists and has enough seats
    train = db.query(Train).filter(Train.id == booking.train_id).first()
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Train not found"
        )
    
    if train.available_seats < booking.passenger_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough seats available"
        )
    
    # Generate booking reference
    import random
    import string
    booking_ref = "TR" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    
    # Create booking
    total_amount = train.price * booking.passenger_count
    db_booking = Booking(
        user_id=current_user.id,
        booking_reference=booking_ref,
        train_id=booking.train_id,
        booking_type="train",
        status=BookingStatus.PENDING,
        pickup_time=train.departure_time,
        dropoff_time=train.arrival_time,
        total_amount=total_amount,
        passenger_count=booking.passenger_count,
        special_requests=booking.special_requests
    )
    
    # Update available seats
    train.available_seats -= booking.passenger_count
    
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    
    return {
        "message": "Train booked successfully",
        "booking_reference": booking_ref,
        "total_amount": total_amount,
        "status": "pending_payment"
    }
