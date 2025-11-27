import os
import sqlite3
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
import razorpay
from datetime import datetime
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import secrets

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Configuration
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'soch-art-event-2025-secure-key')
    DATABASE_PATH = 'registrations.db'
    RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID')
    RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET')
    
    # Email Configuration
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    EMAIL_ADDRESS = os.environ.get('EMAIL_ADDRESS')
    EMAIL_PASSWORD = os.environ.get('EMAIL_PASSWORD')
    ADMIN_EMAILS = ["vanitarkadam@gmail.com"]

app.config.from_object(Config)

# Initialize Razorpay client with error handling
try:
    razorpay_client = razorpay.Client(auth=(Config.RAZORPAY_KEY_ID, Config.RAZORPAY_KEY_SECRET))
    RAZORPAY_ENABLED = True
    print("✅ Razorpay client initialized successfully")
except Exception as e:
    razorpay_client = None
    RAZORPAY_ENABLED = False
    print(f"❌ Razorpay client initialization failed: {e}")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize DB
def init_db():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registration_id TEXT UNIQUE,
            child_name TEXT NOT NULL,
            child_age INTEGER NOT NULL,
            grade TEXT NOT NULL,
            parent_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            art_categories TEXT NOT NULL,
            allergies TEXT,
            photo_permission BOOLEAN,
            razorpay_order_id TEXT,
            razorpay_payment_id TEXT,
            transaction_id TEXT,
            amount_paid REAL DEFAULT 100.0,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'confirmed'
        )
    ''')
    conn.commit()
    conn.close()
    logger.info("Database initialized")

init_db()

def generate_registration_id():
    return f"ART{secrets.token_hex(4).upper()}"

class EmailService:
    def __init__(self):
        self.smtp_server = Config.SMTP_SERVER
        self.smtp_port = Config.SMTP_PORT
        self.email_address = Config.EMAIL_ADDRESS
        self.email_password = Config.EMAIL_PASSWORD

    def send_email(self, to_email, subject, body):
        """Send email to specified address"""
        try:
            # Check if email credentials are configured
            if not self.email_address or not self.email_password:
                logger.warning("Email credentials not configured - skipping email")
                return False

            msg = MIMEMultipart()
            msg['From'] = f"Soch International School <{self.email_address}>"
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'html'))
            
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.email_address, self.email_password)
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False

    def send_registration_confirmation(self, registration_data):
        """Send confirmation email to parent"""
        subject = "Art Event Registration Confirmation - Soch International School"
        
        body = f"""
        <html>
        <body>
            <h2>Soch International School - Little Artists Fair</h2>
            <h3>Registration Confirmation</h3>
            
            <p>Dear {registration_data.get('parentName')},</p>
            
            <p>Thank you for registering your child for our <strong>Little Artists Fair</strong>!</p>
            
            <div style="background: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0;">
                <h4>Registration Details:</h4>
                <p><strong>Registration ID:</strong> {registration_data.get('registrationId')}</p>
                <p><strong>Child's Name:</strong> {registration_data.get('childName')}</p>
                <p><strong>Grade:</strong> {registration_data.get('grade')}</p>
                <p><strong>Parent Name:</strong> {registration_data.get('parentName')}</p>
                <p><strong>Transaction ID:</strong> {registration_data.get('transactionId')}</p>
                <p><strong>Amount Paid:</strong> ₹100</p>
            </div>
            
            <div style="background: #fff3cd; padding: 15px; border-radius: 8px; margin: 15px 0;">
                <h4>Event Details:</h4>
                <p><strong>Date:</strong> 9th January, 2026</p>
                <p><strong>Time:</strong> 9:00 AM - 12:00 PM</p>
                <p><strong>Venue:</strong> Soch International School</p>
            </div>
            
            <p>We look forward to seeing your child at the event!</p>
            
            <p>Best regards,<br>
            Soch International School<br>
            📞 +91 83789 81408</p>
        </body>
        </html>
        """
        
        parent_email = registration_data.get('email')
        if parent_email:
            return self.send_email(parent_email, subject, body)
        return False

    def send_admin_notification(self, registration_data):
        """Send notification to admin"""
        subject = f"New Registration: {registration_data.get('childName')} - Art Event"
        
        body = f"""
        <html>
        <body>
            <h3>New Art Event Registration Received</h3>
            
            <div style="background: #f8f9fa; padding: 15px; border-radius: 8px;">
                <p><strong>Registration Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p><strong>Child's Name:</strong> {registration_data.get('childName')}</p>
                <p><strong>Age:</strong> {registration_data.get('childAge')}</p>
                <p><strong>Grade:</strong> {registration_data.get('grade')}</p>
                <p><strong>Parent Name:</strong> {registration_data.get('parentName')}</p>
                <p><strong>Email:</strong> {registration_data.get('email')}</p>
                <p><strong>Phone:</strong> {registration_data.get('phone')}</p>
                <p><strong>Art Categories:</strong> {registration_data.get('artCategories')}</p>
                <p><strong>Registration ID:</strong> {registration_data.get('registrationId')}</p>
                <p><strong>Transaction ID:</strong> {registration_data.get('transactionId')}</p>
            </div>
        </body>
        </html>
        """
        
        # Send to all admin emails
        results = []
        for admin_email in Config.ADMIN_EMAILS:
            results.append(self.send_email(admin_email, subject, body))
        
        return any(results)

email_service = EmailService()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/registration')
@app.route('/registration.html')
def registration():
    return render_template('registration.html')

# Serve static files
@app.route('/<path:filename>')
def serve_files(filename):
    return send_from_directory('.', filename)

@app.route('/images/<path:filename>')
def serve_images(filename):
    return send_from_directory('images', filename)

# API Routes
@app.route('/test-api')
def test_api():
    return jsonify({
        'status': 'Backend is running!',
        'timestamp': datetime.now().isoformat(),
        'configuration': {
            'razorpay_configured': bool(Config.RAZORPAY_KEY_ID),
            'email_configured': bool(Config.EMAIL_ADDRESS),
            'database_initialized': True
        },
        'endpoints': {
            'create_order': '/api/create-order (POST)',
            'verify_payment': '/api/verify-payment (POST)', 
            'stats': '/api/stats (GET)',
            'health': '/health (GET)',
            'test_api': '/test-api (GET)'
        }
    })

@app.route('/api/create-order', methods=['POST'])
def create_order():
    try:
        if not razorpay_client:
            return jsonify({
                'success': False,
                'message': 'Payment service not configured. Please check Razorpay credentials.'
            }), 500

        data = request.get_json()
        amount = data.get('amount', 10000)  # 100 INR in paise
        
        # Create Razorpay order
        order_data = {
            'amount': amount,
            'currency': 'INR',
            'payment_capture': 1
        }
        
        order = razorpay_client.order.create(data=order_data)
        
        logger.info(f"Order created successfully: {order['id']}")
        return jsonify({
            'success': True,
            'order_id': order['id'],
            'amount': order['amount'],
            'currency': order['currency']
        })
        
    except Exception as e:
        logger.error(f"Error creating order: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to create payment order. Please try again.'
        }), 500

@app.route('/api/verify-payment', methods=['POST'])
def verify_payment():
    try:
        if not razorpay_client:
            return jsonify({
                'success': False,
                'message': 'Payment service not available'
            }), 500

        data = request.get_json()
        payment_id = data.get('razorpay_payment_id')
        order_id = data.get('razorpay_order_id')
        signature = data.get('razorpay_signature')
        form_data = data.get('formData')
        
        if not all([payment_id, order_id, signature, form_data]):
            return jsonify({
                'success': False,
                'message': 'Missing payment data'
            }), 400
        
        # Verify payment signature
        params_dict = {
            'razorpay_order_id': order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        }
        
        razorpay_client.utility.verify_payment_signature(params_dict)
        
        # Payment verified successfully
        registration_id = generate_registration_id()
        
        # Save to database
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO registrations 
            (registration_id, child_name, child_age, grade, parent_name, email, phone, 
             art_categories, allergies, photo_permission, razorpay_order_id, razorpay_payment_id, 
             transaction_id, amount_paid, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            registration_id,
            form_data['childName'],
            form_data['childAge'],
            form_data['grade'],
            form_data['parentName'],
            form_data['email'],
            form_data['phone'],
            form_data['artCategories'],
            form_data.get('allergies', ''),
            bool(form_data.get('photos', False)),
            order_id,
            payment_id,
            payment_id,  # Using payment_id as transaction_id
            100.0,  # 100 INR
            'completed'
        ))
        
        conn.commit()
        conn.close()
        
        # Prepare registration data for emails
        registration_data = {
            **form_data,
            'registrationId': registration_id,
            'transactionId': payment_id
        }

        # Send emails (non-blocking)
        try:
            email_service.send_registration_confirmation(registration_data)
            email_service.send_admin_notification(registration_data)
        except Exception as email_error:
            logger.error(f"Email sending failed but registration saved: {email_error}")

        logger.info(f"Registration completed successfully: {registration_id}")
        return jsonify({
            'success': True,
            'registrationId': registration_id,
            'message': 'Registration completed successfully'
        })
        
    except razorpay.errors.SignatureVerificationError as e:
        logger.error(f"Payment signature verification failed: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Payment verification failed: Invalid signature'
        }), 400
    except Exception as e:
        logger.error(f"Payment verification failed: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Payment verification failed. Please contact support.'
        }), 400

@app.route('/api/registrations')
def get_registrations():
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM registrations ORDER BY registration_date DESC')
        registrations = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        columns = ['id', 'registration_id', 'child_name', 'child_age', 'grade', 'parent_name', 
                  'email', 'phone', 'art_categories', 'allergies', 'photo_permission', 
                  'razorpay_order_id', 'razorpay_payment_id', 'transaction_id', 
                  'amount_paid', 'registration_date', 'status']
        
        result = []
        for row in registrations:
            result.append(dict(zip(columns, row)))
            
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"Error fetching registrations: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats')
def get_stats():
    try:
        conn = sqlite3.connect(Config.DATABASE_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM registrations')
        total = cursor.fetchone()[0]
        conn.close()
        return jsonify({
            'total_registrations': total,
            'last_updated': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Stats fetch error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/health')
def health_check():
    return jsonify({
        'status': 'healthy',
        'service': 'Soch Art Event Registration',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0',
        'razorpay_enabled': RAZORPAY_ENABLED
    })

@app.route('/api/debug')
def debug_info():
    """Debug endpoint to check configuration"""
    return jsonify({
        'razorpay_configured': bool(Config.RAZORPAY_KEY_ID),
        'razorpay_enabled': RAZORPAY_ENABLED,
        'email_configured': bool(Config.EMAIL_ADDRESS),
        'database_path': Config.DATABASE_PATH
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"""
    🚀 Soch International School - Art Event Backend
    📍 Running on: http://localhost:{port}
    🔗 Main Site: http://localhost:{port}/
    🔗 Registration: http://localhost:{port}/registration
    📊 Stats: http://localhost:{port}/api/stats
    🩺 Health: http://localhost:{port}/health
    🐛 Debug: http://localhost:{port}/api/debug
    
    ✅ Configuration Status:
       • Razorpay: {'✅ Configured' if Config.RAZORPAY_KEY_ID else '❌ Not Configured'}
       • Email: {'✅ Configured' if Config.EMAIL_ADDRESS else '❌ Not Configured'}
       • Database: ✅ Initialized
    """)
    app.run(host='0.0.0.0', port=port, debug=True)