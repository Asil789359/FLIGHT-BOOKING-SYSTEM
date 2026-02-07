# Travel Booking System

A comprehensive travel booking application that includes:
- Flight booking
- Train booking
- Taxi booking
- Bike booking

## Tech Stack

### Frontend
- React 18
- Vite
- TypeScript
- TailwindCSS
- Lucide icons

### Backend
- FastAPI
- Python 3.11+
- PostgreSQL
- SQLAlchemy
- Pydantic

### Payment
- Dodo Payment Gateway

## Project Structure

```
├── frontend/          # React + Vite frontend
├── backend/           # FastAPI backend
├── database/          # Database schemas and migrations
└── docs/             # Documentation
```

## Getting Started

### Prerequisites
- Node.js 18+
- Python 3.11+
- PostgreSQL
- Dodo Payment API credentials

### Installation

1. Clone the repository
2. Set up the backend:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```
3. Set up the frontend:
   ```bash
   cd frontend
   npm install
   ```
4. Configure environment variables
5. Run database migrations
6. Start the development servers

## Features

- Multi-service booking (flights, trains, taxis, bikes)
- User authentication and authorization
- Real-time availability checking
- Secure payment processing
- Booking history and management
- Responsive design
- Admin dashboard

## API Documentation

Once the backend is running, visit `http://localhost:8000/docs` for interactive API documentation.
