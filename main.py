from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///health_ink.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ==================== Database Models ====================

class User(UserMixin, db.Model):
    """User model for patients and hospital staff"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    user_type = db.Column(db.String(20), nullable=False)  # 'patient' or 'hospital'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    health_records = db.relationship('HealthRecord', backref='patient', lazy=True)
    hospital = db.relationship('Hospital', backref='staff', uselist=False, lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Hospital(db.Model):
    """Hospital model with specializations"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    website = db.Column(db.String(200))
    description = db.Column(db.Text)
    staff_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    specializations = db.relationship('Specialization', backref='hospital', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Hospital {self.name}>'


class Specialization(db.Model):
    """Medical specializations offered by hospitals"""
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False)
    specialty = db.Column(db.String(100), nullable=False)  # e.g., 'Cardiology', 'Orthopedics'
    description = db.Column(db.Text)
    
    def __repr__(self):
        return f'<{self.specialty}>'


class HealthRecord(db.Model):
    """Patient health records"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    record_type = db.Column(db.String(50), nullable=False)  # e.g., 'Diagnosis', 'Prescription', 'Lab Test'
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    date_recorded = db.Column(db.DateTime, default=datetime.utcnow)
    hospital_name = db.Column(db.String(150))  # Hospital where the record was created
    doctor_notes = db.Column(db.Text)
    
    def __repr__(self):
        return f'<HealthRecord {self.title}>'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ==================== Routes ====================

@app.route('/')
def index():
    """Home page"""
    hospital_count = Hospital.query.count()
    patient_count = User.query.filter_by(user_type='patient').count()
    return render_template('index.html', hospital_count=hospital_count, patient_count=patient_count)


@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register'))
        
        user = User(username=username, email=email, user_type=user_type)
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f'Welcome, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard"""
    if current_user.user_type == 'patient':
        health_records = HealthRecord.query.filter_by(user_id=current_user.id).all()
        return render_template('patient_dashboard.html', records=health_records)
    else:
        hospital = current_user.hospital
        return render_template('hospital_dashboard.html', hospital=hospital)


# ==================== Patient Routes ====================

@app.route('/health-records/add', methods=['GET', 'POST'])
@login_required
def add_health_record():
    """Add a new health record"""
    if current_user.user_type != 'patient':
        flash('Only patients can add health records', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        record = HealthRecord(
            user_id=current_user.id,
            record_type=request.form.get('record_type'),
            title=request.form.get('title'),
            description=request.form.get('description'),
            hospital_name=request.form.get('hospital_name'),
            doctor_notes=request.form.get('doctor_notes')
        )
        
        db.session.add(record)
        db.session.commit()
        
        flash('Health record added successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('add_health_record.html')


@app.route('/health-records/<int:record_id>/view')
@login_required
def view_health_record(record_id):
    """View a specific health record"""
    record = HealthRecord.query.get_or_404(record_id)
    
    if record.user_id != current_user.id and current_user.user_type != 'hospital':
        flash('You do not have permission to view this record', 'danger')
        return redirect(url_for('dashboard'))
    
    return render_template('view_health_record.html', record=record)


# ==================== Hospital Routes ====================

@app.route('/hospitals')
def hospitals():
    """View all hospitals"""
    hospitals_list = Hospital.query.all()
    return render_template('hospitals.html', hospitals=hospitals_list)


@app.route('/hospital/<int:hospital_id>')
def hospital_detail(hospital_id):
    """View hospital details"""
    hospital = Hospital.query.get_or_404(hospital_id)
    specializations = Specialization.query.filter_by(hospital_id=hospital_id).all()
    return render_template('hospital_detail.html', hospital=hospital, specializations=specializations)


@app.route('/hospital/register', methods=['GET', 'POST'])
@login_required
def register_hospital():
    """Register a hospital (for hospital staff)"""
    if current_user.user_type != 'hospital':
        flash('Only hospital staff can register hospitals', 'danger')
        return redirect(url_for('dashboard'))
    
    if current_user.hospital:
        flash('You already have a registered hospital', 'info')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        hospital = Hospital(
            name=request.form.get('name'),
            location=request.form.get('location'),
            phone=request.form.get('phone'),
            email=request.form.get('email'),
            website=request.form.get('website'),
            description=request.form.get('description'),
            staff_id=current_user.id
        )
        
        db.session.add(hospital)
        db.session.commit()
        
        flash('Hospital registered successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('register_hospital.html')


@app.route('/hospital/<int:hospital_id>/specialization/add', methods=['GET', 'POST'])
@login_required
def add_specialization(hospital_id):
    """Add specialization to a hospital"""
    hospital = Hospital.query.get_or_404(hospital_id)
    
    if hospital.staff_id != current_user.id:
        flash('You do not have permission to modify this hospital', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        specialization = Specialization(
            hospital_id=hospital_id,
            specialty=request.form.get('specialty'),
            description=request.form.get('description')
        )
        
        db.session.add(specialization)
        db.session.commit()
        
        flash('Specialization added successfully!', 'success')
        return redirect(url_for('hospital_detail', hospital_id=hospital_id))
    
    return render_template('add_specialization.html', hospital=hospital)


@app.route('/hospital/search', methods=['GET'])
def search_hospital():
    """Search hospitals by name, location, or specialty"""
    query = request.args.get('q', '')
    
    if query:
        hospitals_list = Hospital.query.filter(
            db.or_(
                Hospital.name.ilike(f'%{query}%'),
                Hospital.location.ilike(f'%{query}%')
            )
        ).all()
        
        # Also search by specialty
        specialization_matches = Specialization.query.filter(
            Specialization.specialty.ilike(f'%{query}%')
        ).all()
        
        hospital_ids = {spec.hospital_id for spec in specialization_matches}
        specialty_hospitals = Hospital.query.filter(Hospital.id.in_(hospital_ids)).all() if hospital_ids else []
        
        hospitals_list = list(set(hospitals_list + specialty_hospitals))
    else:
        hospitals_list = []
    
    return render_template('search_hospital.html', hospitals=hospitals_list, query=query)


# ==================== Error Handlers ====================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(e):
    db.session.rollback()
    return render_template('500.html'), 500


# ==================== Database Initialization ====================

def init_db():
    """Initialize the database"""
    with app.app_context():
        db.create_all()
        print("Database initialized successfully!")


if __name__ == '__main__':
    # Initialize database on first run
    if not os.path.exists('health_ink.db'):
        init_db()
    
    app.run(debug=True, host='0.0.0.0', port=5000)
