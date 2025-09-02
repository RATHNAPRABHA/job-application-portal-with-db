from flask import Flask, render_template, request, redirect, url_for, flash, g # Import 'g'
import sqlite3
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "supersecretkey" # Needed for flash messages

# Define the path to your SQLite database
app.config['DATABASE'] = 'database.db'

# Folder to save uploaded resumes
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 # max 16 MB upload

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt'}

def allowed_file(filename):
    """
    Checks if the uploaded file's extension is allowed.
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db():
    """
    Establishes a database connection or returns the existing one.
    The connection is stored on Flask's 'g' object, ensuring it's per-request.
    """
    if 'db' not in g:
        g.db = sqlite3.connect(
            app.config['DATABASE'],
           # detect_types=sqlite3.PARSE_DATES  # ✅ Corrected here
        )
        g.db.row_factory = sqlite3.Row
    return g.db



def close_db(e=None):
    """
    Closes the database connection at the end of the request.
    This function is registered with app.teardown_appcontext.
    """
    db = g.pop('db', None) # Safely get and remove db from g

    if db is not None:
        db.close()

# Register the close_db function to be called when the app context tears down
app.teardown_appcontext(close_db)

# Initialize DB
def init_db():
    """
    Initializes the database schema if the tables do not exist.
    This should be called once when the application starts.
    """
    with app.app_context(): # Ensure we are in an application context to use get_db()
        db = get_db()
        c = db.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT,
                phone TEXT,
                education TEXT,
                experience TEXT,
                job_id INTEGER,
                resume_filename TEXT
            )
        ''')
        db.commit() # Commit changes to the database

@app.route('/')
def home():
    """Renders the home page."""
    return render_template('index.html')

@app.route('/jobs')
def jobs():
    """
    Renders the jobs listing page with a hardcoded list of job openings.
    In a real application, this data would come from a database.
    """
    job_list = [
        {"id": 1, "title": "Web Developer"},
        {"id": 2, "title": "Data Analyst"},
        {"id": 3, "title": "UI/UX Designer"},
        {"id": 4, "title": "Project Manager"},
        {"id": 5, "title": "System Administrator"},
        {"id": 6, "title": "Marketing Specialist"},
        {"id": 7, "title": "Content Writer"},
        {"id": 8, "title": "Mobile App Developer"},
        {"id": 9, "title": "Cybersecurity Analyst"},
        {"id": 10, "title": "DevOps Engineer"}
    ]
    return render_template('jobs.html', jobs=job_list)

@app.route('/apply/<int:job_id>', methods=['GET', 'POST'])
def apply(job_id):
    """
    Handles job application submission.
    On GET, displays the application form. On POST, processes the form data,
    saves the resume, and stores application details in the database.
    """
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        phone = request.form.get('phone').strip()
        education = request.form.get('education').strip()
        experience = request.form.get('experience').strip()
        resume = request.files.get('resume')

        # Validate required fields
        if not all([name, email, phone, education, experience, resume]):
            flash('All fields are required, including resume file.', 'error')
            return redirect(request.url)

        # Validate email format (simple check)
        if not "@" in email or not "." in email:
            flash('Invalid email format.', 'error')
            return redirect(request.url)

        # Validate resume file type
        if not allowed_file(resume.filename):
            flash('Invalid file type. Allowed types: pdf, doc, docx, txt', 'error')
            return redirect(request.url)

        filename = secure_filename(resume.filename)
        try:
            resume.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        except Exception as e:
            flash(f'Error saving resume file: {e}', 'error')
            app.logger.error(f"Error saving resume: {e}") # Log the actual error
            return redirect(request.url)

        db = get_db() # Get the database connection
        c = db.cursor()
        c.execute('''
            INSERT INTO applications 
            (name, email, phone, education, experience, job_id, resume_filename) 
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (name, email, phone, education, experience, job_id, filename))
        db.commit() # Commit changes to the database

        flash('Application submitted successfully!', 'success')
        return redirect(url_for('apply', job_id=job_id))

    # For GET requests, render the application form
    return render_template('apply.html', job_id=job_id)

@app.route('/admin')
def admin():
    """
    Displays all submitted applications in an admin panel.
    """
    db = get_db() # Get the database connection
    c = db.cursor()
    c.execute("SELECT * FROM applications")
    # Fetch all rows. Since row_factory is set to sqlite3.Row,
    # you can access columns by name (e.g., app['name']) in Jinja2.
    applications = c.fetchall()
    return render_template('admin.html', applications=applications)

# Route to serve uploaded resume files securely (instead of directly from static)
@app.route('/resumes/<filename>')
def uploaded_file(filename):
    """
    Serves uploaded resume files securely.
    In a real app, you'd add authentication/authorization here.
    """
    # Prevent directory traversal attacks
    return redirect(url_for('static', filename='uploads/' + secure_filename(filename)))


if __name__ == '__main__':
    # Initialize the database when the app starts
    init_db()
    app.run(debug=True) # Run Flask app in debug mode
