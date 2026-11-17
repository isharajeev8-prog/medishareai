import os
import pickle
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'medishare_ai_super_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
db = SQLAlchemy(app)

# ================= LOAD TRAINED AI MODEL (.pkl) =================
ai_model = None
ai_df = None
if os.path.exists('medical_device_recommendation_dataset.pkl'):
    with open('medical_device_recommendation_dataset.pkl', 'rb') as f:
        ai_model, ai_df = pickle.load(f)

# ================= DATABASE MODELS =================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='patient') # 'patient', 'donor', 'admin'

class Equipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    listing_type = db.Column(db.String(20), nullable=False) # 'Rent' or 'Donate'
    price_per_day = db.Column(db.Float, default=0.0)
    condition = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_file = db.Column(db.String(200), default='default_med.jpg')
    status = db.Column(db.String(20), default='Pending') # 'Pending', 'Approved', 'Booked'
    donor_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'))
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    booking_type = db.Column(db.String(20))
    days = db.Column(db.Integer, default=7)
    booked_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)
    return_status = db.Column(db.String(20), default='Active') # 'Active', 'Returned', 'Overdue'

    equipment = db.relationship('Equipment', backref='bookings')
    patient = db.relationship('User', backref='bookings')

# ================= ROUTES =================
@app.route('/', methods=['GET', 'POST'])
def home():
    prediction_data = None
    matched_items = []
    query_text = ""

    if request.method == 'POST':
        query_text = request.form.get('symptom_query', '').strip()
        if query_text and ai_model is not None and ai_df is not None:
            predicted_equip = ai_model.predict([query_text])[0]
            row = ai_df[ai_df['Recommended_Medical_Equipment'] == predicted_equip].iloc[0]
            prediction_data = {
                'equipment': predicted_equip,
                'indications': row.get('Indications', 'General medical care'),
                'how_to_use': row.get('How_To_Use', 'Follow doctor instructions'),
                'contraindications': row.get('Contraindications', 'Consult a physician before use')
            }
            matched_items = Equipment.query.filter(
                Equipment.status == 'Approved',
                Equipment.name.ilike(f"%{predicted_equip}%")
            ).all()
        elif query_text:
            flash('Please place ai_model.pkl inside the project folder first.', 'error')

    featured = Equipment.query.filter_by(status='Approved').limit(6).all()
    return render_template('index.html', featured=featured, prediction=prediction_data, matched_items=matched_items, query=query_text)

@app.route('/patient')
def patient_dashboard():
    if 'user_id' not in session:
        flash('Please login to access Patient Dashboard.', 'error')
        return redirect(url_for('login'))
    
    available_items = Equipment.query.filter_by(status='Approved').all()
    my_bookings = Booking.query.filter_by(patient_id=session['user_id']).all()
    
    # Check Overdue Status (Module 6)
    now = datetime.utcnow()
    for b in my_bookings:
        if b.return_status == 'Active' and b.due_date and now > b.due_date:
            b.return_status = 'Overdue'
    db.session.commit()

    return render_template('patient.html', items=available_items, bookings=my_bookings)

@app.route('/book/<int:item_id>', methods=['POST'])
def book_item(item_id):
    if 'user_id' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    item = Equipment.query.get_or_404(item_id)
    days = int(request.form.get('days', 7))
    item.status = 'Booked'
    
    due = datetime.utcnow() + timedelta(days=days)
    new_booking = Booking(
        equipment_id=item.id,
        patient_id=session['user_id'],
        booking_type=item.listing_type,
        days=days,
        due_date=due
    )
    db.session.add(new_booking)
    db.session.commit()
    flash(f'Successfully booked {item.name}! Return due date: {due.strftime("%Y-%m-%d")}', 'success')
    return redirect(url_for('patient_dashboard'))

@app.route('/donor', methods=['GET', 'POST'])
def donor_dashboard():
    if 'user_id' not in session:
        flash('Please login to access Donor Dashboard.', 'error')
        return redirect(url_for('login'))

    if request.method == 'POST':
        file = request.files.get('image')
        filename = 'default_med.jpg'
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        new_equip = Equipment(
            name=request.form['name'],
            category=request.form['category'],
            listing_type=request.form['listing_type'],
            price_per_day=float(request.form.get('price') or 0),
            condition=request.form['condition'],
            description=request.form['description'],
            image_file=filename,
            donor_id=session['user_id'],
            status='Pending'
        )
        db.session.add(new_equip)
        db.session.commit()
        flash('Equipment uploaded! Sent to Admin for verification.', 'success')
        return redirect(url_for('donor_dashboard'))

    my_donations = Equipment.query.filter_by(donor_id=session['user_id']).all()
    return render_template('donor.html', donations=my_donations)

@app.route('/admin')
def admin_dashboard():
    if session.get('role') != 'admin':
        flash('Admin credentials required.', 'error')
        return redirect(url_for('login'))

    pending = Equipment.query.filter_by(status='Pending').all()
    all_equip = Equipment.query.all()
    bookings = Booking.query.all()
    return render_template('admin.html', pending=pending, all_equip=all_equip, bookings=bookings)

@app.route('/admin/approve/<int:item_id>')
def approve_item(item_id):
    if session.get('role') == 'admin':
        item = Equipment.query.get_or_404(item_id)
        item.status = 'Approved'
        db.session.commit()
        flash(f'{item.name} is now LIVE!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/alert/<int:booking_id>')
def send_overdue_alert(booking_id):
    if session.get('role') == 'admin':
        b = Booking.query.get_or_404(booking_id)
        b.return_status = 'Overdue'
        db.session.commit()
        flash(f'Overdue Return Alert sent to {b.patient.name} ({b.patient.email})!', 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        action = request.form.get('action')
        email = request.form.get('email')
        password = request.form.get('password')

        if action == 'register':
            if User.query.filter_by(email=email).first():
                flash('Email already registered!', 'error')
            else:
                user = User(
                    name=request.form.get('name'),
                    email=email,
                    password=generate_password_hash(password),
                    role=request.form.get('role', 'patient')
                )
                db.session.add(user)
                db.session.commit()
                flash('Account created! Please sign in.', 'success')
        else:
            user = User.query.filter_by(email=email).first()
            if user and check_password_hash(user.password, password):
                session['user_id'] = user.id
                session['user_name'] = user.name
                session['role'] = user.role
                flash(f'Welcome, {user.name}!', 'success')
                if user.role == 'admin':
                    return redirect(url_for('admin_dashboard'))
                elif user.role == 'donor':
                    return redirect(url_for('donor_dashboard'))
                return redirect(url_for('patient_dashboard'))
            else:
                flash('Invalid email or password.', 'error')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.', 'success')
    return redirect(url_for('home'))

def seed_data():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(email='admin@medishare.ai').first():
            admin = User(
                name='Dr. Admin',
                email='admin@medishare.ai',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin)
            db.session.add_all([
                Equipment(
                    name='Glucometer Blood Sugar Monitor',
                    category='Monitoring',
                    listing_type='Donate',
                    price_per_day=0,
                    condition='Brand New',
                    description='Complete kit with test strips for Type 2 Diabetes monitoring.',
                    status='Approved'
                ),
                Equipment(
                    name='Manual Folding Wheelchair',
                    category='Mobility',
                    listing_type='Rent',
                    price_per_day=10,
                    condition='Sanitized & Tested',
                    description='Heavy-duty wheelchair for spinal cord injury and fracture recovery.',
                    status='Approved'
                ),
                Equipment(
                    name='Portable Nebulizer Machine',
                    category='Respiratory',
                    listing_type='Donate',
                    price_per_day=0,
                    condition='Like New',
                    description='Ultrasonic nebulizer for asthma and breathing relief.',
                    status='Approved'
                )
            ])
            db.session.commit()

if __name__ == '__main__':
    seed_data()
    app.run(debug=True)