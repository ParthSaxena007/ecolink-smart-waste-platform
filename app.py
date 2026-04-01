from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, send_from_directory)
from functools import wraps
import csv
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from ai_classifier import (classify_image, compute_ai_buyer_match,
                            normalize_category, confidence_label,
                            confidence_css_class, allowed_image_file)

app = Flask(__name__)
app.secret_key = 'ecolink_secret_key_2025_xyz'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024   # 16 MB upload limit

# ── File paths ─────────────────────────────────────────────────────────────────
WASTE_CSV  = 'waste_data.csv'
BUYER_CSV  = 'buyer_data.csv'
USERS_CSV  = 'users.csv'

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ── CSV Headers ────────────────────────────────────────────────────────────────
# NOTE: Extended with image_filename, predicted_category, confidence_score
WASTE_HEADERS = [
    'id', 'business_name', 'waste_type', 'quantity', 'location',
    'contact', 'timestamp', 'image_filename', 'predicted_category',
    'confidence_score',
]
BUYER_HEADERS = [
    'id', 'buyer_name', 'accepted_waste_type', 'capacity',
    'location', 'contact', 'timestamp',
]
USER_HEADERS = [
    'id', 'name', 'email', 'password_hash', 'role', 'timestamp',
]


# ── CSV helpers ────────────────────────────────────────────────────────────────

def init_csv(filepath, headers):
    if not os.path.exists(filepath):
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()


def read_csv(filepath, headers):
    init_csv(filepath, headers)
    rows = []
    with open(filepath, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def write_csv(filepath, headers, row_data):
    init_csv(filepath, headers)
    rows = read_csv(filepath, headers)
    new_id = len(rows) + 1
    row_data['id'] = new_id
    row_data['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M')
    with open(filepath, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writerow(row_data)
    return new_id


def migrate_waste_csv():
    """
    Ensure waste_data.csv has all columns in WASTE_HEADERS.
    Adds missing columns (image_filename, predicted_category, confidence_score)
    with empty strings for old rows so nothing breaks.
    """
    if not os.path.exists(WASTE_CSV):
        init_csv(WASTE_CSV, WASTE_HEADERS)
        return

    with open(WASTE_CSV, 'r', newline='', encoding='utf-8') as f:
        existing_headers = next(csv.reader(f), [])

    missing = [h for h in WASTE_HEADERS if h not in existing_headers]
    if not missing:
        return  # already up-to-date

    # Re-read all rows, pad missing columns, rewrite entire file
    rows = []
    with open(WASTE_CSV, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            for col in missing:
                row[col] = ''
            rows.append(row)

    with open(WASTE_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=WASTE_HEADERS)
        writer.writeheader()
        writer.writerows(rows)


# ── Image upload helper ────────────────────────────────────────────────────────

def save_uploaded_image(file_storage) -> str | None:
    """
    Validate and save an uploaded image.
    Returns the secure filename on success, or None if no valid file.
    """
    if not file_storage or file_storage.filename == '':
        return None
    if not allowed_image_file(file_storage.filename):
        return None

    filename = secure_filename(file_storage.filename)
    # Prefix with timestamp to avoid name collisions
    ts = datetime.now().strftime('%Y%m%d_%H%M%S_')
    filename = ts + filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file_storage.save(filepath)
    return filename


# ── Auth helpers ───────────────────────────────────────────────────────────────

def get_user_by_email(email):
    for user in read_csv(USERS_CSV, USER_HEADERS):
        if user['email'].lower() == email.lower():
            return user
    return None


def seed_admin():
    """Create a default admin account on first run."""
    users = read_csv(USERS_CSV, USER_HEADERS)
    if not any(u['role'] == 'admin' for u in users):
        write_csv(USERS_CSV, USER_HEADERS, {
            'name': 'Admin',
            'email': 'admin@ecolink.com',
            'password_hash': generate_password_hash('admin123'),
            'role': 'admin',
        })


def login_required(*roles):
    """Decorator – if roles provided, only those roles pass; empty = any logged-in user."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to continue.', 'warning')
                return redirect(url_for('login'))
            if roles and session.get('role') not in roles:
                flash('You do not have permission to view that page.', 'error')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated
    return decorator


# ── Auth routes ────────────────────────────────────────────────────────────────

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    error = None
    if request.method == 'POST':
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        user = get_user_by_email(email)

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['name']    = user['name']
            session['email']   = user['email']
            session['role']    = user['role']

            role = user['role']
            if role == 'admin':
                return redirect(url_for('dashboard'))
            elif role == 'producer':
                return redirect(url_for('producer'))
            else:
                return redirect(url_for('buyer'))
        else:
            error = 'Invalid email or password. Please try again.'

    return render_template('login.html', error=error)


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if 'user_id' in session:
        return redirect(url_for('index'))

    error = None
    if request.method == 'POST':
        name     = request.form.get('name', '').strip()
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        confirm  = request.form.get('confirm_password', '').strip()
        role     = request.form.get('role', '').strip()

        if not all([name, email, password, confirm, role]):
            error = 'All fields are required.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters.'
        elif role not in ('buyer', 'producer'):
            error = 'Please select a valid role.'
        elif get_user_by_email(email):
            error = 'An account with this email already exists.'
        else:
            write_csv(USERS_CSV, USER_HEADERS, {
                'name': name,
                'email': email,
                'password_hash': generate_password_hash(password),
                'role': role,
            })
            user = get_user_by_email(email)
            session['user_id'] = user['id']
            session['name']    = user['name']
            session['email']   = user['email']
            session['role']    = user['role']
            flash(f'Welcome to EcoLink, {name}! 🌿', 'success')
            return redirect(url_for('producer' if role == 'producer' else 'buyer'))

    return render_template('signup.html', error=error)


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ── Core pages ─────────────────────────────────────────────────────────────────

@app.route('/')
@login_required()
def index():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    total_waste_kg = sum(float(w['quantity']) for w in wastes if w.get('quantity'))
    co2_saved = total_waste_kg * 2
    return render_template('index.html',
                           total_waste=len(wastes),
                           total_buyers=len(buyers),
                           total_waste_kg=round(total_waste_kg, 1),
                           co2_saved=round(co2_saved, 1))


@app.route('/producer', methods=['GET', 'POST'])
@login_required('producer', 'admin')
def producer():
    ai_result        = None
    suggested_buyers = []
    success          = False

    if request.method == 'POST':
        business_name = request.form.get('business_name', '').strip()
        waste_type    = request.form.get('waste_type', '').strip()
        quantity      = request.form.get('quantity', '').strip()
        location      = request.form.get('location', '').strip()
        contact       = request.form.get('contact', '').strip()

        # ── Handle image upload ────────────────────────────────────────────────
        image_file     = request.files.get('waste_image')
        image_filename = save_uploaded_image(image_file)

        predicted_category = ''
        confidence_score   = ''

        if image_filename:
            image_path = os.path.join(UPLOAD_FOLDER, image_filename)
            result     = classify_image(image_path, declared_type=waste_type)

            predicted_category = result['category']
            confidence_score   = result['confidence']

            # ── Build AI result for template ──────────────────────────────────
            ai_result = {
                'category':       predicted_category,
                'confidence':     confidence_score,
                'conf_label':     confidence_label(confidence_score),
                'conf_class':     confidence_css_class(confidence_score),
                'all_scores':     result['all_scores'],
                'declared_match': result['declared_match'],
                'image_url':      url_for('static',
                                          filename=f'uploads/{image_filename}'),
            }

            # ── Find suggested buyers ─────────────────────────────────────────
            buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
            waste_entry_temp = {
                'predicted_category': predicted_category,
                'confidence_score':   confidence_score,
                'location':           location,
                'quantity':           quantity,
            }
            scored_buyers = []
            for b in buyers:
                s = compute_ai_buyer_match(waste_entry_temp, b)
                if s > 0:
                    scored_buyers.append({**b, 'match_score': s})
            scored_buyers.sort(key=lambda x: x['match_score'], reverse=True)
            suggested_buyers = scored_buyers[:3]

        # ── Write to CSV ───────────────────────────────────────────────────────
        data = {
            'business_name':     business_name,
            'waste_type':        waste_type,
            'quantity':          quantity,
            'location':          location,
            'contact':           contact,
            'image_filename':    image_filename or '',
            'predicted_category': predicted_category,
            'confidence_score':  confidence_score,
        }
        write_csv(WASTE_CSV, WASTE_HEADERS, data)
        success = True

    return render_template('producer.html',
                           success=success,
                           ai_result=ai_result,
                           suggested_buyers=suggested_buyers)


@app.route('/buyer', methods=['GET', 'POST'])
@login_required('buyer', 'admin')
def buyer():
    success = False
    if request.method == 'POST':
        data = {
            'buyer_name':          request.form.get('buyer_name', '').strip(),
            'accepted_waste_type': request.form.get('accepted_waste_type', '').strip(),
            'capacity':            request.form.get('capacity', '').strip(),
            'location':            request.form.get('location', '').strip(),
            'contact':             request.form.get('contact', '').strip(),
        }
        write_csv(BUYER_CSV, BUYER_HEADERS, data)
        success = True
    return render_template('buyer.html', success=success)


@app.route('/match')
@login_required('admin')
def match():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    matches = []

    for waste in wastes:
        best_buyer = None
        best_score = 0
        for b in buyers:
            # Use AI score if available, else fallback to legacy score
            if waste.get('predicted_category'):
                score = compute_ai_buyer_match(waste, b)
            else:
                score = compute_match_score(waste, b) or 0
            if score > best_score:
                best_score = score
                best_buyer = b

        try:
            qty = float(waste['quantity'])
        except Exception:
            qty = 0

        matches.append({
            'waste':      waste,
            'best_buyer': best_buyer,
            'score':      best_score,
            'revenue':    round(qty * 5, 2),
            'co2':        round(qty * 2, 2),
            'matched':    best_buyer is not None,
        })

    return render_template('match.html', matches=matches)


@app.route('/dashboard')
@login_required('admin')
def dashboard():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)

    total_waste_kg = sum(float(w['quantity']) for w in wastes if w.get('quantity'))
    co2_saved = total_waste_kg * 2
    revenue   = total_waste_kg * 5

    # ── AI Stats ───────────────────────────────────────────────────────────────
    ai_entries = [w for w in wastes if w.get('predicted_category')]
    avg_conf   = 0
    top_cat    = '—'

    if ai_entries:
        confs = []
        for w in ai_entries:
            try:
                confs.append(float(w['confidence_score']))
            except (ValueError, TypeError):
                pass
        avg_conf = round(sum(confs) / len(confs), 1) if confs else 0

        cat_counts = {}
        for w in ai_entries:
            c = w['predicted_category']
            cat_counts[c] = cat_counts.get(c, 0) + 1
        top_cat = max(cat_counts, key=cat_counts.get) if cat_counts else '—'

    ai_stats = {
        'total_verified': len(ai_entries),
        'avg_conf':       avg_conf,
        'top_category':   top_cat,
    }

    return render_template('dashboard.html',
                           wastes=wastes,
                           buyers=buyers,
                           total_waste_kg=round(total_waste_kg, 1),
                           co2_saved=round(co2_saved, 1),
                           revenue=round(revenue, 1),
                           ai_stats=ai_stats)


@app.route('/admin/contacts')
@login_required('admin')
def admin_contacts():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    return render_template('admin_contact.html', wastes=wastes, buyers=buyers)


# ── Serve uploaded images ──────────────────────────────────────────────────────

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


# ── Utilities ──────────────────────────────────────────────────────────────────

def compute_match_score(waste, buyer):
    """Legacy matching (used when no AI prediction available)."""
    w_type = normalize_category(waste.get('waste_type', ''))
    b_type = normalize_category(buyer.get('accepted_waste_type', ''))
    if w_type.lower() != b_type.lower():
        return None
    score = 50
    try:
        score += 30 if float(buyer['capacity']) >= float(waste['quantity']) else 10
    except Exception:
        score += 10
    score += 20 if waste.get('location', '').strip().lower() == buyer.get('location', '').strip().lower() else 5
    return score


# ── Jinja2 template filters ────────────────────────────────────────────────────

@app.template_filter('conf_class')
def conf_class_filter(score):
    try:
        return confidence_css_class(int(score))
    except Exception:
        return 'low'


@app.template_filter('conf_label')
def conf_label_filter(score):
    try:
        return confidence_label(int(score))
    except Exception:
        return 'Unknown'


# ── Startup ────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    migrate_waste_csv()          # extend existing CSV if needed
    init_csv(BUYER_CSV, BUYER_HEADERS)
    init_csv(USERS_CSV, USER_HEADERS)
    seed_admin()
    app.run(debug=True)
