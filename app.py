from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, Response, abort
from flask_pymongo import PyMongo
from flask_bcrypt import Bcrypt
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mail import Mail, Message
from bson.objectid import ObjectId
from itsdangerous import URLSafeTimedSerializer
from datetime import datetime
from werkzeug.middleware.proxy_fix import ProxyFix
import certifi
import cloudinary
import cloudinary.uploader
import gridfs
import os
import re
import validators
import time
import requests

load_env = os.getenv

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

ca = certifi.where()

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

# Security settings
SECRET_KEY = load_env('SECRET_KEY')
if not SECRET_KEY:
    raise RuntimeError('SECRET_KEY environment variable is required')

secure_cookies = load_env('SESSION_COOKIE_SECURE', 'False').lower() in ['true', '1', 'yes']
remember_secure = load_env('REMEMBER_COOKIE_SECURE', 'False').lower() in ['true', '1', 'yes']
if load_env('FLASK_ENV', 'development').lower() != 'production':
    secure_cookies = False
    remember_secure = False

app.config.update(
    SECRET_KEY=SECRET_KEY,
    MONGO_URI=load_env('MONGO_URI', ''),
    MAIL_SERVER=load_env('MAIL_SERVER', 'smtp.gmail.com'),
    MAIL_PORT=int(load_env('MAIL_PORT', 587)),
    MAIL_USE_TLS=load_env('MAIL_USE_TLS', 'True').lower() in ['true', '1', 'yes'],
    MAIL_USE_SSL=load_env('MAIL_USE_SSL', 'False').lower() in ['true', '1', 'yes'],
    MAIL_USERNAME=load_env('MAIL_USERNAME'),
    MAIL_PASSWORD=load_env('MAIL_PASSWORD'),
    SESSION_COOKIE_SECURE=secure_cookies,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE=load_env('SESSION_COOKIE_SAMESITE', 'Lax'),
    REMEMBER_COOKIE_SECURE=remember_secure,
    WTF_CSRF_ENABLED=True,
    MAX_CONTENT_LENGTH=200 * 1024 * 1024,
    PREFERRED_URL_SCHEME='https',
)

if not app.config['MONGO_URI']:
    raise RuntimeError('MONGO_URI environment variable is required')

if not app.config['MAIL_USERNAME'] or not app.config['MAIL_PASSWORD']:
    raise RuntimeError('MAIL_USERNAME and MAIL_PASSWORD environment variables are required')

mongo = PyMongo(app, tlsCAFile=ca)
mail = Mail(app)
bcrypt = Bcrypt(app)
csrf = CSRFProtect(app)
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=['200 per day', '50 per hour']
)
limiter.init_app(app)

cloudinary.config(
    cloud_name=load_env('CLOUD_NAME'),
    api_key=load_env('API_KEY'),
    api_secret=load_env('API_SECRET'),
    secure=True
)

serializer = URLSafeTimedSerializer(app.secret_key)
ALLOWED_ROLES = {'admin', 'counselor', 'user'}


@app.after_request
def set_security_headers(response):
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'no-referrer-when-downgrade'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src *; script-src * 'unsafe-inline' 'unsafe-eval'; style-src * 'unsafe-inline'; img-src * data:; frame-ancestors *"
    return response


def validate_user_input(email, password):
    if not email or not password:
        return False, 'Email and password are required.'
    if not validators.email(email):
        return False, 'Invalid email format.'
    if len(password) < 10:
        return False, 'Password must be at least 10 characters.'
    return True, None


def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    try:
        return mongo.db.users.find_one({'_id': ObjectId(user_id)})
    except Exception:
        return None


def require_role(role):
    def decorator():
        if session.get('role') != role:
            flash('Unauthorized access.', 'danger')
            return redirect(url_for('login'))
    return decorator


@app.route('/', methods=['GET'])
@limiter.limit('20 per minute')
def index():
    user = get_current_user()
    return render_template('index.html', user=user)


@app.route('/login', methods=['GET', 'POST'])
@limiter.limit('10 per minute')
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password_candidate = request.form.get('password', '')

        valid, msg = validate_user_input(email, password_candidate)
        if not valid:
            flash(msg, 'danger')
            return render_template('login.html')

        user = mongo.db.users.find_one({'email': email})
        if user and bcrypt.check_password_hash(user.get('password', ''), password_candidate):
            session.clear()
            session['user_id'] = str(user['_id'])
            session['role'] = user.get('role', 'user')
            session.permanent = True

            flash(f"Welcome {user.get('first_name', '')}!", 'success')
            if session['role'] == 'admin':
                return redirect(url_for('admin_videos'))
            elif session['role'] == 'counselor':
                return redirect(url_for('counselor_dashboard') if 'counselor_dashboard' in app.view_functions else 'consent')
            else:
                return redirect(url_for('consent'))

        flash('Invalid email or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))


@app.route('/submit', methods=['POST'])
@limiter.limit('5 per minute')
def submit():
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    role = request.form.get('role', 'user')

    if role not in ALLOWED_ROLES:
        role = 'user'

    if not first_name or not email or not password:
        flash('Required fields (Name, Email, Password) are missing.', 'danger')
        return redirect(url_for('index'))

    valid, msg = validate_user_input(email, password)
    if not valid:
        flash(msg, 'danger')
        return redirect(url_for('index'))

    if mongo.db.users.find_one({'email': email}):
        flash('Account already exists with this email. Please login.', 'warning')
        return redirect(url_for('login'))

    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

    user_data = {
        'first_name': first_name,
        'last_name': last_name,
        'full_name': f"{first_name} {last_name}",
        'email': email,
        'role': role,
        'password': hashed_password,
        'consented': False,
        'created_at': datetime.utcnow()
    }

    mongo.db.users.insert_one(user_data)
    flash('Registration successful! Please login to continue.', 'success')
    return redirect(url_for('login'))


@app.route('/consent', methods=['GET'])
def consent():
    user = get_current_user()
    if not user:
        flash('Please login to access the consent page.', 'warning')
        return redirect(url_for('login'))
    return render_template('consent.html', user=user)


@app.route('/forgot-password', methods=['GET', 'POST'])
@limiter.limit('5 per minute')
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        if not email or not validators.email(email):
            flash('Please enter a valid email address.', 'danger')
            return redirect(url_for('forgot_password'))

        user = mongo.db.users.find_one({'email': email})
        if user:
            token = serializer.dumps(email, salt='password-reset-salt')
            reset_url = url_for('reset_password_with_token', token=token, _external=True)

            try:
                msg = Message(
                    subject='MindSpace - Password Reset Link',
                    sender=app.config['MAIL_USERNAME'],
                    recipients=[email]
                )
                msg.body = f"""Hi {user.get('first_name', 'User')},\n\nTo reset your MindSpace password, please click on the link below:\n{reset_url}\n\nThis link will expire in 30 minutes. If you did not request this, please ignore this email.\n\nRegards,\nMindSpace Team"""
                mail.send(msg)
                flash('Success! A password reset link has been sent.', 'success')
                return redirect(url_for('forgot_password'))
            except Exception as e:
                app.logger.error('MAIL ERROR: %s', e)
                flash('System error while sending email. Please try again later.', 'danger')
                return redirect(url_for('forgot_password'))

        flash('If this email is registered, a reset link has been sent.', 'success')
    return render_template('forgot.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
@limiter.limit('5 per minute')
def reset_password_with_token(token):
    try:
        email = serializer.loads(token, salt='password-reset-salt', max_age=1800)
    except Exception:
        flash('The reset link is invalid or has expired.', 'danger')
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not new_password or new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('reset_password.html', token=token)

        valid, msg = validate_user_input(email, new_password)
        if not valid:
            flash(msg, 'danger')
            return render_template('reset_password.html', token=token)

        hashed_pw = bcrypt.generate_password_hash(new_password).decode('utf-8')
        result = mongo.db.users.update_one({'email': email}, {'$set': {'password': hashed_pw}})

        if result.modified_count:
            session.clear()
            flash('Success! Your password has been reset. Please login.', 'success')
            return redirect(url_for('login'))
        flash('No changes made.', 'warning')

    return render_template('reset_password.html', token=token)


@app.route('/agree', methods=['POST'])
@limiter.limit('10 per minute')
def agree():
    user = get_current_user()
    if not user:
        flash('Session expired. Please login again.', 'warning')
        return redirect(url_for('login'))

    if not request.form.get('consent_check'):
        flash('You must agree to the consent to continue.', 'warning')
        return redirect(url_for('consent'))

    mongo.db.users.update_one({'_id': ObjectId(user['_id'])}, {'$set': {'consented': True, 'consent_at': datetime.utcnow()}})
    flash('Consent recorded successfully!', 'success')
    return redirect(url_for('next_page'))


@app.route('/next')
def next_page():
    user = get_current_user()
    if not user:
        flash('Session expired.', 'warning')
        return redirect(url_for('index'))
    return render_template('next.html')

@app.route('/audio-letters')
def audio_letters_page():
    user = get_current_user()
    if not user:
        flash('Please login to access the audio task.', 'warning')
        return redirect(url_for('login'))
    return render_template('audio_letters.html', user=user)

@app.route('/audio-scenario')
def audio_scenario_page():
    user = get_current_user()
    if not user:
        flash('Please login to access the scenario task.', 'warning')
        return redirect(url_for('login'))

    scenario = {
        'id': 'scenario_1',
        'title': 'Lost in a New City',
        'text': 'You are in an unfamiliar city and have lost your phone and wallet. Describe how you would handle the situation and what steps you would take next.'
    }

    return render_template('audio_scenario.html', user=user, scenario=scenario)


@app.route('/upload-audio-scenario', methods=['POST'])
@limiter.limit('10 per minute')
def upload_audio_scenario():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Session expired'}), 403

    audio_file = request.files.get('audio')
    if not audio_file:
        return jsonify({'error': 'No audio received'}), 400

    if not audio_file.mimetype.startswith('audio/'):
        return jsonify({'error': 'Unsupported audio format.'}), 400

    try:
        user_name = re.sub(r'\W+', '_', user.get('full_name', 'user'))
        ts = int(time.time())

        audio_file.seek(0)
        cloud_result = cloudinary.uploader.upload(
            audio_file,
            resource_type='video',
            folder='mindspace/audio_scenario',
            public_id=f'scenario_{user_name}_{ts}',
            format='wav',
            unique_filename=False,
            use_filename=True
        )

        cloud_url = cloud_result['secure_url']

        audio_file.seek(0)
        fs_scenario = gridfs.GridFS(mongo.db, collection='audio_scenario')
        fid = fs_scenario.put(
            audio_file.read(),
            filename=f'{user_name}_scenario_{ts}.wav',
            content_type='audio/wav',
            metadata={'user_id': str(user['_id']), 'uploaded_at': datetime.utcnow()}
        )

        mongo.db.users.update_one({ '_id': ObjectId(user['_id']) }, {'$set': {
            'audio_scenario_id': str(fid),
            'audio_scenario_cloud_url': cloud_url,
            'audio_scenario_at': datetime.utcnow()
        }})

        return jsonify({'ok': True, 'file_id': str(fid)})
    except Exception as e:
        app.logger.error('AUDIO SCENARIO ERROR: %s', e)
        return jsonify({'error': 'Internal Server Error'}), 500


@app.route('/thankyou')
def thankyou():
    user = get_current_user()
    if not user:
        flash('Please login to continue.', 'warning')
        return redirect(url_for('login'))
    return render_template('thankyou.html', user=user)


def require_auth():
    if not get_current_user():
        abort(401)


@app.route('/upload-video', methods=['POST'])
@limiter.limit('10 per minute')
def upload_video():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Session expired'}), 403

    video_file = request.files.get('video')
    if not video_file:
        return jsonify({'error': 'No video received'}), 400

    if video_file.mimetype not in ['video/mp4', 'video/webm', 'video/quicktime']:
        return jsonify({'error': 'Unsupported video format.'}), 400

    try:
        user_name = re.sub(r'\W+', '_', user.get('full_name', 'user'))
        ts = int(time.time())

        video_file.seek(0)
        cloud_result = cloudinary.uploader.upload(
            video_file,
            resource_type='video',
            folder='mindspace/videos',
            public_id=f'video_{user_name}_{ts}',
            format='mp4',
            unique_filename=False,
            use_filename=True
        )

        cloud_url = cloud_result['secure_url']

        video_file.seek(0)
        fs = gridfs.GridFS(mongo.db)
        file_id = fs.put(
            video_file.read(),
            filename=f'{user_name}_video_{ts}.mp4',
            content_type='video/mp4',
            metadata={'user_id': str(user['_id']), 'uploaded_at': datetime.utcnow()}
        )

        mongo.db.users.update_one({ '_id': ObjectId(user['_id']) }, {'$set': {
            'video_file_id': str(file_id),
            'video_cloud_url': cloud_url,
            'video_uploaded_at': datetime.utcnow()
        }})

        return jsonify({'ok': True, 'file_id': str(file_id), 'url': cloud_url})
    except Exception as e:
        app.logger.error('VIDEO UPLOAD ERROR: %s', str(e))
        return jsonify({'error': 'Internal Server Error'}), 500


@app.route('/upload-audio-letters', methods=['POST'])
@limiter.limit('10 per minute')
def upload_audio_letters():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Session expired'}), 403

    audio_file = request.files.get('audio')
    if not audio_file:
        return jsonify({'error': 'No audio received'}), 400

    if not audio_file.mimetype.startswith('audio/'):
        return jsonify({'error': 'Unsupported audio format.'}), 400

    try:
        user_name = re.sub(r'\W+', '_', user.get('full_name', 'user'))
        ts = int(time.time())

        audio_file.seek(0)
        cloud_result = cloudinary.uploader.upload(
            audio_file,
            resource_type='video',
            folder='mindspace/audio_letters',
            public_id=f'letters_{user_name}_{ts}',
            format='wav',
            unique_filename=False,
            use_filename=True
        )

        cloud_url = cloud_result['secure_url']

        audio_file.seek(0)
        fs_letters = gridfs.GridFS(mongo.db, collection='audio_letters')
        fid = fs_letters.put(
            audio_file.read(),
            filename=f'{user_name}_letters_{ts}.wav',
            content_type='audio/wav',
            metadata={'user_id': str(user['_id']), 'uploaded_at': datetime.utcnow()}
        )

        mongo.db.users.update_one({ '_id': ObjectId(user['_id']) }, {'$set': {
            'audio_letters_id': str(fid),
            'audio_letters_cloud_url': cloud_url,
            'audio_letters_at': datetime.utcnow()
        }})

        return jsonify({'ok': True, 'file_id': str(fid)})
    except Exception as e:
        app.logger.error('AUDIO LETTERS ERROR: %s', e)
        return jsonify({'error': 'Internal Server Error'}), 500


def ensure_file_access(gridfs_obj, file_id):
    file_obj = gridfs_obj.get(ObjectId(file_id))
    if session.get('role') == 'admin':
        return file_obj
    owner_id = file_obj.metadata.get('user_id') if getattr(file_obj, 'metadata', None) else None
    if owner_id != session.get('user_id'):
        abort(403)
    return file_obj


@app.route('/audio-letters/<file_id>')
def stream_audio_letters(file_id):
    try:
        fs = gridfs.GridFS(mongo.db, collection='audio_letters')
        out = ensure_file_access(fs, file_id)
        return Response(out.read(), mimetype='audio/wav')
    except Exception:
        return 'Audio not found', 404


@app.route('/audio-scenario/<file_id>')
def stream_audio_scenario(file_id):
    try:
        fs = gridfs.GridFS(mongo.db, collection='audio_scenario')
        out = ensure_file_access(fs, file_id)
        return Response(out.read(), mimetype='audio/wav')
    except Exception:
        return 'Audio not found', 404


@app.route('/video/<file_id>')
def stream_video(file_id):
    try:
        fs = gridfs.GridFS(mongo.db)
        grid_out = ensure_file_access(fs, file_id)
        return Response(grid_out.read(), mimetype=grid_out.content_type or 'video/webm', headers={'Content-Disposition': 'inline'})
    except Exception:
        return 'Video not found', 404


@app.route('/admin/videos')
@limiter.limit('20 per minute')
def admin_videos():
    if session.get('role') != 'admin':
        flash('Admin access required!', 'danger')
        return redirect(url_for('login'))
    try:
        files = list(mongo.db['fs.files'].find().sort('uploadDate', -1))
        for f in files:
            user = None
            uid = (f.get('metadata', {}) or {}).get('user_id') or f.get('user_id')
            if uid:
                try:
                    user = mongo.db.users.find_one({'_id': ObjectId(uid)})
                except Exception:
                    user = None
            if not user and f.get('user_id'):
                try:
                    user = mongo.db.users.find_one({'_id': ObjectId(f['user_id'])})
                except Exception:
                    user = None
            f['user_info'] = user
        return render_template('admin_videos.html', files=files)
    except Exception as e:
        app.logger.error('ADMIN VIDEO ERROR: %s', str(e))
        flash('Error fetching videos.', 'danger')
        return redirect(url_for('index'))


@app.route('/admin/videos/delete/<file_id>', methods=['POST'])
@limiter.limit('10 per minute')
def delete_video(file_id):
    if session.get('role') != 'admin':
        flash('Unauthorized!', 'danger')
        return redirect(url_for('login'))
    try:
        fs = gridfs.GridFS(mongo.db)
        fs.delete(ObjectId(file_id))
        mongo.db.users.update_one({'video_file_id': file_id}, {'$unset': {'video_file_id': '', 'video_uploaded_at': ''}})
        flash('Video deleted.', 'info')
    except Exception as e:
        flash(f'Error deleting video: {str(e)}', 'danger')
    return redirect(url_for('admin_videos'))


@app.route('/admin/recordings')
@limiter.limit('20 per minute')
def admin_recordings():
    if session.get('role') != 'admin':
        flash('Admin access required!', 'danger')
        return redirect(url_for('login'))

    letters_files = list(mongo.db['audio_letters.files'].find().sort('uploadDate', -1))
    scenario_files = list(mongo.db['audio_scenario.files'].find().sort('uploadDate', -1))

    def attach_user(files):
        for f in files:
            uid = (f.get('metadata', {}) or {}).get('user_id') or f.get('user_id')
            try:
                f['user_info'] = mongo.db.users.find_one({'_id': ObjectId(uid)}) if uid else None
            except Exception:
                f['user_info'] = None

    attach_user(letters_files)
    attach_user(scenario_files)
    return render_template('admin_recordings.html', letters_files=letters_files, scenario_files=scenario_files)


@app.route('/admin/recordings/delete-letters/<file_id>', methods=['POST'])
@limiter.limit('10 per minute')
def delete_audio_letters(file_id):
    if session.get('role') != 'admin':
        flash('Unauthorized!', 'danger')
        return redirect(url_for('login'))
    try:
        fs = gridfs.GridFS(mongo.db, collection='audio_letters')
        fs.delete(ObjectId(file_id))
        flash('Audio letter deleted.', 'info')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('admin_recordings'))


@app.route('/admin/recordings/delete-scenario/<file_id>', methods=['POST'])
@limiter.limit('10 per minute')
def delete_audio_scenario(file_id):
    if session.get('role') != 'admin':
        flash('Unauthorized!', 'danger')
        return redirect(url_for('login'))
    try:
        fs = gridfs.GridFS(mongo.db, collection='audio_scenario')
        fs.delete(ObjectId(file_id))
        flash('Scenario audio deleted.', 'info')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('admin_recordings'))


@app.route('/admin/delete-record/<user_id>', methods=['POST'])
@limiter.limit('10 per minute')
def delete_full_record(user_id):
    if session.get('role') != 'admin':
        flash('Unauthorized!', 'danger')
        return redirect(url_for('login'))
    user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('users'))

    try:
        if user.get('video_file_id'):
            gridfs.GridFS(mongo.db).delete(ObjectId(user['video_file_id']))

        if user.get('audio_letters_id'):
            gridfs.GridFS(mongo.db, collection='audio_letters').delete(ObjectId(user['audio_letters_id']))

        if user.get('audio_scenario_id'):
            gridfs.GridFS(mongo.db, collection='audio_scenario').delete(ObjectId(user['audio_scenario_id']))

        mongo.db.users.delete_one({'_id': ObjectId(user_id)})
        flash(f"Full record for {user.get('full_name')} deleted.", 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')

    return redirect(url_for('users'))


@app.route('/users')
@limiter.limit('20 per minute')
def users():
    if session.get('role') != 'admin':
        flash('Unauthorized!', 'danger')
        return redirect(url_for('login'))
    all_users = list(mongo.db.users.find().sort('created_at', -1))
    return render_template('users.html', users=all_users)


@app.route('/ask-ai', methods=['POST'])
@limiter.limit('20 per minute')
def ask_ai():
    api_key = load_env('GROQ_API_KEY')
    if not api_key:
        app.logger.error('GROQ_API_KEY not set')
        return jsonify({'reply': 'AI backend not configured.'}), 500

    user_data = request.get_json(silent=True)
    if not user_data or not isinstance(user_data, dict):
        return jsonify({'reply': 'Invalid payload.'}), 400

    user_message = user_data.get('message', '').strip()
    if not user_message:
        return jsonify({'reply': 'Please type something...'}), 400

    url = 'https://api.groq.com/openai/v1/chat/completions'
    headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
    payload = {
        'model': 'llama-3.3-70b-versatile',
        'messages': [
            {'role': 'system', 'content': "You are 'MindSpace AI'. Reply in the user's language (Marathi/Hindi/English)."},
            {'role': 'user', 'content': user_message}
        ],
        'temperature': 0.7
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        ai_reply = response.json().get('choices', [{}])[0].get('message', {}).get('content', '')
        return jsonify({'reply': ai_reply or 'AI responded with empty content.'})
    except Exception as e:
        app.logger.error('AI Error: %s', str(e))
        return jsonify({'reply': 'AI is busy, try later.'}), 500


@app.route('/setup-demo-url')
@limiter.limit('2 per minute')
def setup_demo_url():
    demo_url = 'https://res.cloudinary.com/dnkggly6e/video/upload/v1774413029/06Sep_Dipawali_Mam_nyzp3j.wav'
    mongo.db.settings.update_one({'type': 'demo_config'}, {'$set': {'letters_demo_url': demo_url}}, upsert=True)
    return '✅ Demo URL successfully saved to MongoDB!'


@app.route('/get-demo-audio')
def get_demo_audio():
    config = mongo.db.settings.find_one({'type': 'demo_config'})
    if config and 'letters_demo_url' in config:
        return jsonify({'audio_url': config['letters_demo_url']})
    return jsonify({'audio_url': '/static/audio/demo_letters.mp3'})


@app.route('/staff-onboard-portal-secure-99', methods=['GET'])
def staff_register_page():
    return render_template('staff_register.html')


@app.route('/api/register-staff', methods=['POST'])
@limiter.limit('5 per minute')
def api_register_staff():
    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({'ok': False, 'error': 'Invalid payload'}), 400

    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    role = data.get('role', 'user')

    if role not in ALLOWED_ROLES or role == 'user':
        return jsonify({'ok': False, 'error': 'Invalid role'}), 400

    valid, msg = validate_user_input(email, password)
    if not valid:
        return jsonify({'ok': False, 'error': msg}), 400

    if mongo.db.users.find_one({'email': email}):
        return jsonify({'ok': False, 'error': 'Email already registered!'}), 400

    hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
    staff_data = {
        'first_name': data.get('name', '').strip(),
        'full_name': data.get('name', '').strip(),
        'email': email,
        'password': hashed_pw,
        'role': role,
        'created_at': datetime.utcnow(),
        'consented': True
    }

    mongo.db.users.insert_one(staff_data)
    return jsonify({'ok': True, 'message': 'Staff account created successfully!'})


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0')
