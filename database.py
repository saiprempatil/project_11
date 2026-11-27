import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from config import Config

def get_db_connection():
    """Create and return a database connection"""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row  # Return rows as dictionaries
    return conn

def init_database():
    """Initialize the database with all required tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create customers table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            contact TEXT NOT NULL,
            address TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            locker_password_hash TEXT,
            aadhar_photo TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Check for locker_password_hash column (Migration for existing DB)
    cursor.execute("PRAGMA table_info(customers)")
    columns = [info[1] for info in cursor.fetchall()]
    if 'locker_password_hash' not in columns:
        cursor.execute('ALTER TABLE customers ADD COLUMN locker_password_hash TEXT')
        print("✓ Added locker_password_hash column to customers table")

    if 'aadhar_photo' not in columns:
        cursor.execute('ALTER TABLE customers ADD COLUMN aadhar_photo TEXT')
        print("✓ Added aadhar_photo column to customers table")
    
    # Create admins table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create lockers table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS lockers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            locker_number INTEGER UNIQUE NOT NULL,
            size TEXT DEFAULT 'Medium',
            is_available BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create locker_assignments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS locker_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            locker_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            start_date DATE NOT NULL,
            duration_months INTEGER NOT NULL,
            end_date DATE NOT NULL,
            monthly_rent REAL DEFAULT 500.0,
            status TEXT DEFAULT 'Active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (locker_id) REFERENCES lockers(id),
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
    ''')
    
    # Create locker_contents table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS locker_contents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            locker_assignment_id INTEGER NOT NULL,
            item_description TEXT,
            image_data TEXT,
            content_type TEXT DEFAULT 'text',
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (locker_assignment_id) REFERENCES locker_assignments(id)
        )
    ''')

    # Create otp_verifications table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS otp_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            otp TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create customer_visits table for tracking locker access history
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customer_visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            locker_assignment_id INTEGER,
            visited_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(id),
            FOREIGN KEY (locker_assignment_id) REFERENCES locker_assignments(id)
        )
    ''')

    # Migration: fix locker_contents schema (add image columns, make item_description nullable)
    cursor.execute("PRAGMA table_info(locker_contents)")
    lc_col_info = cursor.fetchall()
    lc_columns = [info[1] for info in lc_col_info]

    # Check if item_description still has NOT NULL constraint (notnull == 1)
    needs_rebuild = False
    for info in lc_col_info:
        col_name = info[1]
        col_notnull = info[3]
        if col_name == 'item_description' and col_notnull == 1:
            needs_rebuild = True
            break

    if needs_rebuild:
        print("Rebuilding locker_contents table to fix schema...")
        cursor.execute('ALTER TABLE locker_contents RENAME TO locker_contents_old')
        cursor.execute('''
            CREATE TABLE locker_contents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                locker_assignment_id INTEGER NOT NULL,
                item_description TEXT,
                image_data TEXT,
                content_type TEXT DEFAULT 'text',
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (locker_assignment_id) REFERENCES locker_assignments(id)
            )
        ''')
        cursor.execute('''
            INSERT INTO locker_contents (id, locker_assignment_id, item_description, added_at)
            SELECT id, locker_assignment_id, item_description, added_at
            FROM locker_contents_old
        ''')
        cursor.execute('DROP TABLE locker_contents_old')
        print("✓ locker_contents table rebuilt successfully")
    else:
        # Just add missing columns if not present
        if 'image_data' not in lc_columns:
            cursor.execute('ALTER TABLE locker_contents ADD COLUMN image_data TEXT')
            print("✓ Added image_data column to locker_contents table")
        if 'content_type' not in lc_columns:
            cursor.execute("ALTER TABLE locker_contents ADD COLUMN content_type TEXT DEFAULT 'text'")
            print("✓ Added content_type column to locker_contents table")
    
    conn.commit()
    
    # Create default admin if not exists
    cursor.execute('SELECT * FROM admins WHERE username = ?', (Config.DEFAULT_ADMIN_USERNAME,))
    if not cursor.fetchone():
        password_hash = generate_password_hash(Config.DEFAULT_ADMIN_PASSWORD)
        cursor.execute(
            'INSERT INTO admins (username, password_hash) VALUES (?, ?)',
            (Config.DEFAULT_ADMIN_USERNAME, password_hash)
        )
        conn.commit()
        print(f"✓ Default admin created: {Config.DEFAULT_ADMIN_USERNAME}")
    
    # Create default lockers if not exists or if more are needed
    cursor.execute('SELECT MAX(locker_number) as max_num FROM lockers')
    max_result = cursor.fetchone()
    max_locker_num = max_result['max_num'] if max_result['max_num'] is not None else 0
    
    cursor.execute('SELECT COUNT(*) as count FROM lockers')
    locker_count = cursor.fetchone()['count']
    
    if locker_count < Config.TOTAL_LOCKERS:
        for i in range(max_locker_num + 1, Config.TOTAL_LOCKERS + 1):
            cursor.execute(
                'INSERT INTO lockers (locker_number, size) VALUES (?, ?)',
                (i, 'Medium')
            )
        conn.commit()
        print(f"✓ Created {Config.TOTAL_LOCKERS - max_locker_num} new lockers")
    
    conn.close()
    print("[OK] Database initialized successfully")

def dict_from_row(row):
    """Convert sqlite3.Row to dictionary"""
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}
