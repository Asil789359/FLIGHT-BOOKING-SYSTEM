from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Booking, User, Payment, BookingStatus, PaymentStatus
from routers.auth import get_current_user

router = APIRouter()

# Pydantic models
class BookingResponse(BaseModel):
    id: int
    booking_reference: str
    booking_type: str
    status: BookingStatus
    pickup_location: Optional[str]
    dropoff_location: Optional[str]
    pickup_time: Optional[datetime]
    dropoff_time: Optional[datetime]
    total_amount: float
    passenger_count: int
    special_requests: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

class UserProfile(BaseModel):
    id: int
    email: str
    username: str
    full_name: str
    phone: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserStats(BaseModel):
    total_bookings: int
    confirmed_bookings: int
    cancelled_bookings: int
    total_spent: float

# Routes
@router.get("/profile", response_model=UserProfile)
async def get_user_profile(current_user: User = Depends(get_current_user)):
    return current_user

@router.get("/bookings", response_model=List[BookingResponse])
async def get_user_bookings(
    status_filter: Optional[str] = Query(None),
    booking_type: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Booking).filter(Booking.user_id == current_user.id)
    
    if status_filter:
        try:
            status_enum = BookingStatus(status_filter)
            query = query.filter(Booking.status == status_enum)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}"
            )
    
    if booking_type:
        query = query.filter(Booking.booking_type == booking_type)
    
    bookings = query.order_by(Booking.created_at.desc()).offset(skip).limit(limit).all()
    return bookings

@router.get("/bookings/{booking_id}", response_model=BookingResponse)
async def get_booking_details(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id,
        Booking.user_id == current_user.id
    ).first()
    
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )
    
    return booking

@router.delete("/bookings/{booking_id}")
async def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id,
        Booking.user_id == current_user.id
    ).first()
    
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )
    
    if booking.status not in [BookingStatus.PENDING, BookingStatus.CONFIRMED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel this booking"
        )
    
    # Update booking status
    booking.status = BookingStatus.CANCELLED
    
    # Restore availability for the booked item
    if booking.flight_id:
        flight = booking.flight
        flight.available_seats += booking.passenger_count
    elif booking.train_id:
        train = booking.train
        train.available_seats += booking.passenger_count
    elif booking.taxi_id:
        taxi = booking.taxi
        taxi.is_available = True
    elif booking.bike_id:
        # Bike availability is handled by time-based logic
        pass
    
    db.commit()
    
    return {"message": "Booking cancelled successfully"}

@router.get("/stats", response_model=UserStats)
async def get_user_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Get booking statistics
    total_bookings = db.query(Booking).filter(Booking.user_id == current_user.id).count()
    confirmed_bookings = db.query(Booking).filter(
        Booking.user_id == current_user.id,
        Booking.status == BookingStatus.CONFIRMED
    ).count()
    cancelled_bookings = db.query(Booking).filter(
        Booking.user_id == current_user.id,
        Booking.status == BookingStatus.CANCELLED
    ).count()
    
    # Calculate total spent (only from completed payments)
    total_spent = db.query(Payment).join(Booking).filter(
        Booking.user_id == current_user.id,
        Payment.status == PaymentStatus.COMPLETED
    ).with_entities(Payment.amount).all()
    
    total_amount = sum(amount[0] for amount in total_spent) if total_spent else 0.0
    
    return UserStats(
        total_bookings=total_bookings,
        confirmed_bookings=confirmed_bookings,
        cancelled_bookings=cancelled_bookings,
        total_spent=total_amount
    )
