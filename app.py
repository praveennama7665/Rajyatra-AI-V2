"""
RajYatra AI v3.0 — Complete Production Backend
All features: Guide portal, Reviews, Live Location, Verification flow, Applications
"""

import os, random, string, time, json, math
from datetime import datetime, timedelta
from functools import wraps
from dotenv import load_dotenv

load_dotenv()


from flask import (Flask, render_template, request, jsonify,
                   session, redirect, url_for, send_from_directory)
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import (LoginManager, UserMixin, login_user,
                         logout_user, login_required, current_user)
from authlib.integrations.flask_client import OAuth

app = Flask(__name__)
app.config['SECRET_KEY']                  = os.environ.get('SECRET_KEY', 'rajyatra-v3-secret-2025')
app.config['SQLALCHEMY_DATABASE_URI']     = 'sqlite:///rajyatra.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER']              = 'uploads'
app.config['MAX_CONTENT_LENGTH']         = 16 * 1024 * 1024

GEMINI_API_KEY  = os.environ.get('GEMINI_API_KEY', '')
RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', 'rzp_test_rajyatra')

db            = SQLAlchemy(app)
bcrypt        = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'auth_page'
oauth         = OAuth(app)

print("CLIENT ID =", os.environ.get("GOOGLE_CLIENT_ID"))
print("CLIENT SECRET =", os.environ.get("GOOGLE_CLIENT_SECRET"))

google_oauth = oauth.register(
    name='google',
    client_id=os.environ.get('GOOGLE_CLIENT_ID', ''),
    client_secret=os.environ.get('GOOGLE_CLIENT_SECRET', ''),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'},
)

# ── Gemini AI ────────────────────────────────────────────
gemini_model = None
try:
    import google.generativeai as genai
    if GEMINI_API_KEY:
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_model = genai.GenerativeModel('gemini-1.5-flash')
except Exception as e:
    print(f"Gemini init: {e}")

# ══════════════════════════════════════════════════════════
# DATABASE MODELS
# ══════════════════════════════════════════════════════════

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id                = db.Column(db.Integer, primary_key=True)
    name              = db.Column(db.String(120), nullable=False)
    email             = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone             = db.Column(db.String(20), nullable=True)
    password_hash     = db.Column(db.String(256), nullable=True)
    role              = db.Column(db.String(20), default='tourist')  # tourist/guide/admin/super_admin
    subscription_tier = db.Column(db.Integer, default=0)             # 0=Free,1=Student,2=Regular
    is_blocked        = db.Column(db.Boolean, default=False)
    is_verified       = db.Column(db.Boolean, default=False)
    tracking_consent  = db.Column(db.Boolean, default=False)
    current_lat       = db.Column(db.Float, nullable=True)
    current_lng       = db.Column(db.Float, nullable=True)
    last_seen         = db.Column(db.DateTime, nullable=True)
    google_id         = db.Column(db.String(120), nullable=True)
    profile_pic       = db.Column(db.String(300), nullable=True)
    otp_code          = db.Column(db.String(6),  nullable=True)
    otp_expiry        = db.Column(db.DateTime,   nullable=True)
    # Admin-specific
    admin_permissions = db.Column(db.Text, nullable=True)  # JSON list of allowed actions
    created_at        = db.Column(db.DateTime, default=datetime.utcnow)

    def is_active(self):
        return not self.is_blocked

    def get_permissions(self):
        if self.role == 'super_admin':
            return ['all']
        if self.admin_permissions:
            try:
                return json.loads(self.admin_permissions)
            except:
                pass
        # Default admin permissions
        if self.role == 'admin':
            return ['places','guides','users','bookings','reviews','applications','locations']
        return []

    def has_perm(self, perm):
        perms = self.get_permissions()
        return 'all' in perms or perm in perms

    bookings      = db.relationship('Booking',      backref='user', lazy=True, foreign_keys='Booking.user_id')
    hidden_places = db.relationship('HiddenPlace',  backref='uploader', lazy=True)
    admin_logs    = db.relationship('AdminLog',     backref='admin', lazy=True, foreign_keys='AdminLog.admin_id')
    guide_app     = db.relationship('GuideApplication', backref='applicant', lazy=True, uselist=False)


class GuideApplication(db.Model):
    __tablename__ = 'guide_applications'
    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    name           = db.Column(db.String(120), nullable=False)
    phone          = db.Column(db.String(20),  nullable=False)
    email          = db.Column(db.String(180), nullable=False)
    city           = db.Column(db.String(100), nullable=False)
    languages      = db.Column(db.String(300), nullable=False)  # JSON
    experience     = db.Column(db.Integer, default=1)
    price_per_day  = db.Column(db.Float,   nullable=False)
    bio            = db.Column(db.Text,    nullable=False)
    id_proof       = db.Column(db.String(300), nullable=True)   # uploaded filename
    status         = db.Column(db.String(20), default='pending')  # pending/approved/rejected
    admin_note     = db.Column(db.String(500), nullable=True)
    guide_id       = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=True)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)


class HiddenPlace(db.Model):
    __tablename__ = 'hidden_places'
    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title           = db.Column(db.String(200), nullable=False)
    city            = db.Column(db.String(100), nullable=False)
    description     = db.Column(db.Text, nullable=False)
    image_filename  = db.Column(db.String(300), nullable=True)
    latitude        = db.Column(db.Float, nullable=True)
    longitude       = db.Column(db.Float, nullable=True)
    approval_status = db.Column(db.String(20), default='pending')  # pending/approved/rejected/featured
    admin_note      = db.Column(db.String(500), nullable=True)
    is_featured     = db.Column(db.Boolean, default=False)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)
    reviews         = db.relationship('PlaceReview', backref='place', lazy=True, cascade='all,delete')

    @property
    def avg_rating(self):
        if not self.reviews: return 0.0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self):
        return len(self.reviews)


class PlaceReview(db.Model):
    __tablename__ = 'place_reviews'
    id         = db.Column(db.Integer, primary_key=True)
    place_id   = db.Column(db.Integer, db.ForeignKey('hidden_places.id'), nullable=False, index=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    rating     = db.Column(db.Integer, nullable=False)
    comment    = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewer   = db.relationship('User', backref='place_reviews')


class Guide(db.Model):
    __tablename__ = 'guides'
    id                   = db.Column(db.Integer, primary_key=True)
    user_id              = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # linked user account
    name                 = db.Column(db.String(120), nullable=False)
    phone                = db.Column(db.String(15),  nullable=False)
    email                = db.Column(db.String(180), nullable=False)
    languages_spoken     = db.Column(db.String(300), nullable=False)
    expert_city          = db.Column(db.String(100), nullable=False)
    years_experience     = db.Column(db.Integer, default=1)
    price_per_day        = db.Column(db.Float,   nullable=False)
    verification_badge   = db.Column(db.Boolean, default=False)
    verification_fee_paid= db.Column(db.Boolean, default=False)
    listing_tier         = db.Column(db.String(20), default='basic')
    bio                  = db.Column(db.Text,    nullable=True)
    photo                = db.Column(db.String(300), nullable=True)
    is_active            = db.Column(db.Boolean, default=True)
    is_featured          = db.Column(db.Boolean, default=False)
    total_revenue        = db.Column(db.Float, default=0.0)
    commission_rate      = db.Column(db.Float, default=10.0)  # percentage
    created_at           = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship('Booking',     backref='guide', lazy=True)
    reviews  = db.relationship('GuideReview', backref='guide', lazy=True, cascade='all,delete')
    verify_requests = db.relationship('VerificationRequest', backref='guide', lazy=True)

    @property
    def avg_rating(self):
        if not self.reviews: return 0.0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self):
        return len(self.reviews)

    @property
    def pending_verify_request(self):
        return any(r.status == 'pending' for r in self.verify_requests)


class VerificationRequest(db.Model):
    """Guide sends this after paying subscription"""
    __tablename__ = 'verification_requests'
    id          = db.Column(db.Integer, primary_key=True)
    guide_id    = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=False)
    payment_id  = db.Column(db.String(200), nullable=False)  # proof of payment
    message     = db.Column(db.Text, nullable=True)
    status      = db.Column(db.String(20), default='pending')  # pending/approved/rejected
    admin_note  = db.Column(db.String(500), nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


class GuideReview(db.Model):
    __tablename__ = 'guide_reviews'
    id         = db.Column(db.Integer, primary_key=True)
    guide_id   = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=False, index=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    rating     = db.Column(db.Integer, nullable=False)
    comment    = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewer   = db.relationship('User', backref='guide_reviews')


class Booking(db.Model):
    __tablename__ = 'bookings'
    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    guide_id        = db.Column(db.Integer, db.ForeignKey('guides.id'), nullable=False, index=True)
    execution_date  = db.Column(db.Date,    nullable=False)
    base_price      = db.Column(db.Float,   nullable=False)
    commission_cut  = db.Column(db.Float,   nullable=False)
    payment_id      = db.Column(db.String(200), nullable=True)
    order_status    = db.Column(db.String(20), default='pending')  # pending/confirmed/cancelled/rejected
    guide_response  = db.Column(db.String(20), default='pending')  # pending/accepted/rejected
    user_message    = db.Column(db.Text, nullable=True)
    guide_note      = db.Column(db.Text, nullable=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)


class AdminLog(db.Model):
    __tablename__ = 'admin_logs'
    id                = db.Column(db.Integer, primary_key=True)
    admin_id          = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    designated_action = db.Column(db.Text,    nullable=False)
    target_type       = db.Column(db.String(50), nullable=True)
    target_id         = db.Column(db.Integer,    nullable=True)
    timestamp         = db.Column(db.DateTime,   default=datetime.utcnow)


class SavedItinerary(db.Model):
    __tablename__ = 'saved_itineraries'
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title      = db.Column(db.String(200), nullable=False)
    content    = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Announcement(db.Model):
    __tablename__ = 'announcements'
    id         = db.Column(db.Integer, primary_key=True)
    title      = db.Column(db.String(200), nullable=False)
    message    = db.Column(db.Text,    nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    is_active  = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ══════════════════════════════════════════════════════════
# DECORATORS
# ══════════════════════════════════════════════════════════

def admin_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Login required'}), 401
        if current_user.role not in ('admin', 'super_admin'):
            return jsonify({'error': 'Admin access required'}), 403
        if current_user.is_blocked:
            return jsonify({'error': 'Account blocked'}), 403
        return f(*a, **kw)
    return dec

def super_admin_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Login required'}), 401
        if current_user.role != 'super_admin':
            return jsonify({'error': 'Super admin only'}), 403
        return f(*a, **kw)
    return dec

def guide_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Login required'}), 401
        if current_user.role not in ('guide', 'admin', 'super_admin'):
            return jsonify({'error': 'Guide access required'}), 403
        return f(*a, **kw)
    return dec

@login_manager.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))

def log_action(action, target_type=None, target_id=None):
    if current_user.is_authenticated and current_user.role in ('admin', 'super_admin'):
        db.session.add(AdminLog(
            admin_id=current_user.id,
            designated_action=action,
            target_type=target_type,
            target_id=target_id
        ))
        db.session.commit()

# ══════════════════════════════════════════════════════════
# STATIC DATA
# ══════════════════════════════════════════════════════════

RAJASTHAN_CITIES = [
    "Jaipur","Jodhpur","Udaipur","Jaisalmer","Pushkar","Ajmer","Bikaner",
    "Kota","Alwar","Bharatpur","Chittorgarh","Bundi","Sawai Madhopur",
    "Sikar","Nagaur","Barmer","Jhunjhunu","Tonk","Dholpur","Karauli",
    "Baran","Jhalawar","Pratapgarh","Rajsamand","Pali","Sirohi","Jalor",
    "Hanumangarh","Sri Ganganagar","Dungarpur","Banswara","Dausa","Churu",
    "Mount Abu","Mandawa","Shekhawati","Ranthambore","Kumbhalgarh","Balotra",
    "Beawar","Bhilwara","Nathdwara","Hindaun","Makrana","Nimbahera"
]

FAMOUS_PLACES = [
    {"id":1,"title":"Hawa Mahal","city":"Jaipur","category":"famous",
     "description":"The iconic 'Palace of Winds' with 953 intricately latticed windows, built in 1799 by Maharaja Sawai Pratap Singh. The five-storey façade resembles a honeycomb and allowed royal ladies to observe street life without being seen.",
     "image":"https://images.unsplash.com/photo-1599661046827-dacff0c0f09a?w=800&q=80&auto=format&fit=crop",
     "latitude":26.9239,"longitude":75.8267,"entry_fee":"₹50 Indians / ₹200 Foreign","best_time":"October to March"},
    {"id":2,"title":"Mehrangarh Fort","city":"Jodhpur","category":"famous",
     "description":"One of India's largest forts, standing 400 feet above Jodhpur on a rocky hill. Built in 1459 by Rao Jodha, it offers panoramic views of the Blue City and houses a world-class museum.",
     "image":"https://images.unsplash.com/photo-1590050752117-238cb0fb12b1?w=800&q=80&auto=format&fit=crop",
     "latitude":26.2975,"longitude":73.0187,"entry_fee":"₹100 Indians","best_time":"October to February"},
    {"id":3,"title":"City Palace Udaipur","city":"Udaipur","category":"famous",
     "description":"A magnificent palace complex on the eastern bank of Lake Pichola, built over 400 years by the Mewar dynasty. Parts of it are still a royal residence — a true living palace.",
     "image":"https://images.unsplash.com/photo-1587135941948-670b381f08ce?w=800&q=80&auto=format&fit=crop",
     "latitude":24.5765,"longitude":73.6834,"entry_fee":"₹250 Indians","best_time":"September to March"},
    {"id":4,"title":"Jaisalmer Fort (Sonar Qila)","city":"Jaisalmer","category":"famous",
     "description":"One of the world's few living forts — 3,000 people still reside within its golden sandstone walls. Rising from the Thar Desert, it glows golden at sunset, earning its nickname 'Golden Fort'.",
     "image":"https://images.unsplash.com/photo-1586500036706-41963de24d8b?w=800&q=80&auto=format&fit=crop",
     "latitude":26.9124,"longitude":70.9127,"entry_fee":"Free (palace museum ₹100)","best_time":"November to February"},
    {"id":5,"title":"Pushkar Lake & Brahma Temple","city":"Pushkar","category":"famous",
     "description":"One of only 14 Brahma temples worldwide, surrounded by 52 sacred ghats around the holy Pushkar Lake. The annual Pushkar Camel Fair (November) draws 200,000+ visitors.",
     "image":"https://images.unsplash.com/photo-1549880338-65ddcdfd017b?w=800&q=80&auto=format&fit=crop",
     "latitude":26.4897,"longitude":74.5511,"entry_fee":"Free","best_time":"October to March"},
    {"id":6,"title":"Ranthambore National Park","city":"Sawai Madhopur","category":"famous",
     "description":"India's most famous tiger reserve, spread over 392 sq km at the junction of the Aravalli and Vindhya ranges. Highest tiger sighting probability in Asia. Tigers often spotted near the historic Ranthambore Fort ruins.",
     "image":"https://images.unsplash.com/photo-1516483638261-f4dbaf036963?w=800&q=80&auto=format&fit=crop",
     "latitude":26.0173,"longitude":76.5026,"entry_fee":"₹1500+ per safari","best_time":"October to June"},
    {"id":7,"title":"Chittorgarh Fort","city":"Chittorgarh","category":"famous",
     "description":"India's largest fort by area (700 acres), a UNESCO World Heritage Site and the symbol of Rajput valor. Home to the legendary Rani Padmavati and site of three Jauhars (mass self-immolation) by Rajput women.",
     "image":"https://images.unsplash.com/photo-1477587458883-47145ed6736c?w=800&q=80&auto=format&fit=crop",
     "latitude":24.8877,"longitude":74.6442,"entry_fee":"₹40 Indians","best_time":"October to March"},
    {"id":8,"title":"Kumbhalgarh Fort","city":"Rajsamand","category":"famous",
     "description":"Home to the world's second-longest continuous wall (36km) after the Great Wall of China. Birthplace of Maharana Pratap. The fort is surrounded by a wildlife sanctuary and offers breathtaking sunset views.",
     "image":"https://images.unsplash.com/photo-1524492412937-b28074a5d7da?w=800&q=80&auto=format&fit=crop",
     "latitude":25.1481,"longitude":73.5887,"entry_fee":"₹40 Indians","best_time":"October to March"},
]

def gen_otp():
    return ''.join(random.choices(string.digits, k=6))

def send_otp(email, otp, name):
    print(f"\n{'='*40}\n📧 OTP for {name} ({email}): {otp}\n{'='*40}\n")

def notify_booking_accepted(booking):
    """Simulate sending guide's contact to user"""
    guide = booking.guide
    user  = booking.user
    print(f"\n{'='*50}")
    print(f"📱 BOOKING ACCEPTED NOTIFICATION")
    print(f"To: {user.name} ({user.email})")
    print(f"Guide: {guide.name}")
    print(f"Guide Phone: {guide.phone}")
    print(f"Guide Email: {guide.email}")
    print(f"Date: {booking.execution_date}")
    print(f"{'='*50}\n")

# ══════════════════════════════════════════════════════════
# PAGE ROUTES
# ══════════════════════════════════════════════════════════

@app.route('/')
def index():
    if not session.get('visited'):
        session['visited'] = True
        return redirect(url_for('onboarding'))
    return render_template('index.html')

@app.route('/onboarding')
def onboarding():
    return render_template('onboarding.html')

@app.route('/explore')
def explore():
    return render_template('explore.html')

@app.route('/auth')
def auth_page():
    if current_user.is_authenticated and not current_user.is_blocked:
        return redirect('/')
    return render_template('auth.html')

@app.route('/pricing')
def pricing():
    return render_template('pricing.html', razorpay_key=RAZORPAY_KEY_ID)

@app.route('/guides')
def guides_page():
    return render_template('guides.html')

@app.route('/ai-assistant')
def ai_assistant():
    return render_template('ai_assistant.html')

@app.route('/upload')
@login_required
def upload_page():
    return render_template('upload.html')

@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html')

@app.route('/become-guide')
@login_required
def become_guide():
    return render_template('become_guide.html')

@app.route('/guide-portal')
@login_required
def guide_portal():
    if current_user.role not in ('guide', 'admin', 'super_admin'):
        return redirect('/')
    return render_template('guide_portal.html')

@app.route('/admin')
@login_required
def admin_page():
    if current_user.role not in ('admin', 'super_admin'):
        return redirect('/')
    return render_template('admin.html')

@app.route('/super-admin')
@login_required
def super_admin_page():
    if current_user.role != 'super_admin':
        return redirect('/')
    return render_template('super_admin.html')

# ══════════════════════════════════════════════════════════
# AUTH API
# ══════════════════════════════════════════════════════════

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    d = request.get_json()
    name = d.get('name','').strip()
    email = d.get('email','').strip().lower()
    password = d.get('password','')
    phone = d.get('phone','').strip()
    if not all([name, email, password]):
        return jsonify({'success':False,'message':'All fields are required'}), 400
    if len(password) < 8:
        return jsonify({'success':False,'message':'Password must be at least 8 characters'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'success':False,'message':'Email already registered. Please login.'}), 409
    otp = gen_otp()
    session['pending_user'] = {
        'name':name,'email':email,'phone':phone,
        'pw': bcrypt.generate_password_hash(password).decode(),
        'otp':otp,'exp':(datetime.utcnow()+timedelta(minutes=10)).isoformat()
    }
    send_otp(email, otp, name)
    return jsonify({'success':True,'message':f'OTP sent to {email}','dev_otp':otp})

@app.route('/api/auth/verify-otp', methods=['POST'])
def api_verify_otp():
    d = request.get_json()
    p = session.get('pending_user')
    if not p:
        return jsonify({'success':False,'message':'Session expired. Register again.'}), 400
    if datetime.utcnow() > datetime.fromisoformat(p['exp']):
        session.pop('pending_user',None)
        return jsonify({'success':False,'message':'OTP expired.'}), 400
    if d.get('otp','').strip() != p['otp']:
        return jsonify({'success':False,'message':'Incorrect OTP.'}), 400
    u = User(name=p['name'],email=p['email'],phone=p.get('phone'),
             password_hash=p['pw'],is_verified=True)
    db.session.add(u); db.session.commit()
    session.pop('pending_user',None)
    login_user(u)
    return jsonify({'success':True,'message':f'Welcome to RajYatra, {u.name}!'})

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    d = request.get_json()
    email = d.get('email','').strip().lower()
    pw    = d.get('password','')
    u = User.query.filter_by(email=email).first()
    if not u or not u.password_hash or not bcrypt.check_password_hash(u.password_hash, pw):
        return jsonify({'success':False,'message':'Invalid email or password'}), 401
    if u.is_blocked:
        return jsonify({'success':False,'message':'Your account has been blocked. Contact support.'}), 403
    # update last seen & location
    u.last_seen = datetime.utcnow()
    db.session.commit()
    login_user(u, remember=True)
    return jsonify({'success':True,'message':f'Welcome back, {u.name}!',
                    'user':{'name':u.name,'role':u.role,'tier':u.subscription_tier}})

@app.route('/api/auth/logout')
def api_logout():
    logout_user()
    return jsonify({'success':True})

@app.route('/api/auth/me')
def api_me():
    if current_user.is_authenticated and not current_user.is_blocked:
        # update last_seen
        current_user.last_seen = datetime.utcnow()
        db.session.commit()
        return jsonify({'authenticated':True,'user':{
            'id':current_user.id,'name':current_user.name,'email':current_user.email,
            'role':current_user.role,'tier':current_user.subscription_tier,
            'profile_pic':current_user.profile_pic or
              f'https://ui-avatars.com/api/?name={current_user.name.replace(" ","+")}&background=E65A28&color=fff&size=150'
        }})
    return jsonify({'authenticated':False})

@app.route('/api/auth/forgot-password', methods=['POST'])
def api_forgot():
    email = request.get_json().get('email','').strip().lower()
    u = User.query.filter_by(email=email).first()
    otp = gen_otp()
    if u:
        u.otp_code  = otp
        u.otp_expiry= datetime.utcnow()+timedelta(minutes=10)
        db.session.commit()
        send_otp(email, otp, u.name)
    return jsonify({'success':True,'message':'If registered, OTP sent to your email.','dev_otp':otp})

@app.route('/api/auth/verify-reset-otp', methods=['POST'])
def api_verify_reset():
    d = request.get_json()
    email = d.get('email','').strip().lower()
    u = User.query.filter_by(email=email).first()
    if not u or u.otp_code != d.get('otp','').strip():
        return jsonify({'success':False,'message':'Invalid OTP'}), 400
    if datetime.utcnow() > u.otp_expiry:
        return jsonify({'success':False,'message':'OTP expired'}), 400
    session['reset_email'] = email
    return jsonify({'success':True})

@app.route('/api/auth/reset-password', methods=['POST'])
def api_reset_pw():
    pw    = request.get_json().get('password','')
    email = session.get('reset_email')
    if not email: return jsonify({'success':False,'message':'Session expired'}), 400
    if len(pw) < 8: return jsonify({'success':False,'message':'Password must be 8+ characters'}), 400
    u = User.query.filter_by(email=email).first()
    u.password_hash = bcrypt.generate_password_hash(pw).decode()
    u.otp_code = None; u.otp_expiry = None
    db.session.commit(); session.pop('reset_email',None)
    return jsonify({'success':True,'message':'Password reset! Please login.'})

@app.route('/auth/google')
def google_login():
    return google_oauth.authorize_redirect(url_for('google_callback',_external=True))

@app.route('/auth/google/callback')
def google_callback():
    try:
        token = google_oauth.authorize_access_token()
        info  = google_oauth.userinfo()
        email = info.get('email')
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(name=info.get('name','User'),email=email,
                     google_id=info.get('sub'),profile_pic=info.get('picture'),is_verified=True)
            db.session.add(u); db.session.commit()
        elif not u.google_id:
            u.google_id = info.get('sub')
            if info.get('picture'): u.profile_pic = info.get('picture')
            db.session.commit()
        if u.is_blocked: return redirect('/auth?error=blocked')
        u.last_seen = datetime.utcnow(); db.session.commit()
        login_user(u, remember=True)
        return redirect('/')
    except Exception as e:
        return redirect(f'/auth?error=google_failed')

# ══════════════════════════════════════════════════════════
# LOCATION API
# ══════════════════════════════════════════════════════════

@app.route('/api/location/update', methods=['POST'])
@login_required
def update_location():
    d = request.get_json()
    if not d.get('consent'): return jsonify({'success':False}), 400
    current_user.current_lat     = d.get('latitude')
    current_user.current_lng     = d.get('longitude')
    current_user.tracking_consent= True
    current_user.last_seen       = datetime.utcnow()
    db.session.commit()
    return jsonify({'success':True})

# ══════════════════════════════════════════════════════════
# PLACES API
# ══════════════════════════════════════════════════════════

@app.route('/api/places')
def api_places():
    city = request.args.get('city','')
    cat  = request.args.get('category','all')
    lat  = request.args.get('lat', type=float)
    lng  = request.args.get('lng', type=float)

    places = []
    for p in FAMOUS_PLACES:
        places.append({**p, 'rating':4.8, 'review_count':0})

    q = HiddenPlace.query.filter(HiddenPlace.approval_status.in_(['approved','featured']))
    if city and city != 'all': q = q.filter_by(city=city)
    for h in q.all():
        places.append({'id':f'h{h.id}','title':h.title,'city':h.city,'category':'hidden',
            'description':h.description,'is_featured':h.is_featured,
            'image':url_for('uploaded_file',filename=h.image_filename) if h.image_filename else
                    'https://images.unsplash.com/photo-1524492412937-b28074a5d7da?w=600&q=75',
            'latitude':h.latitude,'longitude':h.longitude,
            'rating':h.avg_rating,'review_count':h.review_count,
            'entry_fee':'Community Spot','best_time':'Any time'})

    if cat != 'all': places = [p for p in places if p.get('category')==cat]
    if city and city != 'all':
        places = [p for p in places if p.get('city','').lower()==city.lower()]

    if lat and lng:
        def dist(p):
            if p.get('latitude') and p.get('longitude'):
                dlat=math.radians(p['latitude']-lat); dlng=math.radians(p['longitude']-lng)
                a=math.sin(dlat/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(p['latitude']))*math.sin(dlng/2)**2
                return 2*math.asin(math.sqrt(a))*6371
            return 9999
        places.sort(key=dist)

    return jsonify({'success':True,'places':places,'cities':RAJASTHAN_CITIES})

@app.route('/api/places/upload', methods=['POST'])
@login_required
def api_upload_place():
    title = request.form.get('title','').strip()
    city  = request.form.get('city','').strip()
    desc  = request.form.get('description','').strip()
    lat   = request.form.get('latitude')
    lng   = request.form.get('longitude')
    if not all([title,city,desc]):
        return jsonify({'success':False,'message':'All fields are required'}), 400
    fn = None
    if 'image' in request.files:
        f = request.files['image']
        if f and f.filename:
            ext = f.filename.rsplit('.',1)[-1].lower()
            if ext not in ['jpg','jpeg','png','webp']:
                return jsonify({'success':False,'message':'Only JPG/PNG/WebP allowed'}), 400
            fn = f'place_{current_user.id}_{int(time.time())}.{ext}'
            f.save(os.path.join(app.config['UPLOAD_FOLDER'], fn))
    place = HiddenPlace(user_id=current_user.id,title=title,city=city,description=desc,
                        image_filename=fn,
                        latitude=float(lat) if lat else None,
                        longitude=float(lng) if lng else None)
    db.session.add(place); db.session.commit()
    return jsonify({'success':True,'message':'Hidden gem submitted for review!'})

@app.route('/api/places/<int:place_id>/reviews', methods=['GET','POST'])
def place_reviews(place_id):
    place = db.session.get(HiddenPlace, place_id)
    if not place: return jsonify({'success':False,'message':'Place not found'}), 404
    if request.method == 'POST':
        if not current_user.is_authenticated:
            return jsonify({'success':False,'message':'Login required to review'}), 401
        d = request.get_json()
        rating = int(d.get('rating',0))
        if not 1 <= rating <= 5:
            return jsonify({'success':False,'message':'Rating must be 1–5'}), 400
        ex = PlaceReview.query.filter_by(place_id=place_id,user_id=current_user.id).first()
        if ex: ex.rating=rating; ex.comment=d.get('comment','')
        else: db.session.add(PlaceReview(place_id=place_id,user_id=current_user.id,
                                          rating=rating,comment=d.get('comment','')))
        db.session.commit()
        return jsonify({'success':True,'message':'Review submitted!'})
    reviews = PlaceReview.query.filter_by(place_id=place_id).order_by(PlaceReview.created_at.desc()).all()
    return jsonify({'success':True,'reviews':[{
        'id':r.id,'rating':r.rating,'comment':r.comment,
        'reviewer':r.reviewer.name,'date':r.created_at.strftime('%d %b %Y')
    } for r in reviews],
    'avg': place.avg_rating,'count': place.review_count})

# ══════════════════════════════════════════════════════════
# GUIDES API
# ══════════════════════════════════════════════════════════

@app.route('/api/guides')
def api_guides():
    city = request.args.get('city','')
    q = Guide.query.filter_by(is_active=True)
    if city and city != 'all': q = q.filter_by(expert_city=city)
    guides = q.order_by(Guide.is_featured.desc(), Guide.verification_badge.desc()).all()
    result = []
    for g in guides:
        try: langs = json.loads(g.languages_spoken)
        except: langs = [g.languages_spoken]
        result.append({
            'id':g.id,'name':g.name,'city':g.expert_city,'languages':langs,
            'experience':g.years_experience,'price':g.price_per_day,
            'verified':g.verification_badge,'featured':g.is_featured,
            'tier':g.listing_tier,'rating':g.avg_rating,'review_count':g.review_count,
            'bio':g.bio or 'Experienced local guide ready to show you the best of Rajasthan!',
            'photo':g.photo or f'https://ui-avatars.com/api/?name={g.name.replace(" ","+")}&background=E65A28&color=fff&size=150',
            'has_pending_verify': g.pending_verify_request
        })
    return jsonify({'success':True,'guides':result,'cities':RAJASTHAN_CITIES})

@app.route('/api/guides/<int:guide_id>/reviews', methods=['GET','POST'])
def guide_reviews(guide_id):
    guide = db.session.get(Guide, guide_id)
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    if request.method == 'POST':
        if not current_user.is_authenticated:
            return jsonify({'success':False,'message':'Login required'}), 401
        d = request.get_json()
        rating = int(d.get('rating',0))
        if not 1 <= rating <= 5:
            return jsonify({'success':False,'message':'Rating must be 1–5'}), 400
        ex = GuideReview.query.filter_by(guide_id=guide_id,user_id=current_user.id).first()
        if ex: ex.rating=rating; ex.comment=d.get('comment','')
        else: db.session.add(GuideReview(guide_id=guide_id,user_id=current_user.id,
                                          rating=rating,comment=d.get('comment','')))
        db.session.commit()
        return jsonify({'success':True,'message':'Review submitted!'})
    reviews = GuideReview.query.filter_by(guide_id=guide_id).order_by(GuideReview.created_at.desc()).all()
    return jsonify({'success':True,'reviews':[{
        'id':r.id,'rating':r.rating,'comment':r.comment,
        'reviewer':r.reviewer.name,'date':r.created_at.strftime('%d %b %Y')
    } for r in reviews],
    'avg':guide.avg_rating,'count':guide.review_count})

@app.route('/api/guides/book', methods=['POST'])
@login_required
def api_book_guide():
    d = request.get_json()
    guide = db.session.get(Guide, d.get('guide_id'))
    if not guide or not guide.is_active:
        return jsonify({'success':False,'message':'Guide not available'}), 404
    try: exec_date = datetime.strptime(d.get('date',''), '%Y-%m-%d').date()
    except: return jsonify({'success':False,'message':'Invalid date'}), 400
    commission = round(guide.price_per_day * (guide.commission_rate/100), 2)
    booking = Booking(
        user_id=current_user.id, guide_id=guide.id,
        execution_date=exec_date, base_price=guide.price_per_day,
        commission_cut=commission, payment_id=d.get('payment_id','PENDING'),
        order_status='pending', guide_response='pending',
        user_message=d.get('message',''))
    db.session.add(booking); db.session.commit()
    return jsonify({'success':True,'message':f'Booking request sent to {guide.name}! They will respond within 24 hours.','booking_id':booking.id})

# ── Guide Portal API ─────────────────────────────────────
@app.route('/api/guide-portal/profile')
@login_required
@guide_required
def guide_portal_profile():
    guide = Guide.query.filter_by(user_id=current_user.id).first()
    if not guide: return jsonify({'success':False,'message':'Guide profile not found'}), 404
    try: langs = json.loads(guide.languages_spoken)
    except: langs = []
    # pending verify request
    pending_vr = VerificationRequest.query.filter_by(guide_id=guide.id,status='pending').first()
    return jsonify({'success':True,'guide':{
        'id':guide.id,'name':guide.name,'city':guide.expert_city,
        'phone':guide.phone,'email':guide.email,'languages':langs,
        'experience':guide.years_experience,'price':guide.price_per_day,
        'verified':guide.verification_badge,'tier':guide.listing_tier,
        'rating':guide.avg_rating,'review_count':guide.review_count,
        'total_revenue':guide.total_revenue,'commission_rate':guide.commission_rate,
        'bio':guide.bio,'photo':guide.photo or f'https://ui-avatars.com/api/?name={guide.name.replace(" ","+")}&background=E65A28&color=fff',
        'fee_paid':guide.verification_fee_paid,
        'has_pending_verify': bool(pending_vr),
        'verify_status': pending_vr.status if pending_vr else None
    }})

@app.route('/api/guide-portal/bookings')
@login_required
@guide_required
def guide_portal_bookings():
    guide = Guide.query.filter_by(user_id=current_user.id).first()
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    status_filter = request.args.get('status','all')
    q = Booking.query.filter_by(guide_id=guide.id)
    if status_filter != 'all': q = q.filter_by(order_status=status_filter)
    bookings = q.order_by(Booking.created_at.desc()).all()
    result = []
    for b in bookings:
        u = b.user
        result.append({
            'id':b.id,
            'tourist_name': u.name if u else 'N/A',
            'tourist_phone': u.phone if u else 'N/A',
            'tourist_email': u.email if u else 'N/A',
            'date': b.execution_date.strftime('%d %b %Y'),
            'amount': b.base_price,
            'commission': b.commission_cut,
            'net': b.base_price - b.commission_cut,
            'status': b.order_status,
            'guide_response': b.guide_response,
            'message': b.user_message or '',
            'created': b.created_at.strftime('%d %b %Y')
        })
    return jsonify({'success':True,'bookings':result})

@app.route('/api/guide-portal/bookings/<int:booking_id>/respond', methods=['POST'])
@login_required
@guide_required
def guide_respond_booking(booking_id):
    guide = Guide.query.filter_by(user_id=current_user.id).first()
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    booking = db.session.get(Booking, booking_id)
    if not booking or booking.guide_id != guide.id:
        return jsonify({'success':False,'message':'Booking not found'}), 404
    if booking.guide_response != 'pending':
        return jsonify({'success':False,'message':'Already responded to this booking'}), 400

    d = request.get_json()
    response   = d.get('response')  # 'accepted' or 'rejected'
    guide_note = d.get('note','')
    if response not in ('accepted','rejected'):
        return jsonify({'success':False,'message':'Invalid response'}), 400

    booking.guide_response = response
    booking.guide_note     = guide_note
    booking.order_status   = 'confirmed' if response == 'accepted' else 'rejected'

    if response == 'accepted':
        guide.total_revenue += (booking.base_price - booking.commission_cut)
        notify_booking_accepted(booking)

    db.session.commit()
    msg = 'Booking accepted! Tourist has been notified with your contact details.' if response == 'accepted' else 'Booking rejected.'
    return jsonify({'success':True,'message':msg})

@app.route('/api/guide-portal/verification-request', methods=['POST'])
@login_required
@guide_required
def guide_verify_request():
    guide = Guide.query.filter_by(user_id=current_user.id).first()
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    if guide.verification_badge:
        return jsonify({'success':False,'message':'Already verified!'}), 400
    if not guide.verification_fee_paid:
        return jsonify({'success':False,'message':'Please purchase a subscription plan first'}), 400
    if VerificationRequest.query.filter_by(guide_id=guide.id,status='pending').first():
        return jsonify({'success':False,'message':'Verification request already pending'}), 400
    d = request.get_json()
    vr = VerificationRequest(guide_id=guide.id,
                              payment_id=d.get('payment_id','PLAN_PAID'),
                              message=d.get('message',''))
    db.session.add(vr); db.session.commit()
    return jsonify({'success':True,'message':'Verification request sent to admin!'})

# ── Guide Application API ────────────────────────────────
@app.route('/api/guide-application', methods=['POST'])
@login_required
def submit_guide_application():
    if current_user.guide_app:
        return jsonify({'success':False,'message':'You have already submitted an application'}), 400
    d = request.get_json()
    required = ['name','phone','email','city','languages','experience','price','bio']
    for field in required:
        if not d.get(field):
            return jsonify({'success':False,'message':f'{field} is required'}), 400
    app_obj = GuideApplication(
        user_id=current_user.id,
        name=d['name'], phone=d['phone'], email=d['email'],
        city=d['city'], languages=json.dumps(d['languages'] if isinstance(d['languages'],list) else [d['languages']]),
        experience=int(d['experience']), price_per_day=float(d['price']),
        bio=d['bio']
    )
    db.session.add(app_obj); db.session.commit()
    return jsonify({'success':True,'message':'Application submitted! Admin will review within 48 hours.'})

@app.route('/api/guide-application/status')
@login_required
def guide_app_status():
    app_obj = current_user.guide_app
    if not app_obj: return jsonify({'success':True,'application':None})
    return jsonify({'success':True,'application':{
        'status':app_obj.status,'city':app_obj.city,
        'created':app_obj.created_at.strftime('%d %b %Y'),
        'note':app_obj.admin_note
    }})

# ══════════════════════════════════════════════════════════
# AI API
# ══════════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are RajYatra AI, an expert tourism guide for Rajasthan, India.

LANGUAGE: Always respond in clear, friendly English.

YOUR EXPERTISE:
- Detailed trip itineraries for all Rajasthan cities and districts
- Food recommendations (Dal Baati Churma, Laal Maas, Ker Sangri, Ghevar, Pyaaz ki Kachori, Makhaniya Lassi)
- Fort and palace histories with dates and stories
- Festival guides (Pushkar Mela, Gangaur, Teej, Desert Festival, Marwar Festival, Kite Festival)
- Budget travel tips with actual INR prices
- Hidden gems and off-the-beaten-path experiences
- Shopping guides (Blue Pottery, Block Printing, Leheriya, Gemstones, Meenakari, Bandhej)
- Transport options (trains, buses, camel safari, jeep safari)
- Best seasons, weather advice

RESPONSE STYLE:
- Use **bold** for place names and key info
- Use bullet points for lists
- Include practical info: timings, entry fees, transport
- For itineraries: organize by day
- Keep responses helpful, warm, and informative
- End with an offer to help with follow-up questions"""

@app.route('/api/ai/chat', methods=['POST'])
def api_ai_chat():
    d = request.get_json()
    user_msg = d.get('message','').strip()
    history  = d.get('history',[])
    if not user_msg: return jsonify({'success':False,'message':'Please enter a message'}), 400

    if gemini_model:
        try:
            chat_hist = []
            for h in history[-8:]:
                role = 'user' if h.get('role')=='user' else 'model'
                chat_hist.append({'role':role,'parts':[h.get('content','')]})
            chat  = gemini_model.start_chat(history=chat_hist)
            resp  = chat.send_message(f"{SYSTEM_PROMPT}\n\nUser: {user_msg}")
            reply = resp.text
            if current_user.is_authenticated and any(w in user_msg.lower() for w in ['itinerary','trip','plan','tour','days','visit']):
                db.session.add(SavedItinerary(
                    user_id=current_user.id,
                    title=f"Trip Plan – {datetime.utcnow().strftime('%d %b %Y')}",
                    content=reply))
                db.session.commit()
            return jsonify({'success':True,'response':reply})
        except Exception as e:
            print(f"Gemini error: {e}")

    return jsonify({'success':True,'response':smart_fallback(user_msg),'fallback':True})

def smart_fallback(msg):
    m = msg.lower()
    if any(w in m for w in ['jaipur','pink city','hawa mahal','amber fort']):
        return """**Jaipur — The Pink City 🏰**

**Must-Visit Places:**
- **Hawa Mahal** – 953-window Palace of Winds (Entry: ₹50, Best time: Morning)
- **Amber Fort** – Magnificent hilltop fort with elephant rides (Entry: ₹100, 11km from city)
- **City Palace** – Royal residence with a stunning museum (Entry: ₹200)
- **Jantar Mantar** – World's largest stone observatory (Entry: ₹50)
- **Nahargarh Fort** – Best sunset views over Jaipur (Entry: Free)

**Food to Try:**
Dal Baati Churma at Chokhi Dhani • Pyaaz ki Kachori at Rawat Misthan • Lassi at MI Road • Ghevar sweets

**Practical Info:**
- **Best Time:** October to March
- **Getting Around:** Auto-rickshaw (₹50-150), Taxi full day ₹800-1200
- **Budget:** ₹1500-2000/day (budget) | ₹4000-6000/day (mid-range)

Would you like a day-by-day Jaipur itinerary?"""

    elif any(w in m for w in ['jodhpur','blue city','mehrangarh']):
        return """**Jodhpur — The Blue City 💙**

**Must-Visit Places:**
- **Mehrangarh Fort** – One of India's largest forts, 400ft above the city (Entry: ₹100)
- **Jaswant Thada** – Beautiful white marble cenotaph ("Taj Mahal of Marwar")
- **Umaid Bhawan Palace** – Part museum, still a royal residence
- **Clock Tower & Sardar Market** – Best spices, handicrafts, street food

**Food to Try:**
Mirchi Bada (the original!) • Makhaniya Lassi • Mawa Kachori • Mutton Soganri

**Getting Around:** Auto ₹30-100 | Taxi ₹600-800/day | Old city best on foot
**Best Time:** October to February"""

    elif any(w in m for w in ['udaipur','lake city','pichola','city palace udaipur']):
        return """**Udaipur — The Lake City 🌊**

**Must-Visit Places:**
- **City Palace** – Largest palace in Rajasthan with stunning lake views (Entry: ₹250)
- **Lake Pichola** – Boat ride at sunset ₹400 — magical experience
- **Jag Mandir** – Beautiful palace island accessible by boat
- **Saheliyon ki Bari** – Garden of the Maidens with fountains (Entry: ₹10)
- **Bagore ki Haveli** – Evening cultural show at 7pm (Entry: ₹60)

**Food to Try:**
Thali at Ambrai Restaurant (lake view!) • Dal Baati Churma at Natraj • Rooftop cafes on Lal Ghat

**Best Experience:** Sunset boat ride + rooftop dinner overlooking the lake"""

    elif any(w in m for w in ['jaisalmer','golden city','sonar','desert','thar','camel']):
        return """**Jaisalmer — The Golden City 🏜️**

**Must-Visit Places:**
- **Jaisalmer Fort (Sonar Qila)** – Living fort, 3,000 residents inside! Wander the lanes.
- **Patwon ki Haveli** – Most elaborate haveli, 5 mansions in a row (Entry: ₹100)
- **Sam Sand Dunes** – 42km from city, best for camel safari & desert camping
- **Kuldhara** – Mysteriously abandoned village (ghost town) 23km from city

**Desert Experiences:**
- Camel Safari: Half-day ₹500 | Full day ₹1200 | Overnight camp ₹2000-4000
- Jeep safari also available
- Sunrise/sunset at Sam Dunes — unforgettable!

**Best Time:** November to February (avoid April-June, 45°C heat!)"""

    elif any(w in m for w in ['food','eat','dish','cuisine','restaurant','dal baati','laal maas']):
        return """**Rajasthani Cuisine Guide 🍽️**

**Must-Try Dishes:**
- **Dal Baati Churma** – The iconic dish! Hard wheat rolls with lentil curry and sweet churma
- **Laal Maas** – Fiery mutton curry with Mathania red chilies. One of India's spiciest!
- **Ker Sangri** – Desert beans and berries cooked with spices — a true desert delicacy
- **Pyaaz ki Kachori** – Flaky pastry with spiced onions, Jaipur's favorite breakfast
- **Ghevar** – Disc-shaped sweet soaked in sugar syrup, popular during festivals
- **Makhaniya Lassi** – Thick saffron lassi with cream — Jodhpur specialty

**Best Restaurants:**
- **Chokhi Dhani, Jaipur** – Village setting, unlimited Rajasthani thali ₹700
- **Rawat Misthan, Jaipur** – Best kachori since 1963
- **Gypsy Restaurant, Jaisalmer** – Rooftop, fort views, great food"""

    elif any(w in m for w in ['budget','cheap','cost','price','money','affordable']):
        return """**Rajasthan Budget Travel Guide 💰**

**Daily Budget Estimates:**

🎒 **Backpacker — ₹800-1200/day:**
- Dorm bed/budget room: ₹300-500
- Food (dhabas & local): ₹150-250
- Transport (bus/shared): ₹100-200
- Sightseeing: ₹100-200

💼 **Mid-Range — ₹2500-4000/day:**
- Guesthouse/heritage hotel: ₹1000-2000
- Food (mix of local & cafes): ₹400-700
- Private taxi: ₹500-800

**Money-Saving Tips:**
1. Travel overnight by train — saves hotel cost + transport
2. Eat where locals eat — dhaba meals ₹80-120, often the best food
3. Book safari directly — skip agent markup (save 30-40%)
4. Visit monuments in morning — avoid peak hour crowds
5. Bargain at markets — start at 40% of asking price"""

    elif any(w in m for w in ['itinerary','plan','days','trip','tour','schedule']):
        return """**Rajasthan Trip Planner 🗺️**

**Recommended Route (7 Days):**

**Day 1-2 — Jaipur (Pink City)**
Morning: Amber Fort • Afternoon: City Palace + Jantar Mantar • Evening: Hawa Mahal sunset

**Day 3 — Jaipur → Jodhpur** (5hrs by train/bus)
Evening: Mehrangarh Fort night view, explore Clock Tower market

**Day 4 — Jodhpur → Jaisalmer** (5hrs overnight)
Jaswant Thada + Sardar Market shopping in morning

**Day 5 — Jaisalmer**
Morning: Jaisalmer Fort + Patwon ki Haveli • Evening: Sam Dunes camel safari

**Day 6 — Jaisalmer → Udaipur** (overnight bus/train)

**Day 7 — Udaipur**
City Palace + Lake Pichola boat ride + Saheliyon ki Bari + sunset dinner

**Budget Estimate:** ₹8,000-12,000/person (budget) | ₹20,000-35,000 (mid-range)

Want details for any specific city or shorter trip?"""

    return """**Welcome to RajYatra AI! 🏰**

I'm your expert guide to Rajasthan — India's most colorful and historic state.

**Ask me about:**
- 🗺️ Trip planning — "Plan a 5-day Rajasthan trip"
- 🏰 City guides — "What to see in Udaipur?"
- 🍽️ Food — "Best Rajasthani dishes to try?"
- 💰 Budget tips — "How to travel Rajasthan cheaply?"
- 🎪 Festivals — "When is the Pushkar Camel Fair?"
- 🐪 Activities — "Best camel safari options?"
- 🛍️ Shopping — "Where to buy handicrafts in Jaipur?"

**Popular Destinations:** Jaipur • Jodhpur • Udaipur • Jaisalmer • Pushkar • Chittorgarh • Ranthambore

What would you like to explore?"""

# ══════════════════════════════════════════════════════════
# PAYMENT API
# ══════════════════════════════════════════════════════════

@app.route('/api/payment/create-order', methods=['POST'])
@login_required
def create_order():
    plan = request.get_json().get('plan')
    plans = {
        'student':  {'amount':9900, 'name':'Student Plan',  'tier':1},
        'regular':  {'amount':29900,'name':'Regular Plan',  'tier':2},
        'guide_verify': {'amount':49900,'name':'Guide Verification','tier':None}
    }
    if plan not in plans: return jsonify({'success':False,'message':'Invalid plan'}), 400
    pi = plans[plan]
    oid = f'order_rj_{current_user.id}_{int(time.time())}'
    return jsonify({'success':True,'order_id':oid,'amount':pi['amount'],
                    'currency':'INR','key':RAZORPAY_KEY_ID,
                    'name':'RajYatra AI','description':pi['name'],'plan':plan})

@app.route('/api/payment/verify', methods=['POST'])
@login_required
def verify_payment():
    d    = request.get_json()
    plan = d.get('plan')
    tier_map = {'student':1,'regular':2}
    if plan in tier_map:
        current_user.subscription_tier = tier_map[plan]
        db.session.commit()
        # If user is a guide, mark fee as paid
        guide = Guide.query.filter_by(user_id=current_user.id).first()
        if guide:
            guide.verification_fee_paid = True
            db.session.commit()
    elif plan == 'guide_verify':
        guide = Guide.query.filter_by(user_id=current_user.id).first()
        if guide:
            guide.verification_fee_paid = True
            db.session.commit()
    return jsonify({'success':True,'message':f'Payment successful! Plan activated.'})

# ══════════════════════════════════════════════════════════
# PROFILE API
# ══════════════════════════════════════════════════════════

@app.route('/api/profile/data')
@login_required
def profile_data():
    bookings = []
    for b in current_user.bookings:
        bookings.append({
            'id':b.id,'guide_name':b.guide.name if b.guide else 'N/A',
            'guide_phone': b.guide.phone if (b.guide and b.guide_response=='accepted') else '—',
            'date':b.execution_date.strftime('%d %b %Y'),'amount':b.base_price,
            'status':b.order_status,'guide_response':b.guide_response,'note':b.guide_note or ''
        })
    places = [{'id':p.id,'title':p.title,'city':p.city,
               'status':p.approval_status,'date':p.created_at.strftime('%d %b %Y')}
              for p in current_user.hidden_places]
    itin = [{'id':i.id,'title':i.title,'date':i.created_at.strftime('%d %b %Y'),'content':i.content}
            for i in SavedItinerary.query.filter_by(user_id=current_user.id).order_by(SavedItinerary.created_at.desc()).limit(10).all()]
    guide_app = None
    if current_user.guide_app:
        ga = current_user.guide_app
        guide_app = {'status':ga.status,'city':ga.city,'created':ga.created_at.strftime('%d %b %Y'),'note':ga.admin_note}
    tier_map = {0:'Free',1:'Student',2:'Regular'}
    return jsonify({'success':True,'profile':{
        'name':current_user.name,'email':current_user.email,'phone':current_user.phone or 'Not set',
        'tier':tier_map.get(current_user.subscription_tier,'Free'),
        'tier_num':current_user.subscription_tier,'role':current_user.role,
        'member_since':current_user.created_at.strftime('%B %Y'),
        'profile_pic':current_user.profile_pic or
          f'https://ui-avatars.com/api/?name={current_user.name.replace(" ","+")}&background=E65A28&color=fff&size=200'
    },'bookings':bookings,'places':places,'itineraries':itin,'guide_app':guide_app})

# ══════════════════════════════════════════════════════════
# ADMIN API
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/stats')
@login_required
@admin_required
def admin_stats():
    return jsonify({'success':True,'stats':{
        'total_users':         User.query.filter(User.role.in_(['tourist','guide'])).count(),
        'blocked_users':       User.query.filter_by(is_blocked=True).count(),
        'pending_places':      HiddenPlace.query.filter_by(approval_status='pending').count(),
        'approved_places':     HiddenPlace.query.filter_by(approval_status='approved').count(),
        'featured_places':     HiddenPlace.query.filter_by(is_featured=True).count(),
        'total_guides':        Guide.query.count(),
        'verified_guides':     Guide.query.filter_by(verification_badge=True).count(),
        'pending_verify_req':  VerificationRequest.query.filter_by(status='pending').count(),
        'pending_applications':GuideApplication.query.filter_by(status='pending').count(),
        'total_bookings':      Booking.query.count(),
        'pending_bookings':    Booking.query.filter_by(order_status='pending').count(),
        'student_subs':        User.query.filter_by(subscription_tier=1).count(),
        'regular_subs':        User.query.filter_by(subscription_tier=2).count(),
        'total_reviews':       GuideReview.query.count() + PlaceReview.query.count(),
    }})

@app.route('/api/admin/places')
@login_required
@admin_required
def admin_places():
    status = request.args.get('status','pending')
    places = HiddenPlace.query.filter_by(approval_status=status).order_by(HiddenPlace.created_at.desc()).all()
    return jsonify({'success':True,'places':[{
        'id':p.id,'title':p.title,'city':p.city,'description':p.description,
        'status':p.approval_status,'is_featured':p.is_featured,
        'uploader':p.uploader.name if p.uploader else 'Unknown',
        'uploader_email':p.uploader.email if p.uploader else '',
        'date':p.created_at.strftime('%d %b %Y'),
        'image_url': url_for('uploaded_file',filename=p.image_filename,_external=True) if p.image_filename else None,
        'image_filename': p.image_filename,
        'latitude':p.latitude,'longitude':p.longitude,'admin_note':p.admin_note,
        'avg_rating':p.avg_rating,'review_count':p.review_count
    } for p in places]})

@app.route('/api/admin/places/<int:pid>/action', methods=['POST'])
@login_required
@admin_required
def admin_place_action(pid):
    d      = request.get_json()
    action = d.get('action')  # approve/reject/feature/unfeature
    note   = d.get('note','')
    place  = db.session.get(HiddenPlace, pid)
    if not place: return jsonify({'success':False,'message':'Place not found'}), 404
    if action == 'approve':       place.approval_status='approved'
    elif action == 'reject':      place.approval_status='rejected'
    elif action == 'feature':     place.is_featured=True; place.approval_status='featured'
    elif action == 'unfeature':   place.is_featured=False; place.approval_status='approved'
    place.admin_note = note
    db.session.commit()
    log_action(f"{action.upper()} Place: '{place.title}' in {place.city}", 'place', pid)
    return jsonify({'success':True,'message':f'Place {action}d!'})

@app.route('/api/admin/places', methods=['POST'])
@login_required
@admin_required
def admin_add_place():
    d = request.get_json()
    place = HiddenPlace(user_id=current_user.id,title=d['title'],city=d['city'],
                        description=d['description'],latitude=d.get('lat'),
                        longitude=d.get('lng'),approval_status='approved')
    db.session.add(place); db.session.commit()
    log_action(f"DIRECT ADD Place: '{place.title}' in {place.city}", 'place', place.id)
    return jsonify({'success':True,'message':'Place added!'})

@app.route('/api/admin/reviews')
@login_required
@admin_required
def admin_reviews():
    guide_revs = GuideReview.query.order_by(GuideReview.created_at.desc()).limit(50).all()
    place_revs = PlaceReview.query.order_by(PlaceReview.created_at.desc()).limit(50).all()
    return jsonify({'success':True,
        'guide_reviews':[{'id':r.id,'reviewer':r.reviewer.name,'guide':r.guide.name,'rating':r.rating,'comment':r.comment,'date':r.created_at.strftime('%d %b %Y')} for r in guide_revs],
        'place_reviews':[{'id':r.id,'reviewer':r.reviewer.name,'place':r.place.title if r.place else 'N/A','rating':r.rating,'comment':r.comment,'date':r.created_at.strftime('%d %b %Y')} for r in place_revs]})

@app.route('/api/admin/reviews/<string:review_type>/<int:rid>', methods=['DELETE'])
@login_required
@admin_required
def admin_delete_review(review_type, rid):
    if review_type == 'guide':
        r = db.session.get(GuideReview, rid)
    else:
        r = db.session.get(PlaceReview, rid)
    if not r: return jsonify({'success':False,'message':'Review not found'}), 404
    db.session.delete(r); db.session.commit()
    log_action(f"DELETE {review_type.upper()} review #{rid}", 'review', rid)
    return jsonify({'success':True,'message':'Review deleted!'})

@app.route('/api/admin/users')
@login_required
@admin_required
def admin_users():
    search = request.args.get('search','').strip()
    q = User.query.filter(User.role.in_(['tourist','guide']))
    if search: q = q.filter(db.or_(User.name.ilike(f'%{search}%'),User.email.ilike(f'%{search}%')))
    users = q.order_by(User.created_at.desc()).all()
    tier_map = {0:'Free',1:'Student',2:'Regular'}
    return jsonify({'success':True,'users':[{
        'id':u.id,'name':u.name,'email':u.email,'phone':u.phone or 'N/A',
        'role':u.role,'tier':tier_map.get(u.subscription_tier,'Free'),'tier_num':u.subscription_tier,
        'is_blocked':u.is_blocked,'is_verified':u.is_verified,
        'has_location':bool(u.current_lat and u.current_lng),
        'lat':u.current_lat,'lng':u.current_lng,
        'last_seen': u.last_seen.strftime('%d %b %Y, %H:%M') if u.last_seen else 'Never',
        'joined':u.created_at.strftime('%d %b %Y'),
        'bookings_count':Booking.query.filter_by(user_id=u.id).count(),
        'places_count':HiddenPlace.query.filter_by(user_id=u.id).count()
    } for u in users]})

@app.route('/api/admin/users/<int:uid>/block', methods=['POST'])
@login_required
@admin_required
def admin_block_user(uid):
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    if t.role in ('admin','super_admin'):
        return jsonify({'success':False,'message':'Cannot block admin accounts'}), 403
    action = request.get_json().get('action')
    t.is_blocked = (action=='block')
    db.session.commit()
    log_action(f"{'BLOCK' if t.is_blocked else 'UNBLOCK'} user: {t.name}", 'user', uid)
    return jsonify({'success':True,'message':f'User {action}ed!'})

@app.route('/api/admin/users/<int:uid>/plan', methods=['POST'])
@login_required
@admin_required
def admin_change_plan(uid):
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    if t.role in ('admin','super_admin') and current_user.role != 'super_admin':
        return jsonify({'success':False,'message':'Cannot change admin plan'}), 403
    new_tier = int(request.get_json().get('tier',0))
    old_tier = t.subscription_tier
    t.subscription_tier = new_tier; db.session.commit()
    tier_map={0:'Free',1:'Student',2:'Regular'}
    log_action(f"PLAN: {t.name} → {tier_map[new_tier]} (was {tier_map.get(old_tier,'?')})", 'user', uid)
    return jsonify({'success':True,'message':f'Plan changed to {tier_map[new_tier]}'})

@app.route('/api/admin/users/live-locations')
@login_required
@admin_required
def admin_live_locations():
    if current_user.role == 'super_admin':
        users = User.query.filter(User.current_lat.isnot(None)).all()
    else:
        users = User.query.filter(User.current_lat.isnot(None), User.role=='tourist').all()
    return jsonify({'success':True,'locations':[{
        'id':u.id,'name':u.name,'email':u.email,'role':u.role,
        'lat':u.current_lat,'lng':u.current_lng,
        'last_seen': u.last_seen.strftime('%d %b %Y, %H:%M') if u.last_seen else 'Unknown',
        'avatar':u.profile_pic or f'https://ui-avatars.com/api/?name={u.name.replace(" ","+")}&background=E65A28&color=fff&size=60'
    } for u in users]})

@app.route('/api/admin/guides', methods=['GET','POST'])
@login_required
@admin_required
def admin_guides():
    if request.method == 'POST':
        d = request.get_json()
        langs = d.get('languages',[])
        guide = Guide(name=d['name'],phone=d['phone'],email=d['email'],
                      languages_spoken=json.dumps(langs),expert_city=d['city'],
                      years_experience=int(d.get('experience',1)),
                      price_per_day=float(d.get('price',1500)),
                      listing_tier=d.get('tier','basic'),bio=d.get('bio',''))
        db.session.add(guide); db.session.commit()
        log_action(f"ADD Guide: {guide.name} in {guide.expert_city}", 'guide', guide.id)
        return jsonify({'success':True,'message':'Guide added!'})
    guides = Guide.query.order_by(Guide.created_at.desc()).all()
    return jsonify({'success':True,'guides':[{
        'id':g.id,'name':g.name,'city':g.expert_city,'phone':g.phone,'email':g.email,
        'verified':g.verification_badge,'fee_paid':g.verification_fee_paid,
        'tier':g.listing_tier,'price':g.price_per_day,'revenue':g.total_revenue,
        'commission':g.commission_rate,'rating':g.avg_rating,'reviews':g.review_count,
        'active':g.is_active,'featured':g.is_featured,
        'has_pending_verify':g.pending_verify_request
    } for g in guides]})

@app.route('/api/admin/guides/<int:gid>/commission', methods=['POST'])
@login_required
@admin_required
def admin_set_commission(gid):
    guide = db.session.get(Guide, gid)
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    rate = float(request.get_json().get('rate', 10))
    guide.commission_rate = max(0, min(50, rate))
    db.session.commit()
    log_action(f"SET COMMISSION {guide.name}: {rate}%", 'guide', gid)
    return jsonify({'success':True,'message':f'Commission set to {rate}%'})

@app.route('/api/admin/guides/<int:gid>/feature', methods=['POST'])
@login_required
@admin_required
def admin_feature_guide(gid):
    guide = db.session.get(Guide, gid)
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    guide.is_featured = not guide.is_featured; db.session.commit()
    log_action(f"{'FEATURE' if guide.is_featured else 'UNFEATURE'} Guide: {guide.name}", 'guide', gid)
    return jsonify({'success':True,'message':f'Guide {"featured" if guide.is_featured else "unfeatured"}!'})

@app.route('/api/admin/guides/<int:gid>/toggle', methods=['POST'])
@login_required
@admin_required
def admin_toggle_guide(gid):
    guide = db.session.get(Guide, gid)
    if not guide: return jsonify({'success':False,'message':'Guide not found'}), 404
    guide.is_active = not guide.is_active; db.session.commit()
    log_action(f"{'ACTIVATE' if guide.is_active else 'DEACTIVATE'} Guide: {guide.name}", 'guide', gid)
    return jsonify({'success':True,'message':f'Guide {"activated" if guide.is_active else "deactivated"}!'})

@app.route('/api/admin/verify-requests')
@login_required
@admin_required
def admin_verify_requests():
    reqs = VerificationRequest.query.filter_by(status='pending').order_by(VerificationRequest.created_at.desc()).all()
    result = []
    for r in reqs:
        g = r.guide
        result.append({
            'id':r.id,'guide_id':g.id,'guide_name':g.name,'guide_city':g.expert_city,
            'guide_phone':g.phone,'guide_email':g.email,'payment_id':r.payment_id,
            'message':r.message,'fee_paid':g.verification_fee_paid,
            'created':r.created_at.strftime('%d %b %Y')
        })
    return jsonify({'success':True,'requests':result})

@app.route('/api/admin/verify-requests/<int:rid>/action', methods=['POST'])
@login_required
@admin_required
def admin_verify_action(rid):
    d    = request.get_json()
    action= d.get('action')  # approve/reject
    note  = d.get('note','')
    vr    = db.session.get(VerificationRequest, rid)
    if not vr: return jsonify({'success':False,'message':'Request not found'}), 404
    vr.status     = 'approved' if action == 'approve' else 'rejected'
    vr.admin_note = note
    if action == 'approve':
        guide = db.session.get(Guide, vr.guide_id)
        if guide:
            guide.verification_badge = True
            guide.listing_tier = 'pro'
    db.session.commit()
    log_action(f"{action.upper()} Verify Request #{rid} for Guide #{vr.guide_id}", 'verify', rid)
    return jsonify({'success':True,'message':f'Verification request {action}d!'})

@app.route('/api/admin/applications')
@login_required
@admin_required
def admin_applications():
    apps = GuideApplication.query.order_by(GuideApplication.created_at.desc()).all()
    return jsonify({'success':True,'applications':[{
        'id':a.id,'user_id':a.user_id,'name':a.name,'phone':a.phone,'email':a.email,
        'city':a.city,'experience':a.experience,'price':a.price_per_day,
        'languages':a.languages,'bio':a.bio,'status':a.status,
        'note':a.admin_note,'created':a.created_at.strftime('%d %b %Y'),
        'applicant_name':a.applicant.name if a.applicant else 'N/A'
    } for a in apps]})

@app.route('/api/admin/applications/<int:aid>/action', methods=['POST'])
@login_required
@admin_required
def admin_app_action(aid):
    d     = request.get_json()
    action= d.get('action')  # approve/reject
    note  = d.get('note','')
    app_obj = db.session.get(GuideApplication, aid)
    if not app_obj: return jsonify({'success':False,'message':'Application not found'}), 404
    app_obj.status     = 'approved' if action == 'approve' else 'rejected'
    app_obj.admin_note = note
    if action == 'approve':
        try: langs = json.loads(app_obj.languages)
        except: langs = [app_obj.languages]
        guide = Guide(
            user_id=app_obj.user_id, name=app_obj.name, phone=app_obj.phone,
            email=app_obj.email, languages_spoken=json.dumps(langs),
            expert_city=app_obj.city, years_experience=app_obj.experience,
            price_per_day=app_obj.price_per_day, bio=app_obj.bio,
            listing_tier='basic'
        )
        db.session.add(guide); db.session.flush()
        app_obj.guide_id = guide.id
        # Update user role to guide
        user = db.session.get(User, app_obj.user_id)
        if user: user.role = 'guide'
        db.session.commit()
        log_action(f"APPROVE Application #{aid} → Guide created: {app_obj.name}", 'application', aid)
        return jsonify({'success':True,'message':f'Application approved! Guide profile created for {app_obj.name}.'})
    db.session.commit()
    log_action(f"REJECT Application #{aid}: {app_obj.name}", 'application', aid)
    return jsonify({'success':True,'message':'Application rejected.'})

@app.route('/api/admin/bookings')
@login_required
@admin_required
def admin_bookings():
    bookings = Booking.query.order_by(Booking.created_at.desc()).limit(100).all()
    return jsonify({'success':True,'bookings':[{
        'id':b.id,'user':b.user.name if b.user else 'N/A',
        'guide':b.guide.name if b.guide else 'N/A',
        'date':b.execution_date.strftime('%d %b %Y'),'amount':b.base_price,
        'status':b.order_status,'guide_response':b.guide_response or 'pending'
    } for b in bookings]})

# ══════════════════════════════════════════════════════════
# SUPER ADMIN API
# ══════════════════════════════════════════════════════════

@app.route('/api/super-admin/logs')
@login_required
@super_admin_required
def sa_logs():
    logs = AdminLog.query.order_by(AdminLog.timestamp.desc()).limit(200).all()
    return jsonify({'success':True,'logs':[{
        'id':l.id,'admin':l.admin.name if l.admin else 'System',
        'admin_role':l.admin.role if l.admin else 'system',
        'action':l.designated_action,'target_type':l.target_type,
        'target_id':l.target_id,'timestamp':l.timestamp.strftime('%d %b %Y, %H:%M:%S')
    } for l in logs]})

@app.route('/api/super-admin/all-users')
@login_required
@super_admin_required
def sa_all_users():
    search = request.args.get('search','').strip()
    role   = request.args.get('role','all')
    q = User.query
    if search: q = q.filter(db.or_(User.name.ilike(f'%{search}%'),User.email.ilike(f'%{search}%')))
    if role != 'all': q = q.filter_by(role=role)
    users = q.order_by(User.created_at.desc()).all()
    tier_map={0:'Free',1:'Student',2:'Regular'}
    return jsonify({'success':True,'users':[{
        'id':u.id,'name':u.name,'email':u.email,'phone':u.phone or 'N/A',
        'role':u.role,'tier':tier_map.get(u.subscription_tier,'Free'),'tier_num':u.subscription_tier,
        'is_blocked':u.is_blocked,'is_verified':u.is_verified,
        'has_location':bool(u.current_lat and u.current_lng),
        'lat':u.current_lat,'lng':u.current_lng,
        'last_seen': u.last_seen.strftime('%d %b %Y, %H:%M') if u.last_seen else 'Never',
        'joined':u.created_at.strftime('%d %b %Y'),
        'google_linked':bool(u.google_id),
        'permissions': u.get_permissions()
    } for u in users]})

@app.route('/api/super-admin/users/<int:uid>/role', methods=['POST'])
@login_required
@super_admin_required
def sa_set_role(uid):
    if uid == current_user.id: return jsonify({'success':False,'message':'Cannot change your own role'}), 400
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    new_role = request.get_json().get('role')
    if new_role not in ('tourist','guide','admin','super_admin'):
        return jsonify({'success':False,'message':'Invalid role'}), 400
    old_role = t.role; t.role = new_role; db.session.commit()
    log_action(f"ROLE CHANGE: {t.name} → {new_role} (was {old_role})", 'user', uid)
    return jsonify({'success':True,'message':f'Role changed to {new_role}'})

@app.route('/api/super-admin/users/<int:uid>/block', methods=['POST'])
@login_required
@super_admin_required
def sa_block(uid):
    if uid == current_user.id: return jsonify({'success':False,'message':'Cannot block yourself'}), 400
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    action = request.get_json().get('action')
    t.is_blocked = (action=='block'); db.session.commit()
    log_action(f"{'BLOCK' if t.is_blocked else 'UNBLOCK'} {t.role}: {t.name}", 'user', uid)
    return jsonify({'success':True,'message':f'User {action}ed!'})

@app.route('/api/super-admin/users/<int:uid>/plan', methods=['POST'])
@login_required
@super_admin_required
def sa_change_plan(uid):
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    new_tier = int(request.get_json().get('tier',0))
    old_tier = t.subscription_tier; t.subscription_tier = new_tier; db.session.commit()
    tier_map={0:'Free',1:'Student',2:'Regular'}
    log_action(f"PLAN: {t.name} → {tier_map[new_tier]} (was {tier_map.get(old_tier,'?')})", 'user', uid)
    return jsonify({'success':True,'message':f'Plan changed to {tier_map[new_tier]}'})

@app.route('/api/super-admin/users/<int:uid>/permissions', methods=['POST'])
@login_required
@super_admin_required
def sa_set_permissions(uid):
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    if t.role != 'admin': return jsonify({'success':False,'message':'Only admins can have custom permissions'}), 400
    perms = request.get_json().get('permissions',[])
    t.admin_permissions = json.dumps(perms); db.session.commit()
    log_action(f"SET PERMISSIONS for {t.name}: {perms}", 'user', uid)
    return jsonify({'success':True,'message':'Permissions updated!'})

@app.route('/api/super-admin/users/<int:uid>/delete', methods=['DELETE'])
@login_required
@super_admin_required
def sa_delete_user(uid):
    if uid == current_user.id: return jsonify({'success':False,'message':'Cannot delete yourself'}), 400
    t = db.session.get(User, uid)
    if not t: return jsonify({'success':False,'message':'User not found'}), 404
    name = t.name
    db.session.delete(t); db.session.commit()
    log_action(f"DELETE USER: {name} (ID:{uid})", 'user', uid)
    return jsonify({'success':True,'message':f'User {name} deleted permanently.'})

@app.route('/api/super-admin/create-admin', methods=['POST'])
@login_required
@super_admin_required
def sa_create_admin():
    d = request.get_json()
    email = d.get('email','').strip().lower()
    if User.query.filter_by(email=email).first():
        return jsonify({'success':False,'message':'Email already registered'}), 409
    pw = d.get('password','')
    if len(pw) < 8: return jsonify({'success':False,'message':'Password must be 8+ characters'}), 400
    admin = User(
        name=d.get('name',''), email=email,
        password_hash=bcrypt.generate_password_hash(pw).decode(),
        role='admin', is_verified=True
    )
    db.session.add(admin); db.session.commit()
    log_action(f"CREATE ADMIN: {admin.name} ({email})", 'user', admin.id)
    return jsonify({'success':True,'message':f'Admin account created for {admin.name}!'})

@app.route('/api/super-admin/analytics')
@login_required
@super_admin_required
def sa_analytics():
    stats = {
        'total_users':User.query.count(),
        'tourists':User.query.filter_by(role='tourist').count(),
        'guides':User.query.filter_by(role='guide').count(),
        'admins':User.query.filter_by(role='admin').count(),
        'blocked':User.query.filter_by(is_blocked=True).count(),
        'free_users':User.query.filter_by(subscription_tier=0).count(),
        'student_subs':User.query.filter_by(subscription_tier=1).count(),
        'regular_subs':User.query.filter_by(subscription_tier=2).count(),
        'total_places':HiddenPlace.query.count(),
        'featured_places':HiddenPlace.query.filter_by(is_featured=True).count(),
        'total_guides':Guide.query.count(),
        'verified_guides':Guide.query.filter_by(verification_badge=True).count(),
        'total_bookings':Booking.query.count(),
        'confirmed_bookings':Booking.query.filter_by(order_status='confirmed').count(),
        'total_reviews':GuideReview.query.count() + PlaceReview.query.count(),
        'pending_applications':GuideApplication.query.filter_by(status='pending').count(),
    }
    stats['mrr_student'] = stats['student_subs'] * 99
    stats['mrr_regular'] = stats['regular_subs'] * 299
    stats['total_mrr']   = stats['mrr_student'] + stats['mrr_regular']
    # Guide revenue
    from sqlalchemy import func
    total_rev = db.session.query(func.sum(Guide.total_revenue)).scalar() or 0
    stats['platform_revenue'] = round(total_rev * 0.10, 2)  # 10% commission
    stats['total_guide_revenue'] = round(total_rev, 2)
    return jsonify({'success':True,'stats':stats})

@app.route('/api/super-admin/announcement', methods=['POST'])
@login_required
@super_admin_required
def sa_announcement():
    d = request.get_json()
    title   = d.get('title','').strip()
    message = d.get('message','').strip()
    if not title or not message:
        return jsonify({'success':False,'message':'Title and message required'}), 400
    ann = Announcement(title=title,message=message,created_by=current_user.id)
    db.session.add(ann); db.session.commit()
    log_action(f"ANNOUNCEMENT: {title}", 'announcement', ann.id)
    return jsonify({'success':True,'message':'Announcement sent!'})

@app.route('/api/admin/live-locations')
@login_required
@super_admin_required
def sa_live_locations():
    """Super admin sees ALL users including admins"""
    users = User.query.filter(User.current_lat.isnot(None), User.current_lng.isnot(None)).all()
    return jsonify({'success':True,'locations':[{
        'id':u.id,'name':u.name,'email':u.email,'role':u.role,
        'lat':u.current_lat,'lng':u.current_lng,
        'last_seen': u.last_seen.strftime('%d %b %Y, %H:%M') if u.last_seen else 'Unknown',
        'avatar':u.profile_pic or f'https://ui-avatars.com/api/?name={u.name.replace(" ","+")}&background=E65A28&color=fff&size=60'
    } for u in users]})

# ══════════════════════════════════════════════════════════
# STATIC FILES
# ══════════════════════════════════════════════════════════

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ══════════════════════════════════════════════════════════
# SEED & INIT
# ══════════════════════════════════════════════════════════

def seed_data():
    if Guide.query.count() == 0:
        sample = [
            Guide(name="Ramesh Choudhary",phone="9876543210",email="ramesh@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English","Rajasthani"]),
                  expert_city="Jaipur",years_experience=12,price_per_day=2500,
                  verification_badge=True,verification_fee_paid=True,listing_tier="pro",
                  bio="Born and raised in Jaipur, I know every hidden corner of the Pink City. From the story behind each window of Hawa Mahal to the best lassi shop in Bapu Bazaar — I'll show you the real Jaipur!"),
            Guide(name="Dilip Singh Rathore",phone="9765432109",email="dilip@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English","French"]),
                  expert_city="Jodhpur",years_experience=8,price_per_day=2000,
                  verification_badge=True,verification_fee_paid=True,listing_tier="pro",
                  bio="Mehrangarh Fort is my second home. I speak fluent French for our European visitors. Every story of the Blue City — from royal legends to the best Mirchi Bada spots!"),
            Guide(name="Sunita Meena",phone="9654321098",email="sunita@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English","Mewari"]),
                  expert_city="Udaipur",years_experience=6,price_per_day=1800,
                  verification_badge=True,verification_fee_paid=True,listing_tier="pro",
                  bio="Udaipur is my city of lakes. I will take you beyond the tourist path — secret viewpoints, authentic restaurants, and the real stories of the Mewar dynasty."),
            Guide(name="Mangilal Vyas",phone="9543210987",email="mangilal@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English","Thari"]),
                  expert_city="Jaisalmer",years_experience=15,price_per_day=3000,
                  verification_badge=True,verification_fee_paid=True,listing_tier="pro",
                  is_featured=True,
                  bio="I am a desert son! Born near Sam Sand Dunes, I know the Thar Desert like my backyard. Best camel safari routes, star gazing spots, and the most authentic desert camp — guaranteed!"),
            Guide(name="Kamal Sharma",phone="9432109876",email="kamal@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English"]),
                  expert_city="Pushkar",years_experience=5,price_per_day=1500,
                  verification_badge=False,verification_fee_paid=False,listing_tier="basic",
                  bio="Pushkar is a spiritual journey and I am your guide. Every ghat, every temple, the Brahma Temple rituals — I will help you experience the holy city authentically."),
            Guide(name="Vikram Hada",phone="9321098765",email="vikram@rajyatra.in",
                  languages_spoken=json.dumps(["Hindi","English","German"]),
                  expert_city="Chittorgarh",years_experience=10,price_per_day=2200,
                  verification_badge=True,verification_fee_paid=True,listing_tier="pro",
                  bio="Chittorgarh is the soul of Rajput valor. I speak German and bring the epic stories of Rani Padmavati and Maharana Pratap to life for international visitors."),
        ]
        for g in sample: db.session.add(g)
        db.session.commit()

    if not User.query.filter_by(email='admin@rajyatra.in').first():
        sa = User(name="Super Admin",email="admin@rajyatra.in",
                  password_hash=bcrypt.generate_password_hash("Admin@123456").decode(),
                  role='super_admin',subscription_tier=2,is_verified=True)
        db.session.add(sa); db.session.commit()
        print("✅ Super Admin: admin@rajyatra.in / Admin@123456")

    if not User.query.filter_by(email='mod@rajyatra.in').first():
        mod = User(name="Admin Moderator",email="mod@rajyatra.in",
                   password_hash=bcrypt.generate_password_hash("Mod@123456").decode(),
                   role='admin',subscription_tier=2,is_verified=True)
        db.session.add(mod); db.session.commit()
        print("✅ Admin: mod@rajyatra.in / Mod@123456")

if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    with app.app_context():
        db.create_all()
        seed_data()
    app.run(debug=True, port=5000)
