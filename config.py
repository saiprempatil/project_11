import os
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.abspath(os.path.dirname(__file__)), '.env'))
except ImportError:
    pass  # python-dotenv not installed, use system env vars

class Config:
    """Configuration settings for the Flask application"""
    
    # Database configuration
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE_PATH = os.path.join(BASE_DIR, 'bank_locker.db')
    
    # Flask configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # CORS configuration
    CORS_ORIGINS = ['*']  # In production, specify exact origins
    
    # Admin default credentials
    DEFAULT_ADMIN_USERNAME = 'adm'
    DEFAULT_ADMIN_PASSWORD = 'adm'
    
    # Locker configuration
    TOTAL_LOCKERS = 20
    DEFAULT_MONTHLY_RENT = 500.0

    # SMTP configuration (set these in backend/.env file)
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', os.environ.get('MAIL_USERNAME', ''))
