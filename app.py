import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename # Import for secure filenames
import os

from analysis import analyze_long_jump_video

# --- App Configuration ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'a-super-secret-key-that-is-long-and-random'
app.config['DATABASE'] = 'database.db'

app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'uploads')

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    with app.open_resource('schema.sql', mode='r') as f:
        db.cursor().executescript(f.read())
    db.commit()
    print("Initialized the database.")

if not os.path.exists(app.config['DATABASE']):
    with app.app_context():
        init_db()


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        error = None
        user = db.execute('SELECT * FROM user WHERE username = ?', (username,)).fetchone()
        if user is None:
            error = 'Incorrect username.'
        elif not check_password_hash(user['password'], password):
            error = 'Incorrect password.'
        if error is None:
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        return render_template('login.html', error=error)
    return render_template('login.html')

@app.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        error = None
        if not username:
            error = 'Username is required.'
        elif not password:
            error = 'Password is required.'
        if error is None:
            try:
                db.execute("INSERT INTO user (username, password) VALUES (?, ?)", (username, generate_password_hash(password)))
                db.commit()
            except db.IntegrityError:
                error = f"User {username} is already registered."
            else:
                return redirect(url_for("login"))
        return render_template('login.html', register_error=error)
    return redirect(url_for('login'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    username = session.get('username')
    return render_template('dashboard.html', username=username)


@app.route('/assessment', methods=('GET', 'POST'))
def assessment():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        if 'jump_video' not in request.files:
            return render_template('assessment.html', error='No file part selected.')
        
        file = request.files['jump_video']
        event_type = request.form['event_type']
        
        if file.filename == '':
            return render_template('assessment.html', error='No file selected.')
            
        if file:
            filename = secure_filename(file.filename)
            video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(video_path)

        
            jump_distance = analyze_long_jump_video(video_path)
            
            
            os.remove(video_path)
            
            
            results = {
                "Jump Distance": f"{jump_distance:.2f} meters"
            }
            return render_template('assessment.html', results=results, event=event_type)

    return render_template('assessment.html')


@app.route('/trainer', methods=('GET', 'POST'))
def ptrainer():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    ai_response = None
    if request.method == 'POST':
        user_query = request.form['user_query']
        if "nutrition" in user_query.lower():
            ai_response = "Great question! For peak performance, focus on complex carbs like oats and whole grains before training, and lean proteins like chicken or tofu with vegetables for recovery."
        elif "high jump" in user_query.lower():
            ai_response = "To improve your high jump, work on plyometric exercises like box jumps and depth jumps to increase your explosive power. Also, ensure your approach run is consistent."
        else:
            ai_response = "I'm here to help! Ask me anything about training, nutrition, or technique for your athletic goals."
    return render_template('ptrainer.html', ai_response=ai_response)

if __name__ == '__main__':
    app.run(debug=True)