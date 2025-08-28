from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import timedelta
import uuid

app = Flask(__name__)

# Session configuration
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  
app.config['SESSION_COOKIE_SECURE'] = False    
app.secret_key = 'your-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect('lost_found.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        type TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        image_filename TEXT,
        created_by INTEGER,
        claimed_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (created_by) REFERENCES users (id),
        FOREIGN KEY (claimed_by) REFERENCES users (id)
    )''')
    # Default admin
    admin_hash = generate_password_hash('admin123')
    c.execute('''INSERT OR IGNORE INTO users (username, email, password_hash, role)
                 VALUES (?, ?, ?, ?)''', ('admin', 'admin@lostfound.com', admin_hash, 'moderator'))
    # Demo user
    user_hash = generate_password_hash('user123')
    c.execute('''INSERT OR IGNORE INTO users (username, email, password_hash)
                 VALUES (?, ?, ?)''', ('user', 'user@lostfound.com', user_hash))
    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect('lost_found.db')
    conn.row_factory = sqlite3.Row
    return conn

app.permanent_session_lifetime = timedelta(minutes=30)

#  Routes 

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    if session.get('role') == 'moderator':
        return render_template('moderator_dashboard.html')
    return render_template('user_dashboard.html')

@app.route('/submit')
def submit_item_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('submit_item.html')

@app.route('/browse')
def browse_items():
    return render_template('browse_items.html')

#  Auth APIs 

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username, email, password = data.get('username'), data.get('email'), data.get('password')
    if not username or not email or not password:
        return jsonify({'success': False, 'message': 'All fields are required'}), 400
    password_hash = generate_password_hash(password)
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
                     (username, email, password_hash))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Registration successful'})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': 'Username or email exists'}), 400

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username, password = data.get('username'), data.get('password')
    if not username or not password:
        return jsonify({'success': False, 'message': 'Username and password required'}), 400
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    if user and check_password_hash(user['password_hash'], password):
        session.permanent = True
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['role'] = user['role']
        return jsonify({'success': True, 'message': 'Login successful'})
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/user-status')
def user_status():
    if 'user_id' in session:
        return jsonify({'is_authenticated': True, 'username': session['username'], 'role': session['role']})
    return jsonify({'is_authenticated': False}), 401

#  Item APIs 

@app.route('/api/item', methods=['POST'])
def submit_item():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    title, description, item_type = request.form.get('title'), request.form.get('description'), request.form.get('type')
    if not title or not description or not item_type:
        return jsonify({'success': False, 'message': 'All fields required'}), 400
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file.filename != '' and allowed_file(file.filename):
            filename = str(uuid.uuid4()) + '.' + file.filename.rsplit('.', 1)[1].lower()
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_filename = filename
    conn = get_db_connection()
    conn.execute('INSERT INTO items (title, description, type, image_filename, created_by) VALUES (?, ?, ?, ?, ?)',
                 (title, description, item_type, image_filename, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Item submitted successfully'})

@app.route('/api/my-items')
def get_my_items():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    conn = get_db_connection()
    items = conn.execute('SELECT * FROM items WHERE created_by = ? ORDER BY created_at DESC',
                         (session['user_id'],)).fetchall()
    conn.close()
    return jsonify([dict(item) for item in items])

@app.route('/api/items')
def get_items():
    conn = get_db_connection()
    items = conn.execute('SELECT i.*, u.username as created_by_name FROM items i LEFT JOIN users u ON i.created_by = u.id WHERE i.status = "approved" ORDER BY i.created_at DESC').fetchall()
    conn.close()
    return jsonify([dict(item) for item in items])

#  Moderator APIs 

@app.route('/api/items/pending')
def get_pending_items():
    if 'user_id' not in session or session.get('role') != 'moderator':
        return jsonify({"error": "Unauthorized"}), 403
    conn = get_db_connection()
    items = conn.execute('SELECT i.id, i.title, i.description, i.type, i.status, i.image_filename, u.username as created_by_name, i.created_at FROM items i LEFT JOIN users u ON i.created_by = u.id WHERE i.status="pending" ORDER BY i.created_at DESC').fetchall()
    conn.close()
    return jsonify([dict(item) for item in items])

#  Approve / Reject (Corrected Method) -


@app.route('/api/item/<int:item_id>/approve', methods=['POST'])
def approve_item(item_id):
    if 'user_id' not in session or session.get('role') != 'moderator':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    conn = get_db_connection()
    conn.execute('UPDATE items SET status="approved" WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/item/<int:item_id>/reject', methods=['POST'])
def reject_item(item_id):
    if 'user_id' not in session or session.get('role') != 'moderator':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    conn = get_db_connection()
    conn.execute('UPDATE items SET status="rejected" WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/item/<int:item_id>/claim', methods=['POST'])
def claim_item(item_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    conn = get_db_connection()
    conn.execute('UPDATE items SET claimed_by=?, status="claimed" WHERE id=?', (session['user_id'], item_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

#  Run 

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
