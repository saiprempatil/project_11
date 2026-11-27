# Smart Bank Locker Automation System - Backend

Flask-based REST API backend with SQLite database for managing bank locker operations.

## Features

- Customer registration and authentication
- Admin authentication
- Customer management (approve/reject, add, delete)
- Locker management (12 lockers)
- Locker assignment and rental tracking
- Locker content management
- CORS enabled for frontend integration

## Installation

1. **Install Python dependencies:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Run the server:**
   ```bash
   python app.py
   ```

The server will start on `http://localhost:5000`

## Default Credentials

**Admin Login:**
- Username: `adm`
- Password: `adm`

## API Endpoints

### Authentication

- `POST /api/auth/register` - Customer registration
- `POST /api/auth/login` - Customer login
- `POST /api/admin/login` - Admin login

### Customer Management

- `GET /api/customers` - Get all customers
- `GET /api/customers/<id>` - Get customer by ID
- `POST /api/customers` - Add new customer (Admin)
- `PUT /api/customers/<id>/status` - Update customer status (Admin)
- `DELETE /api/customers/<id>` - Delete customer (Admin)

### Locker Management

- `GET /api/lockers` - Get all lockers with availability
- `GET /api/lockers/<locker_number>` - Get locker details
- `POST /api/lockers/assign` - Assign locker to customer (Admin)
- `POST /api/lockers/release/<assignment_id>` - Release locker (Admin)
- `GET /api/customer/lockers?customer_id=<id>` - Get customer's lockers

### Locker Contents

- `GET /api/locker-contents/<assignment_id>` - Get locker contents
- `POST /api/locker-contents` - Add item to locker
- `DELETE /api/locker-contents/<id>` - Remove item from locker

### Utility

- `GET /api/health` - Health check

## Database Schema

The SQLite database (`bank_locker.db`) contains the following tables:

1. **customers** - Customer information and authentication
2. **admins** - Admin users
3. **lockers** - Locker inventory (12 lockers)
4. **locker_assignments** - Locker rental tracking
5. **locker_contents** - Items stored in lockers

## Example API Usage

### Register a Customer
```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST001",
    "username": "john_doe",
    "email": "john@example.com",
    "contact": "1234567890",
    "address": "123 Main St",
    "password": "password123"
  }'
```

### Admin Login
```bash
curl -X POST http://localhost:5000/api/admin/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "adm",
    "password": "adm"
  }'
```

### Get All Lockers
```bash
curl http://localhost:5000/api/lockers
```

### Assign Locker to Customer
```bash
curl -X POST http://localhost:5000/api/lockers/assign \
  -H "Content-Type: application/json" \
  -d '{
    "locker_id": 1,
    "customer_id": 1,
    "duration_months": 12,
    "monthly_rent": 500.0
  }'
```

## Project Structure

```
backend/
├── app.py              # Main Flask application
├── config.py           # Configuration settings
├── database.py         # Database utilities
├── auth.py             # Authentication utilities
├── requirements.txt    # Python dependencies
├── bank_locker.db      # SQLite database (auto-generated)
└── README.md           # This file
```

## Development

The server runs in debug mode by default. For production deployment:

1. Set `debug=False` in `app.py`
2. Configure a proper `SECRET_KEY` environment variable
3. Update CORS origins in `config.py`
4. Use a production WSGI server like Gunicorn

## Notes

- Database is auto-initialized on first run
- Default admin account is created automatically
- 12 lockers are created by default
- Passwords are securely hashed using werkzeug
