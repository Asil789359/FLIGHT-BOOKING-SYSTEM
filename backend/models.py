from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, Text, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum

class UserRole(enum.Enum):
    USER = "user"
    ADMIN = "admin"

class BookingStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"

class PaymentStatus(enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    phone = Column(String, nullable=True)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.USER)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    bookings = relationship("Booking", back_populates="user")
    payments = relationship("Payment", back_populates="user")

class Flight(Base):
    __tablename__ = "flights"
    
    id = Column(Integer, primary_key=True, index=True)
    flight_number = Column(String, nullable=False, index=True)
    airline = Column(String, nullable=False)
    departure_city = Column(String, nullable=False)
    arrival_city = Column(String, nullable=False)
    departure_time = Column(DateTime(timezone=True), nullable=False)
    arrival_time = Column(DateTime(timezone=True), nullable=False)
    price = Column(Float, nullable=False)
    available_seats = Column(Integer, nullable=False)
    total_seats = Column(Integer, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    bookings = relationship("Booking", back_populates="flight")

class Train(Base):
    __tablename__ = "trains"
    
    id = Column(Integer, primary_key=True, index=True)
    train_number = Column(String, nullable=False, index=True)
    train_name = Column(String, nullable=False)
    departure_station = Column(String, nullable=False)
    arrival_station = Column(String, nullable=False)
    departure_time = Column(DateTime(timezone=True), nullable=False)
    arrival_time = Column(DateTime(timezone=True), nullable=False)
    price = Column(Float, nullable=False)
    available_seats = Column(Integer, nullable=False)
    total_seats = Column(Integer, nullable=False)
    class_type = Column(String, nullable=False)  # economy, business, first
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    bookings = relationship("Booking", back_populates="train")

class Taxi(Base):
    __tablename__ = "taxis"
    
    id = Column(Integer, primary_key=True, index=True)
    driver_name = Column(String, nullable=False)
    vehicle_type = Column(String, nullable=False)  # sedan, suv, luxury
    vehicle_number = Column(String, nullable=False)
    base_fare = Column(Float, nullable=False)
    per_km_rate = Column(Float, nullable=False)
    is_available = Column(Boolean, default=True)
    current_location = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    bookings = relationship("Booking", back_populates="taxi")

class Bike(Base):
    __tablename__ = "bikes"
    
    id = Column(Integer, primary_key=True, index=True)
    bike_number = Column(String, nullable=False, unique=True)
    bike_type = Column(String, nullable=False)  # standard, electric, mountain
    brand = Column(String, nullable=False)
    hourly_rate = Column(Float, nullable=False)
    daily_rate = Column(Float, nullable=False)
    is_available = Column(Boolean, default=True)
    location = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    bookings = relationship("Booking", back_populates="bike")

class Booking(Base):
    __tablename__ = "bookings"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    booking_reference = Column(String, unique=True, nullable=False, index=True)
    
    # Polymorphic relationships
    flight_id = Column(Integer, ForeignKey("flights.id"), nullable=True)
    train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    taxi_id = Column(Integer, ForeignKey("taxis.id"), nullable=True)
    bike_id = Column(Integer, ForeignKey("bikes.id"), nullable=True)
    
    booking_type = Column(String, nullable=False)  # flight, train, taxi, bike
    status = Column(Enum(BookingStatus), default=BookingStatus.PENDING)
    
    # Common fields
    pickup_location = Column(String, nullable=True)
    dropoff_location = Column(String, nullable=True)
    pickup_time = Column(DateTime(timezone=True), nullable=True)
    dropoff_time = Column(DateTime(timezone=True), nullable=True)
    
    # Pricing
    total_amount = Column(Float, nullable=False)
    currency = Column(String, default="USD")
    
    # Additional details
    passenger_count = Column(Integer, default=1)
    special_requests = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="bookings")
    flight = relationship("Flight", back_populates="bookings")
    train = relationship("Train", back_populates="bookings")
    taxi = relationship("Taxi", back_populates="bookings")
    bike = relationship("Bike", back_populates="bookings")
    payments = relationship("Payment", back_populates="booking")

class Payment(Base):
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=False)
    
    # Payment details
    payment_method = Column(String, nullable=False)  # card, upi, netbanking
    amount = Column(Float, nullable=False)
    currency = Column(String, default="USD")
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    
    # Gateway details
    gateway_transaction_id = Column(String, nullable=True)
    gateway_response = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="payments")
    booking = relationship("Booking", back_populates="payments")
