from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from datetime import datetime, timedelta
from database import init_database, get_db_connection, dict_from_row
from auth import hash_password, verify_password, generate_token
from config import Config
import os
import random
import string
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.config.from_object(Config)
CORS(app, origins=Config.CORS_ORIGINS)

# Initialize database on startup
init_database()

# ============================================================================
# FRONTEND ROUTES
# ============================================================================

@app.route('/')
def index_page():
    """Serve landing page"""
    return render_template('index.html')

@app.route('/register')
def register_page():
    """Serve registration page"""
    return render_template('register.html')

@app.route('/login')
def login_page():
    """Serve customer login page"""
    return render_template('login.html')

@app.route('/admin-login')
def admin_login_page():
    """Serve admin login page"""
    return render_template('admin_login.html')

@app.route('/locker')
def locker_page():
    """Serve locker management page (admin)"""
    return render_template('locker.html')

@app.route('/customer-locker')
def customer_locker_page():
    """Serve customer locker view page"""
    return render_template('customer_locker.html')

@app.route('/customer-list')
def customer_list_page():
    """Serve customer list page (admin)"""
    return render_template('customer_list.html')

@app.route('/add-customer')
def add_customer_page():
    """Serve add customer page (admin)"""
    return render_template('add_customer.html')

@app.route('/locker-list')
def locker_list_page():
    """Serve locker list page"""
    return render_template('locker_list.html')

@app.route('/locker-content')
def locker_content_page():
    """Serve locker content page"""
    return render_template('locker_content.html')

@app.route('/view-content')
def view_content_page():
    """Serve view locker content page"""
    return render_template('view_content.html')

@app.route('/services')
def services_page():
    """Serve services page"""
    return render_template('services.html')

# ============================================================================
# AUTHENTICATION ENDPOINTS (OTP & Registration)
# ============================================================================

def send_otp_email(receiver_email, otp_code):
    """Utility function to send OTP email via SMTP"""
    try:
        msg = MIMEMultipart('alternative')
        msg['From'] = app.config['MAIL_DEFAULT_SENDER']
        msg['To'] = receiver_email
        msg['Subject'] = "Smart Bank Locker - Email Verification OTP"

        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; color: #333;">
            <div style="max-width:480px;margin:0 auto;padding:30px;border:1px solid #e0e0e0;border-radius:10px;">
                <h2 style="color:#1a73e8;">Smart Bank Locker</h2>
                <p>Hello,</p>
                <p>Your email verification code is:</p>
                <div style="font-size:2.5rem;font-weight:800;letter-spacing:8px;text-align:center;
                            padding:20px;background:#f4f6fa;border-radius:8px;color:#1a73e8;margin:20px 0;">
                    {otp_code}
                </div>
                <p>This code is valid for <strong>10 minutes</strong>.</p>
                <p style="color:#888;font-size:0.9rem;">If you did not request this, please ignore this email.</p>
                <hr style="border:none;border-top:1px solid #eee;margin:20px 0;">
                <p style="color:#aaa;font-size:0.8rem;">Smart Bank Locker Automation System</p>
            </div>
        </body>
        </html>
        """
        msg.attach(MIMEText(html_body, 'html'))

        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        server.send_message(msg)
        server.quit()
        return True, "Email sent successfully"
    except Exception as e:
        print(f"[EMAIL ERROR] Failed to send OTP to {receiver_email}: {str(e)}")
        return False, str(e)

def send_notification_email(receiver_email, subject, body_html):
    """Utility function to send notification emails"""
    try:
        # Check if email service is configured
        if not app.config['MAIL_USERNAME'] or app.config['MAIL_USERNAME'] == 'your-email@gmail.com':
            return False, "Email service not configured"

        msg = MIMEMultipart('alternative')
        msg['From'] = app.config['MAIL_DEFAULT_SENDER']
        msg['To'] = receiver_email
        msg['Subject'] = subject

        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
            <div style="max-width:600px;margin:0 auto;padding:30px;border:1px solid #e0e0e0;border-radius:10px;background-color:#ffffff;">
                <h2 style="color:#1a73e8;text-align:center;border-bottom:2px solid #1a73e8;padding-bottom:10px;">Smart Bank Locker</h2>
                <div style="padding:20px 0;">
                    {body_html}
                </div>
                <hr style="border:none;border-top:1px solid #eee;margin:20px 0;">
                <p style="color:#888;font-size:0.9rem;text-align:center;">This is an automated security notification from Smart Bank Locker Automation System.</p>
            </div>
        </body>
        </html>
        """
        msg.attach(MIMEText(html_body, 'html'))

        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        server.send_message(msg)
        server.quit()
        return True, "Email sent successfully"
    except Exception as e:
        print(f"[NOTIFICATION EMAIL ERROR] Failed to send email to {receiver_email}: {str(e)}")
        return False, str(e)

@app.route('/api/auth/send-otp', methods=['POST'])
def send_otp():
    """Endpoint to generate and send OTP"""
    try:
        data = request.json
        email = data.get('email')
        if not email:
            return jsonify({'success': False, 'message': 'Email is required'}), 400

        # Validate SMTP is configured
        if not app.config['MAIL_USERNAME'] or app.config['MAIL_USERNAME'] == 'your-email@gmail.com':
            return jsonify({
                'success': False,
                'message': 'Email service is not configured. Please contact the administrator.'
            }), 503

        # Generate 6-digit OTP
        otp = ''.join(random.choices(string.digits, k=6))
        
        # Store in DB
        conn = get_db_connection()
        cursor = conn.cursor()
        # Delete any existing OTPs for this email first
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        cursor.execute('INSERT INTO otp_verifications (email, otp) VALUES (?, ?)', (email, otp))
        conn.commit()
        conn.close()

        success, msg = send_otp_email(email, otp)

        if not success:
            return jsonify({
                'success': False,
                'message': f'Failed to send OTP email. Error: {msg}'
            }), 500
        
        return jsonify({
            'success': True,
            'message': 'OTP sent successfully! Please check your email.'
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/auth/verify-otp', methods=['POST'])
def verify_otp():
    """Endpoint to verify OTP"""
    try:
        data = request.json
        email = data.get('email')
        otp = data.get('otp')

        if not email or not otp:
            return jsonify({'success': False, 'message': 'Email and OTP are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM otp_verifications WHERE email = ? AND otp = ?', (email, otp))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid OTP or email'}), 400

        # Optional: check expiration (e.g. 10 mins)
        created_at = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
        if datetime.utcnow() - created_at > timedelta(minutes=10):
            cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
            conn.commit()
            conn.close()
            return jsonify({'success': False, 'message': 'OTP has expired'}), 400

        # Success - delete the used OTP
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        conn.commit()
        conn.close()

        return jsonify({'success': True, 'message': 'Email verified successfully'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/auth/register', methods=['POST'])
def register():
    """Customer registration endpoint"""
    try:
        data = request.json
        required_fields = ['customer_id', 'username', 'email', 'contact', 'address', 'password', 'aadhar_photo']
        
        # Validate required fields
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'message': f'{field} is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if customer_id, username, or email already exists
        cursor.execute(
            'SELECT * FROM customers WHERE customer_id = ? OR username = ? OR email = ?',
            (data['customer_id'], data['username'], data['email'])
        )
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Customer ID, username, or email already exists'}), 400
        
        # Hash password and insert customer
        password_hash = hash_password(data['password'])
        cursor.execute(
            '''INSERT INTO customers (customer_id, username, email, contact, address, password_hash, aadhar_photo, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (data['customer_id'], data['username'], data['email'], 
             data['contact'], data['address'], password_hash, data.get('aadhar_photo'), 'Pending')
        )
        conn.commit()
        conn.close()
        
        # Send registration notification
        reg_subject = "Welcome to Smart Bank Locker - Registration Successful"
        reg_body = f"""
            <p>Hello <strong>{data['username']}</strong>,</p>
            <p>Thank you for registering with Smart Bank Locker Automation System.</p>
            <p>Your account (Customer ID: <strong>{data['customer_id']}</strong>) has been successfully created and is currently <strong>pending administrator approval</strong>.</p>
            <p>You will be able to log in once your account is activated by our team.</p>
            <p>Thank you for your patience.</p>
        """
        send_notification_email(data['email'], reg_subject, reg_body)

        return jsonify({
            'success': True,
            'message': 'Registration successful! Waiting for admin approval.'
        }), 201
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/check-customer-id', methods=['GET'])
def check_customer_id():
    """Check if a customer_id already exists (for real-time validation)"""
    try:
        customer_id = request.args.get('customer_id', '').strip()
        if not customer_id:
            return jsonify({'exists': False}), 200

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM customers WHERE customer_id = ?', (customer_id,))
        exists = cursor.fetchone() is not None
        conn.close()

        return jsonify({'exists': exists}), 200

    except Exception as e:
        return jsonify({'exists': False, 'message': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Customer login endpoint"""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'success': False, 'message': 'Username and password are required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM customers WHERE username = ?', (username,))
        customer = cursor.fetchone()
        conn.close()
        
        if not customer or not verify_password(customer['password_hash'], password):
            return jsonify({'success': False, 'message': 'Invalid username or password'}), 401
        
        if customer['status'] != 'Active':
            return jsonify({'success': False, 'message': 'Account is pending approval or inactive'}), 403
        
        # Generate token
        token = generate_token()
        
        # Send login notification
        login_subject = "Security Alert: New Login Detected"
        login_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        login_body = f"""
            <p>Hello <strong>{customer['username']}</strong>,</p>
            <p>This is a security notification to inform you that a new login was detected on your Smart Bank Locker account.</p>
            <div style="background:#f8f9fa; padding:15px; border-radius:5px; margin:15px 0;">
                <p style="margin:5px 0;"><strong>User:</strong> {customer['username']}</p>
                <p style="margin:5px 0;"><strong>Time:</strong> {login_time}</p>
                <p style="margin:5px 0;"><strong>Status:</strong> Successful</p>
            </div>
            <p>If this was not you, please contact the bank administrator immediately to secure your account.</p>
        """
        send_notification_email(customer['email'], login_subject, login_body)

        return jsonify({
            'success': True,
            'token': token,
            'customer': {
                'id': customer['id'],
                'customer_id': customer['customer_id'],
                'username': customer['username'],
                'email': customer['email'],
                'contact': customer['contact'],
                'address': customer['address'],
                'status': customer['status'],
                'is_locker_password_set': bool(customer['locker_password_hash'])
            }
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    """Admin login endpoint"""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'success': False, 'message': 'Username and password are required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM admins WHERE username = ?', (username,))
        admin = cursor.fetchone()
        conn.close()
        
        if not admin or not verify_password(admin['password_hash'], password):
            return jsonify({'success': False, 'message': 'Invalid username or password'}), 401
        
        # Generate token
        token = generate_token()
        
        return jsonify({
            'success': True,
            'token': token,
            'admin': {
                'id': admin['id'],
                'username': admin['username']
            }
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# ADMIN FORGOT PASSWORD ENDPOINTS
# ============================================================================

ADMIN_RECOVERY_EMAIL = 'saiibp2005@gmail.com'

@app.route('/api/admin/forgot-password/send-otp', methods=['POST'])
def admin_forgot_send_otp():
    """Send OTP to fixed admin recovery email after verifying admin username exists"""
    try:
        data = request.json
        username = data.get('username', '').strip()

        if not username:
            return jsonify({'success': False, 'message': 'Username is required'}), 400

        # Verify admin exists
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM admins WHERE username = ?', (username,))
        admin = cursor.fetchone()

        if not admin:
            conn.close()
            return jsonify({'success': False, 'message': 'No admin account found with that username'}), 404

        # Generate 6-digit OTP
        otp = ''.join(random.choices(string.digits, k=6))

        # Store OTP in db (keyed to admin recovery email)
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (ADMIN_RECOVERY_EMAIL,))
        cursor.execute('INSERT INTO otp_verifications (email, otp) VALUES (?, ?)', (ADMIN_RECOVERY_EMAIL, otp))
        conn.commit()
        conn.close()

        success, msg = send_otp_email(ADMIN_RECOVERY_EMAIL, otp)
        if not success:
            return jsonify({'success': False, 'message': f'Failed to send OTP: {msg}'}), 500

        return jsonify({'success': True, 'message': f'OTP sent to {ADMIN_RECOVERY_EMAIL}'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/admin/forgot-password/verify-otp', methods=['POST'])
def admin_forgot_verify_otp():
    """Verify OTP sent to admin recovery email"""
    try:
        data = request.json
        otp = data.get('otp', '').strip()

        if not otp:
            return jsonify({'success': False, 'message': 'OTP is required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT * FROM otp_verifications WHERE email = ? AND otp = ?',
            (ADMIN_RECOVERY_EMAIL, otp)
        )
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid OTP'}), 400

        # Check expiry (10 minutes)
        created_at = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
        if datetime.utcnow() - created_at > timedelta(minutes=10):
            cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (ADMIN_RECOVERY_EMAIL,))
            conn.commit()
            conn.close()
            return jsonify({'success': False, 'message': 'OTP has expired. Please request a new one.'}), 400

        # Keep OTP entry (will be deleted on successful reset)
        conn.close()
        return jsonify({'success': True, 'message': 'OTP verified successfully'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/admin/forgot-password/reset', methods=['POST'])
def admin_forgot_reset():
    """Reset admin password after OTP verification"""
    try:
        data = request.json
        username    = data.get('username', '').strip()
        otp         = data.get('otp', '').strip()
        new_password = data.get('new_password', '')

        if not username or not otp or not new_password:
            return jsonify({'success': False, 'message': 'All fields are required'}), 400

        if len(new_password) < 8:
            return jsonify({'success': False, 'message': 'Password must be at least 8 characters'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Re-verify OTP is still valid
        cursor.execute(
            'SELECT * FROM otp_verifications WHERE email = ? AND otp = ?',
            (ADMIN_RECOVERY_EMAIL, otp)
        )
        row = cursor.fetchone()
        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid or expired OTP'}), 400

        created_at = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
        if datetime.utcnow() - created_at > timedelta(minutes=10):
            cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (ADMIN_RECOVERY_EMAIL,))
            conn.commit()
            conn.close()
            return jsonify({'success': False, 'message': 'OTP has expired. Please restart the process.'}), 400

        # Update admin password
        new_hash = hash_password(new_password)
        cursor.execute('UPDATE admins SET password_hash = ? WHERE username = ?', (new_hash, username))
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'success': False, 'message': 'Admin not found'}), 404

        # Clean up OTP
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (ADMIN_RECOVERY_EMAIL,))
        conn.commit()
        conn.close()

        return jsonify({'success': True, 'message': 'Password reset successfully'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# CUSTOMER MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/customers', methods=['GET'])
def get_customers():
    """Get all customers (Admin only)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM customers ORDER BY created_at DESC')
        customers = cursor.fetchall()
        conn.close()
        
        customers_list = []
        for customer in customers:
            customers_list.append({
                'id': customer['id'],
                'customer_id': customer['customer_id'],
                'username': customer['username'],
                'email': customer['email'],
                'contact': customer['contact'],
                'address': customer['address'],
                'status': customer['status'],
                'created_at': customer['created_at'],
                'aadhar_photo': customer['aadhar_photo'] if 'aadhar_photo' in customer.keys() else None
            })
        
        return jsonify({'success': True, 'customers': customers_list}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/customers/<int:customer_id>', methods=['GET'])
def get_customer(customer_id):
    """Get customer details by ID"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM customers WHERE id = ?', (customer_id,))
        customer = cursor.fetchone()
        conn.close()
        
        if not customer:
            return jsonify({'success': False, 'message': 'Customer not found'}), 404
        
        return jsonify({
            'success': True,
            'customer': {
                'id': customer['id'],
                'customer_id': customer['customer_id'],
                'username': customer['username'],
                'email': customer['email'],
                'contact': customer['contact'],
                'address': customer['address'],
                'status': customer['status'],
                'created_at': customer['created_at'],
                'is_locker_password_set': bool(customer['locker_password_hash']),
                'aadhar_photo': customer['aadhar_photo'] if 'aadhar_photo' in customer.keys() else None
            }
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/customers', methods=['POST'])
def add_customer():
    """Add new customer (Admin only)"""
    try:
        data = request.json
        required_fields = ['customer_id', 'username', 'email', 'contact', 'address']
        
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'message': f'{field} is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check for duplicates
        cursor.execute(
            'SELECT * FROM customers WHERE customer_id = ? OR username = ? OR email = ?',
            (data['customer_id'], data['username'], data['email'])
        )
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Customer ID, username, or email already exists'}), 400
        
        # Create default password (customer can change later)
        default_password = hash_password('password123')
        
        cursor.execute(
            '''INSERT INTO customers (customer_id, username, email, contact, address, password_hash, status)
               VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (data['customer_id'], data['username'], data['email'], 
             data['contact'], data['address'], default_password, 'Active')
        )
        conn.commit()
        
        customer_db_id = cursor.lastrowid
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Customer added successfully',
            'customer': {
                'id': customer_db_id,
                'customer_id': data['customer_id'],
                'username': data['username']
            }
        }), 201
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/customers/<int:customer_id>/status', methods=['PUT'])
def update_customer_status(customer_id):
    """Update customer status (Admin only - approve/reject)"""
    try:
        data = request.json
        new_status = data.get('status')
        
        if new_status not in ['Active', 'Inactive', 'Pending']:
            return jsonify({'success': False, 'message': 'Invalid status'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('UPDATE customers SET status = ? WHERE id = ?', (new_status, customer_id))
        conn.commit()
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'success': False, 'message': 'Customer not found'}), 404
        
        cursor.execute('SELECT * FROM customers WHERE id = ?', (customer_id,))
        customer = cursor.fetchone()
        conn.close()
        
        # Send notification if account is activated
        if new_status == 'Active':
            approved_subject = "Your Smart Bank Locker Account is Approved!"
            approved_body = f"""
                <p>Hello <strong>{customer['username']}</strong>,</p>
                <p>Great news! Your account has been <strong>approved and activated</strong> by the administrator.</p>
                <p>You can now log in to the Smart Bank Locker system and manage your lockers.</p>
                <p style="margin-top:20px;">
                    <a href="{request.host_url}login" style="background-color:#1a73e8; color:white; padding:10px 20px; text-decoration:none; border-radius:5px; font-weight:bold;">Log In Now</a>
                </p>
            """
            send_notification_email(customer['email'], approved_subject, approved_body)
        
        return jsonify({
            'success': True,
            'message': f'Customer status updated to {new_status}',
            'customer': {
                'id': customer['id'],
                'customer_id': customer['customer_id'],
                'username': customer['username'],
                'status': customer['status']
            }
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/customers/<int:customer_id>', methods=['DELETE'])
def delete_customer(customer_id):
    """Delete customer (Admin only)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if customer has active locker assignments
        cursor.execute(
            'SELECT * FROM locker_assignments WHERE customer_id = ? AND status = "Active"',
            (customer_id,)
        )
        if cursor.fetchone():
            conn.close()
            return jsonify({
                'success': False,
                'message': 'Cannot delete customer with active locker assignments'
            }), 400
        
        cursor.execute('DELETE FROM customers WHERE id = ?', (customer_id,))
        conn.commit()
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'success': False, 'message': 'Customer not found'}), 404
        
        conn.close()
        return jsonify({'success': True, 'message': 'Customer deleted successfully'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# LOCKER MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/lockers', methods=['GET'])
def get_lockers():
    """Get all lockers with availability status"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.*, 
                   la.id as assignment_id,
                   la.customer_id,
                   la.start_date,
                   la.end_date,
                   la.monthly_rent,
                   la.status as assignment_status,
                   c.customer_id as customer_code,
                   c.username as customer_name
            FROM lockers l
            LEFT JOIN locker_assignments la ON l.id = la.locker_id AND la.status = "Active"
            LEFT JOIN customers c ON la.customer_id = c.id
            ORDER BY l.locker_number
        ''')
        lockers = cursor.fetchall()
        conn.close()
        
        lockers_list = []
        for locker in lockers:
            locker_data = {
                'id': locker['id'],
                'locker_number': locker['locker_number'],
                'size': locker['size'],
                'is_available': locker['is_available'],
                'assignment': None
            }
            
            if locker['assignment_id']:
                locker_data['assignment'] = {
                    'id': locker['assignment_id'],
                    'customer_id': locker['customer_id'],
                    'customer_code': locker['customer_code'],
                    'customer_name': locker['customer_name'],
                    'start_date': locker['start_date'],
                    'end_date': locker['end_date'],
                    'monthly_rent': locker['monthly_rent'],
                    'status': locker['assignment_status']
                }
                locker_data['is_available'] = 0
            
            lockers_list.append(locker_data)
        
        return jsonify({'success': True, 'lockers': lockers_list}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/lockers/<int:locker_number>', methods=['GET'])
def get_locker(locker_number):
    """Get locker details including assignment"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.*, 
                   la.id as assignment_id,
                   la.customer_id,
                   la.start_date,
                   la.end_date,
                   la.duration_months,
                   la.monthly_rent,
                   la.status as assignment_status,
                   c.customer_id as customer_code,
                   c.username as customer_name,
                   c.email as customer_email,
                   c.contact as customer_contact
            FROM lockers l
            LEFT JOIN locker_assignments la ON l.id = la.locker_id AND la.status = "Active"
            LEFT JOIN customers c ON la.customer_id = c.id
            WHERE l.locker_number = ?
        ''', (locker_number,))
        locker = cursor.fetchone()
        conn.close()
        
        if not locker:
            return jsonify({'success': False, 'message': 'Locker not found'}), 404
        
        locker_data = {
            'id': locker['id'],
            'locker_number': locker['locker_number'],
            'size': locker['size'],
            'is_available': locker['is_available'],
            'assignment': None
        }
        
        if locker['assignment_id']:
            locker_data['assignment'] = {
                'id': locker['assignment_id'],
                'customer_id': locker['customer_id'],
                'customer_code': locker['customer_code'],
                'customer_name': locker['customer_name'],
                'customer_email': locker['customer_email'],
                'customer_contact': locker['customer_contact'],
                'start_date': locker['start_date'],
                'end_date': locker['end_date'],
                'duration_months': locker['duration_months'],
                'monthly_rent': locker['monthly_rent'],
                'status': locker['assignment_status']
            }
        
        return jsonify({'success': True, 'locker': locker_data}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/lockers/assign', methods=['POST'])
def assign_locker():
    """Assign locker to customer (Admin only)"""
    try:
        data = request.json
        required_fields = ['locker_id', 'customer_id', 'duration_months']
        
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'message': f'{field} is required'}), 400
        
        locker_id = data['locker_id']
        customer_id = data['customer_id']
        duration_months = int(data['duration_months'])
        monthly_rent = float(data.get('monthly_rent', Config.DEFAULT_MONTHLY_RENT))
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if locker exists and is available
        cursor.execute('SELECT * FROM lockers WHERE id = ?', (locker_id,))
        locker = cursor.fetchone()
        if not locker:
            conn.close()
            return jsonify({'success': False, 'message': 'Locker not found'}), 404
        
        # Check if locker is already assigned
        cursor.execute(
            'SELECT * FROM locker_assignments WHERE locker_id = ? AND status = "Active"',
            (locker_id,)
        )
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Locker is already assigned'}), 400
        
        # Check if customer exists
        cursor.execute('SELECT * FROM customers WHERE id = ?', (customer_id,))
        customer = cursor.fetchone()
        if not customer:
            conn.close()
            return jsonify({'success': False, 'message': 'Customer not found'}), 404

        # Check if customer already has an active locker assignment
        cursor.execute(
            'SELECT * FROM locker_assignments WHERE customer_id = ? AND status = "Active"',
            (customer_id,)
        )
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'This customer already has an active locker assignment. A customer can only hold one locker at a time.'}), 400

        # Calculate dates
        start_date = datetime.now().date()
        end_date = start_date + timedelta(days=duration_months * 30)
        
        # Create assignment
        cursor.execute(
            '''INSERT INTO locker_assignments 
               (locker_id, customer_id, start_date, duration_months, end_date, monthly_rent, status)
               VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (locker_id, customer_id, start_date, duration_months, end_date, monthly_rent, 'Active')
        )
        
        # Update locker availability
        cursor.execute('UPDATE lockers SET is_available = 0 WHERE id = ?', (locker_id,))
        
        conn.commit()
        assignment_id = cursor.lastrowid
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Locker assigned successfully',
            'assignment': {
                'id': assignment_id,
                'locker_id': locker_id,
                'customer_id': customer_id,
                'start_date': str(start_date),
                'end_date': str(end_date),
                'duration_months': duration_months,
                'monthly_rent': monthly_rent
            }
        }), 201
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/lockers/request-release/<int:assignment_id>', methods=['POST'])
def request_release_locker(assignment_id):
    """Send OTP to customer to approve locker release"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT la.*, c.email, c.username, l.locker_number 
            FROM locker_assignments la
            JOIN customers c ON la.customer_id = c.id
            JOIN lockers l ON la.locker_id = l.id
            WHERE la.id = ? AND la.status = "Active"
        ''', (assignment_id,))
        assignment = cursor.fetchone()
        
        if not assignment:
            conn.close()
            return jsonify({'success': False, 'message': 'Active assignment not found'}), 404
            
        email = assignment['email']
        username = assignment['username']
        locker_number = assignment['locker_number']

        # Prevent sending if mail not configured
        if not app.config['MAIL_USERNAME'] or app.config['MAIL_USERNAME'] == 'your-email@gmail.com':
            conn.close()
            return jsonify({'success': False, 'message': 'Email service is not configured.'}), 503

        import random
        import string
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        otp = ''.join(random.choices(string.digits, k=6))
        
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        cursor.execute('INSERT INTO otp_verifications (email, otp) VALUES (?, ?)', (email, otp))
        conn.commit()
        conn.close()
        
        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = app.config['MAIL_DEFAULT_SENDER']
            msg['To'] = email
            msg['Subject'] = f"Locker Release Approval - Locker {locker_number}"
            
            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width:480px;margin:0 auto;padding:30px;border:1px solid #e0e0e0;border-radius:10px;">
                    <h2 style="color:#d9534f;">Smart Bank Locker</h2>
                    <p>Hello <strong>{username}</strong>,</p>
                    <p>An admin has requested to release your <strong>Locker {locker_number}</strong>. If you approve this action, please provide the following 6-digit OTP to the admin:</p>
                    <div style="font-size:2.5rem;font-weight:800;letter-spacing:8px;text-align:center;
                                padding:20px;background:#fef2f2;border-radius:8px;color:#d9534f;margin:20px 0;">
                        {otp}
                    </div>
                </div>
            </body>
            </html>
            """
            msg.attach(MIMEText(html_body, 'html'))
            
            server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
            server.send_message(msg)
            server.quit()
        except Exception as e:
            return jsonify({'success': False, 'message': f'Failed to send OTP email: {str(e)}'}), 500
            
        return jsonify({'success': True, 'message': f'OTP sent to customer ({email}) for approval.'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/lockers/release/<int:assignment_id>', methods=['POST'])
def release_locker(assignment_id):
    """Release locker assignment after OTP verification"""
    try:
        data = request.get_json(silent=True) or {}
        otp = data.get('otp', '').strip()
        
        if not otp:
            return jsonify({'success': False, 'message': 'Customer approval OTP is required for release'}), 400
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT la.*, c.email 
            FROM locker_assignments la
            JOIN customers c ON la.customer_id = c.id
            WHERE la.id = ? AND la.status = "Active"
        ''', (assignment_id,))
        assignment = cursor.fetchone()
        
        if not assignment:
            conn.close()
            return jsonify({'success': False, 'message': 'Active assignment not found'}), 404
            
        email = assignment['email']
        
        # Verify OTP
        cursor.execute('SELECT * FROM otp_verifications WHERE email = ? AND otp = ?', (email, otp))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid OTP provided.'}), 400
            
        # Delete OTP
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        
        # Update assignment status
        cursor.execute('UPDATE locker_assignments SET status = "Cancelled" WHERE id = ?', (assignment_id,))
        
        # Update locker availability
        cursor.execute('UPDATE lockers SET is_available = 1 WHERE id = ?', (assignment['locker_id'],))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Locker released successfully'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/admin/send-expiry-alerts', methods=['POST'])
def send_expiry_alerts():
    """Send expiry alert emails to customers whose locker is expiring within 30 days"""
    try:
        data = request.get_json(silent=True) or {}
        days_threshold = int(data.get('days', 30))   # default: warn 30 days before

        today = datetime.now().date()
        warn_before = today + timedelta(days=days_threshold)

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT la.end_date, la.monthly_rent, la.duration_months,
                   l.locker_number,
                   c.username, c.email
            FROM locker_assignments la
            JOIN lockers l ON la.locker_id = l.id
            JOIN customers c ON la.customer_id = c.id
            WHERE la.status = "Active"
              AND la.end_date <= ?
              AND la.end_date >= ?
        ''', (str(warn_before), str(today)))

        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return jsonify({
                'success': True,
                'message': f'No lockers expiring within {days_threshold} days. No alerts sent.',
                'notified': 0
            }), 200

        notified = 0
        failed  = []

        for row in rows:
            end_date     = row['end_date']
            locker_num   = row['locker_number']
            username     = row['username']
            email        = row['email']
            monthly_rent = row['monthly_rent']

            # Days remaining
            try:
                exp_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            except ValueError:
                exp_date = datetime.strptime(end_date, '%Y-%m-%d %H:%M:%S').date()
            days_left = (exp_date - today).days

            subject = f"⚠️ Locker #{locker_num} Expiry Reminder – Smart Bank Locker"
            body_html = f"""
                <p>Hello <strong>{username}</strong>,</p>
                <p>This is an important reminder that your locker lease is expiring soon.</p>
                <div style="background:#fff8e1;border-left:4px solid #f0a500;padding:16px 20px;
                            border-radius:6px;margin:20px 0;">
                    <p style="margin:4px 0;"><strong>Locker Number:</strong> #{locker_num}</p>
                    <p style="margin:4px 0;"><strong>Expiry Date:</strong> {end_date}</p>
                    <p style="margin:4px 0;"><strong>Days Remaining:</strong>
                        <span style="color:#e65100;font-weight:700;">{days_left} day{'s' if days_left != 1 else ''}</span>
                    </p>
                    <p style="margin:4px 0;"><strong>Monthly Rent:</strong> ₹{monthly_rent}</p>
                </div>
                <p>Your locker date will be expiring soon. Please visit the bank before the expiry date
                   to renew your locker lease and avoid losing access to your locker contents.</p>
                <p style="color:#c0392b;font-weight:600;">
                    ⚠️ Failure to renew on time may result in your locker being released.
                </p>
                <p>For any queries, please contact your nearest branch immediately.</p>
                <p>Thank you,<br><strong>Smart Bank Locker Team</strong></p>
            """

            ok, _ = send_notification_email(email, subject, body_html)
            if ok:
                notified += 1
            else:
                failed.append(email)

        msg = f'Expiry alerts sent to {notified} customer(s).'
        if failed:
            msg += f' Failed for: {", ".join(failed)}'

        return jsonify({
            'success': True,
            'message': msg,
            'notified': notified,
            'failed': failed
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/customer/lockers', methods=['GET'])
def get_customer_lockers():
    """Get customer's assigned lockers (requires customer_id query param)"""

    try:
        customer_id = request.args.get('customer_id')
        
        if not customer_id:
            return jsonify({'success': False, 'message': 'customer_id is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT la.*, l.locker_number, l.size
            FROM locker_assignments la
            JOIN lockers l ON la.locker_id = l.id
            WHERE la.customer_id = ? AND la.status = "Active"
            ORDER BY la.created_at DESC
        ''', (customer_id,))
        assignments = cursor.fetchall()
        conn.close()
        
        lockers_list = []
        for assignment in assignments:
            lockers_list.append({
                'assignment_id': assignment['id'],
                'locker_id': assignment['locker_id'],
                'locker_number': assignment['locker_number'],
                'size': assignment['size'],
                'start_date': assignment['start_date'],
                'end_date': assignment['end_date'],
                'duration_months': assignment['duration_months'],
                'monthly_rent': assignment['monthly_rent'],
                'status': assignment['status']
            })
        
        return jsonify({'success': True, 'lockers': lockers_list}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# LOCKER CONTENT ENDPOINTS
# ============================================================================

@app.route('/api/locker-contents/<int:assignment_id>', methods=['GET'])
def get_locker_contents(assignment_id):
    """Get contents of a locker"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT * FROM locker_contents WHERE locker_assignment_id = ? ORDER BY added_at DESC',
            (assignment_id,)
        )
        contents = cursor.fetchall()
        conn.close()
        
        contents_list = []
        for content in contents:
            contents_list.append({
                'id': content['id'],
                'item_description': content['item_description'],
                'image_data': content['image_data'],
                'content_type': content['content_type'] or 'text',
                'added_at': content['added_at']
            })
        
        return jsonify({'success': True, 'contents': contents_list}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/locker-contents', methods=['POST'])
def add_locker_content():
    """Add text item to locker"""
    try:
        data = request.json
        assignment_id = data.get('assignment_id')
        item_description = data.get('item_description')

        if not assignment_id or not item_description:
            return jsonify({'success': False, 'message': 'assignment_id and item_description are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Verify assignment exists
        cursor.execute('SELECT * FROM locker_assignments WHERE id = ?', (assignment_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Assignment not found'}), 404

        cursor.execute(
            'INSERT INTO locker_contents (locker_assignment_id, item_description, content_type) VALUES (?, ?, ?)',
            (assignment_id, item_description, 'text')
        )
        conn.commit()
        content_id = cursor.lastrowid
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Item added successfully',
            'content': {
                'id': content_id,
                'assignment_id': assignment_id,
                'item_description': item_description,
                'content_type': 'text'
            }
        }), 201

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/locker-contents/image', methods=['POST'])
def add_locker_image():
    """Add image to locker (base64 encoded)"""
    try:
        data = request.json
        assignment_id = data.get('assignment_id')
        image_data = data.get('image_data')   # base64 data URL
        item_description = data.get('item_description', '')  # optional caption

        if not assignment_id or not image_data:
            return jsonify({'success': False, 'message': 'assignment_id and image_data are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Verify assignment exists
        cursor.execute('SELECT * FROM locker_assignments WHERE id = ?', (assignment_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Assignment not found'}), 404

        cursor.execute(
            'INSERT INTO locker_contents (locker_assignment_id, item_description, image_data, content_type) VALUES (?, ?, ?, ?)',
            (assignment_id, item_description or None, image_data, 'image')
        )
        conn.commit()
        content_id = cursor.lastrowid
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Image added successfully',
            'content': {
                'id': content_id,
                'assignment_id': assignment_id,
                'content_type': 'image'
            }
        }), 201

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/locker-contents/<int:content_id>', methods=['DELETE'])
def delete_locker_content(content_id):
    """Remove item from locker"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM locker_contents WHERE id = ?', (content_id,))
        conn.commit()
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'success': False, 'message': 'Content not found'}), 404
        
        conn.close()
        return jsonify({'success': True, 'message': 'Item removed successfully'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# LOCKER SECURITY ENDPOINTS
# ============================================================================

@app.route('/api/customer/set-locker-password', methods=['POST'])
def set_locker_password():
    """Set locker password for customer"""
    try:
        data = request.json
        customer_id = data.get('customer_id')
        password = data.get('password')
        
        if not customer_id or not password:
            return jsonify({'success': False, 'message': 'customer_id and password are required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if customer exists
        cursor.execute('SELECT * FROM customers WHERE id = ?', (customer_id,))
        customer = cursor.fetchone()
        
        if not customer:
            conn.close()
            return jsonify({'success': False, 'message': 'Customer not found'}), 404
            
        # Optional: Check if already set, though user might want to update it? 
        # Requirement says "if not set password, then it should set". 
        # For security, updating usually requires old password. 
        # For now assuming this is strictly for initial setup or simple reset if logic allows.
        # But let's stick to "if not set" logic for safety, user didn't ask for reset.
        if customer['locker_password_hash']:
             conn.close()
             return jsonify({'success': False, 'message': 'Locker password already set'}), 400

        password_hash = hash_password(password)
        
        cursor.execute('UPDATE customers SET locker_password_hash = ? WHERE id = ?', (password_hash, customer_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Locker password set successfully'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/customer/verify-locker-password', methods=['POST'])
def verify_locker_password():
    """Verify locker password"""
    try:
        data = request.json
        customer_id = data.get('customer_id')
        password = data.get('password')
        
        if not customer_id or not password:
            return jsonify({'success': False, 'message': 'customer_id and password are required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT locker_password_hash FROM customers WHERE id = ?', (customer_id,))
        customer = cursor.fetchone()
        conn.close()
        
        if not customer:
             return jsonify({'success': False, 'message': 'Customer not found'}), 404
             
        if not customer['locker_password_hash']:
             return jsonify({'success': False, 'message': 'Locker password not set'}), 400
             
        if verify_password(customer['locker_password_hash'], password):
            return jsonify({'success': True, 'message': 'Password correct'}), 200
        else:
            return jsonify({'success': False, 'message': 'Invalid locker password'}), 401
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# FORGOT LOCKER PASSWORD ENDPOINT
# ============================================================================

@app.route('/api/customer/forgot-locker-password', methods=['POST'])
def forgot_locker_password():
    """Reset locker password using username and email"""
    try:
        data = request.json
        customer_id = data.get('customer_id')
        username = data.get('username')
        email = data.get('email')
        new_password = data.get('new_password')
        
        if not all([customer_id, username, email, new_password]):
            return jsonify({'success': False, 'message': 'All fields are required'}), 400
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify the username and email match the customer_id
        cursor.execute(
            'SELECT * FROM customers WHERE id = ? AND username = ? AND email = ?', 
            (customer_id, username, email)
        )
        customer = cursor.fetchone()
        
        if not customer:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid username or email provided'}), 401
            
        # Update the locker password
        password_hash = hash_password(new_password)
        cursor.execute('UPDATE customers SET locker_password_hash = ? WHERE id = ?', (password_hash, customer_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Locker password reset successfully'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# FORGOT PASSWORD ENDPOINTS
# ============================================================================

@app.route('/api/auth/forgot-password/send-otp', methods=['POST'])
def forgot_password_send_otp():
    """Step 1 – Validate username + email, then send OTP to that email."""
    try:
        data = request.json
        username = (data.get('username') or '').strip()
        email = (data.get('email') or '').strip()

        if not username or not email:
            return jsonify({'success': False, 'message': 'Username and email are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT * FROM customers WHERE username = ? AND email = ?',
            (username, email)
        )
        customer = cursor.fetchone()
        conn.close()

        if not customer:
            return jsonify({'success': False, 'message': 'No account found with that username and email'}), 404

        # Validate SMTP is configured
        if not app.config['MAIL_USERNAME'] or app.config['MAIL_USERNAME'] == 'your-email@gmail.com':
            return jsonify({
                'success': False,
                'message': 'Email service is not configured. Please contact the administrator.'
            }), 503

        # Generate 6-digit OTP and store it
        otp = ''.join(random.choices(string.digits, k=6))
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        cursor.execute('INSERT INTO otp_verifications (email, otp) VALUES (?, ?)', (email, otp))
        conn.commit()
        conn.close()

        # Customised subject for password reset
        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = app.config['MAIL_DEFAULT_SENDER']
            msg['To'] = email
            msg['Subject'] = "Smart Bank Locker - Password Reset OTP"

            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width:480px;margin:0 auto;padding:30px;border:1px solid #e0e0e0;border-radius:10px;">
                    <h2 style="color:#1a73e8;">Smart Bank Locker</h2>
                    <p>Hello <strong>{customer['username']}</strong>,</p>
                    <p>We received a request to reset your password. Your OTP is:</p>
                    <div style="font-size:2.5rem;font-weight:800;letter-spacing:8px;text-align:center;
                                padding:20px;background:#f4f6fa;border-radius:8px;color:#1a73e8;margin:20px 0;">
                        {otp}
                    </div>
                    <p>This code is valid for <strong>10 minutes</strong>.</p>
                    <p style="color:#888;font-size:0.9rem;">If you did not request a password reset, please ignore this email.</p>
                    <hr style="border:none;border-top:1px solid #eee;margin:20px 0;">
                    <p style="color:#aaa;font-size:0.8rem;">Smart Bank Locker Automation System</p>
                </div>
            </body>
            </html>
            """
            msg.attach(MIMEText(html_body, 'html'))

            server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
            server.send_message(msg)
            server.quit()
        except Exception as e:
            print(f"[EMAIL ERROR] {str(e)}")
            return jsonify({'success': False, 'message': f'Failed to send OTP email: {str(e)}'}), 500

        return jsonify({'success': True, 'message': 'OTP sent to your registered email address'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/auth/forgot-password/verify-otp', methods=['POST'])
def forgot_password_verify_otp():
    """Step 2 – Verify the OTP (does NOT delete it so reset step can proceed)."""
    try:
        data = request.json
        email = (data.get('email') or '').strip()
        otp = (data.get('otp') or '').strip()

        if not email or not otp:
            return jsonify({'success': False, 'message': 'Email and OTP are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM otp_verifications WHERE email = ? AND otp = ?', (email, otp))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid OTP'}), 400

        created_at = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
        if datetime.utcnow() - created_at > timedelta(minutes=10):
            cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
            conn.commit()
            conn.close()
            return jsonify({'success': False, 'message': 'OTP has expired. Please request a new one.'}), 400

        conn.close()
        return jsonify({'success': True, 'message': 'OTP verified successfully'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/auth/forgot-password/reset', methods=['POST'])
def forgot_password_reset():
    """Step 3 – Reset the password after OTP has been verified."""
    try:
        data = request.json
        email = (data.get('email') or '').strip()
        otp = (data.get('otp') or '').strip()
        new_password = data.get('new_password', '')

        if not email or not otp or not new_password:
            return jsonify({'success': False, 'message': 'Email, OTP and new password are required'}), 400

        if len(new_password) < 8:
            return jsonify({'success': False, 'message': 'Password must be at least 8 characters'}), 400

        # Re-verify OTP as a security guard
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM otp_verifications WHERE email = ? AND otp = ?', (email, otp))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid or expired OTP. Please start over.'}), 400

        created_at = datetime.strptime(row['created_at'], '%Y-%m-%d %H:%M:%S')
        if datetime.utcnow() - created_at > timedelta(minutes=10):
            cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
            conn.commit()
            conn.close()
            return jsonify({'success': False, 'message': 'OTP has expired. Please start over.'}), 400

        # Update password
        new_hash = hash_password(new_password)
        cursor.execute('UPDATE customers SET password_hash = ? WHERE email = ?', (new_hash, email))
        cursor.execute('DELETE FROM otp_verifications WHERE email = ?', (email,))
        conn.commit()
        conn.close()

        return jsonify({'success': True, 'message': 'Password reset successfully! Please log in with your new password.'}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# CUSTOMER VISIT TRACKING ENDPOINTS
# ============================================================================

@app.route('/api/customer/record-visit', methods=['POST'])
def record_customer_visit():
    """Record a customer locker visit (called when customer opens their locker)"""
    try:
        data = request.json
        customer_id = data.get('customer_id')
        assignment_id = data.get('assignment_id')  # optional

        if not customer_id:
            return jsonify({'success': False, 'message': 'customer_id is required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Verify customer exists
        cursor.execute('SELECT id FROM customers WHERE id = ?', (customer_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Customer not found'}), 404

        cursor.execute(
            'INSERT INTO customer_visits (customer_id, locker_assignment_id) VALUES (?, ?)',
            (customer_id, assignment_id)
        )
        conn.commit()
        visit_id = cursor.lastrowid
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Visit recorded',
            'visit_id': visit_id
        }), 201

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/customer/<int:customer_id>/visits', methods=['GET'])
def get_customer_visits(customer_id):
    """Get visit history for a customer with monthly summary"""
    try:
        # Optional: filter by month (YYYY-MM), defaults to current month
        month_filter = request.args.get('month')  # e.g. '2026-05'

        conn = get_db_connection()
        cursor = conn.cursor()

        # All visits for this customer, newest first
        cursor.execute('''
            SELECT cv.id, cv.visited_at, cv.locker_assignment_id,
                   l.locker_number
            FROM customer_visits cv
            LEFT JOIN locker_assignments la ON cv.locker_assignment_id = la.id
            LEFT JOIN lockers l ON la.locker_id = l.id
            WHERE cv.customer_id = ?
            ORDER BY cv.visited_at DESC
        ''', (customer_id,))
        rows = cursor.fetchall()

        # Monthly count – current calendar month
        from datetime import date
        current_month = month_filter or date.today().strftime('%Y-%m')
        cursor.execute('''
            SELECT COUNT(*) as cnt
            FROM customer_visits
            WHERE customer_id = ?
              AND strftime('%Y-%m', visited_at) = ?
        ''', (customer_id, current_month))
        monthly_count = cursor.fetchone()['cnt']
        conn.close()

        visits = []
        for row in rows:
            visits.append({
                'id': row['id'],
                'visited_at': row['visited_at'],
                'locker_number': row['locker_number'],
                'assignment_id': row['locker_assignment_id']
            })

        return jsonify({
            'success': True,
            'customer_id': customer_id,
            'month': current_month,
            'monthly_count': monthly_count,
            'visits': visits
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# UTILITY ENDPOINTS
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'success': True, 'message': 'Server is running'}), 200

# ============================================================================
# RUN APPLICATION
# ============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("Smart Bank Locker Automation System - Backend Server")
    print("=" * 60)
    print("\nServer starting on http://localhost:5000")
    print("\nAPI Endpoints:")
    print("  - POST /api/auth/register - Customer registration")
    print("  - POST /api/auth/login - Customer login")
    print("  - POST /api/admin/login - Admin login")
    print("  - GET  /api/customers - Get all customers")
    print("  - GET  /api/lockers - Get all lockers")
    print("  - POST /api/lockers/assign - Assign locker to customer")
    print("\nDefault Admin Credentials:")
    print(f"  Username: {Config.DEFAULT_ADMIN_USERNAME}")
    print(f"  Password: {Config.DEFAULT_ADMIN_PASSWORD}")
    print("=" * 60)
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5000)
