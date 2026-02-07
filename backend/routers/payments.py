from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
import httpx
import hashlib
import hmac

from database import get_db
from models import Payment, Booking, User, PaymentStatus, BookingStatus
from routers.auth import get_current_user
from config import settings

router = APIRouter()

# Pydantic models
class PaymentInitiate(BaseModel):
    booking_id: int
    payment_method: str  # card, upi, netbanking
    amount: Optional[float] = None

class PaymentResponse(BaseModel):
    payment_id: int
    booking_id: int
    amount: float
    currency: str
    status: PaymentStatus
    payment_url: Optional[str] = None

    class Config:
        from_attributes = True

# Dodo Payment integration (simulated - replace with actual Dodo Payment API)
class DodoPaymentGateway:
    def __init__(self):
        self.api_key = settings.dodo_payment_api_key
        self.secret = settings.dodo_payment_secret
        self.base_url = "https://api.dodopayment.com/v1"  # Replace with actual URL
    
    async def create_payment(self, amount: float, booking_reference: str, payment_method: str):
        """Create a payment session with Dodo Payment"""
        if not self.api_key:
            # For demo purposes, return a mock payment URL
            return {
                "payment_id": f"DP_{booking_reference}_{int(datetime.now().timestamp())}",
                "payment_url": f"https://demo.dodopayment.com/pay/{booking_reference}",
                "status": "pending"
            }
        
        # Actual Dodo Payment API call would go here
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "amount": int(amount * 100),  # Convert to cents
            "currency": "USD",
            "reference": booking_reference,
            "payment_method": payment_method,
            "callback_url": "http://localhost:8000/api/payments/webhook",
            "success_url": "http://localhost:5173/payment/success",
            "failure_url": "http://localhost:5173/payment/failure"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(f"{self.base_url}/payments", json=payload, headers=headers)
            return response.json()
    
    def verify_webhook(self, payload: str, signature: str) -> bool:
        """Verify webhook signature"""
        if not self.secret:
            return True  # For demo purposes
        
        expected_signature = hmac.new(
            self.secret.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)

dodo_gateway = DodoPaymentGateway()

# Routes
@router.post("/initiate", response_model=PaymentResponse)
async def initiate_payment(
    payment_data: PaymentInitiate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if booking exists and belongs to user
    booking = db.query(Booking).filter(
        Booking.id == payment_data.booking_id,
        Booking.user_id == current_user.id
    ).first()
    
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found"
        )
    
    # Check if payment already exists
    existing_payment = db.query(Payment).filter(
        Payment.booking_id == booking.id,
        Payment.status.in_([PaymentStatus.COMPLETED, PaymentStatus.PROCESSING])
    ).first()
    
    if existing_payment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment already processed for this booking"
        )
    
    # Use booking amount if not provided
    amount = payment_data.amount or booking.total_amount
    
    # Create payment record
    db_payment = Payment(
        user_id=current_user.id,
        booking_id=booking.id,
        payment_method=payment_data.payment_method,
        amount=amount,
        status=PaymentStatus.PENDING
    )
    
    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)
    
    # Initiate payment with Dodo Payment
    try:
        dodo_response = await dodo_gateway.create_payment(
            amount=amount,
            booking_reference=booking.booking_reference,
            payment_method=payment_data.payment_method
        )
        
        # Update payment with gateway details
        db_payment.gateway_transaction_id = dodo_response.get("payment_id")
        db_payment.gateway_response = str(dodo_response)
        db_payment.status = PaymentStatus.PROCESSING
        
        db.commit()
        
        return PaymentResponse(
            payment_id=db_payment.id,
            booking_id=db_payment.booking_id,
            amount=db_payment.amount,
            currency=db_payment.currency,
            status=db_payment.status,
            payment_url=dodo_response.get("payment_url")
        )
        
    except Exception as e:
        db_payment.status = PaymentStatus.FAILED
        db_payment.gateway_response = str(e)
        db.commit()
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate payment"
        )

@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.user_id == current_user.id
    ).first()
    
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )
    
    return payment

@router.post("/webhook")
async def payment_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle payment webhook from Dodo Payment"""
    payload = await request.body()
    signature = request.headers.get("X-Dodo-Signature", "")
    
    # Verify webhook signature
    if not dodo_gateway.verify_webhook(payload.decode(), signature):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid signature"
        )
    
    try:
        webhook_data = await request.json()
        payment_id = webhook_data.get("payment_id")
        status = webhook_data.get("status")
        booking_reference = webhook_data.get("reference")
        
        # Find payment record
        payment = db.query(Payment).filter(
            Payment.gateway_transaction_id == payment_id
        ).first()
        
        if not payment:
            # Try to find by booking reference
            booking = db.query(Booking).filter(
                Booking.booking_reference == booking_reference
            ).first()
            if booking:
                payment = db.query(Payment).filter(
                    Payment.booking_id == booking.id
                ).first()
        
        if payment:
            # Update payment status
            if status == "success":
                payment.status = PaymentStatus.COMPLETED
                # Update booking status
                booking = payment.booking
                booking.status = BookingStatus.CONFIRMED
            elif status == "failed":
                payment.status = PaymentStatus.FAILED
                # Update booking status
                booking = payment.booking
                booking.status = BookingStatus.CANCELLED
            
            payment.gateway_response = str(webhook_data)
            db.commit()
        
        return {"status": "received"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process webhook"
        )

@router.get("/user/payments", response_model=list[PaymentResponse])
async def get_user_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    payments = db.query(Payment).filter(
        Payment.user_id == current_user.id
    ).order_by(Payment.created_at.desc()).all()
    
    return payments
