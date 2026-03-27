from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, Response
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
import certifi # पहिली ओळ
from bson.objectid import ObjectId
from dotenv import load_dotenv
import gridfs
import google.generativeai as genai
import os
import time # Sarvat var import madhe add kar
from datetime import datetime
import requests # हे फाईलच्या सर्वात वर 'import' मध्ये असल्याची खात्री करा
# API URL नीट काम करतेय का हे चेक करण्यासाठी
from flask_mail import Mail, Message
import random
from itsdangerous import URLSafeTimedSerializer



ca = certifi.where()

import cloudinary
import cloudinary.uploader
import os

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")

# MongoDB configuration
app.config["MONGO_URI"] = os.getenv(
    "MONGO_URI", "mongodb+srv://mindspace:Mindspace2002@cluster0.h3tnstr.mongodb.net/mindspace?retryWrites=true&w=majority"
)

mongo = PyMongo(app, tlsCAFile=ca)
# 3. Flask-Mail Configuration (Mailtrap)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = 'vaibhavbawaskar995@gmail.com' # तुझा स्वतःचा Gmail
app.config['MAIL_PASSWORD'] = 'mdhc fmjg momu xnbd'    # तुमचा 16-अंकी App Password
mail = Mail(app)
print("Mongo URI:", app.config["MONGO_URI"])
print("Database Name:", mongo.db.name)


# --- Cloudinary Config ---
cloudinary.config(
    cloud_name=os.getenv("CLOUD_NAME"),
    api_key=os.getenv("API_KEY"),
    api_secret=os.getenv("API_SECRET"),
    secure=True
)

@app.route("/upload_audio", methods=["POST"])
def upload_audio():
    file = request.files["audio"]

    result = cloudinary.uploader.upload(
        file,
        resource_type="video"
    )

    audio_url = result["secure_url"]

    mongo.db.audio.insert_one({
        "audio_url": audio_url
    })

    return "Uploaded Successfully"



@app.route("/", methods=["GET"])
def index():
    user_id = session.get("user_id")
    # डेटाबेसमधून युजरचे नाव मिळवा
    user = mongo.db.users.find_one({"_id": ObjectId(user_id)}) if user_id else None
    user_name = user.get("first_name", "User") if user else "Guest"
    return render_template("index.html")
# --- LOGIN ROUTE ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', "").strip().lower()
        password_candidate = request.form.get('password', "")
        selected_role = request.form.get('role') # फॉर्ममधून युजरने निवडलेला रोल

        user = mongo.db.users.find_one({"email": email})

        if user and check_password_hash(user.get('password', ""), password_candidate):
            db_role = user.get("role", "user")

            # सुरक्षा चेक: निवडलेला रोल आणि DB रोल मॅच होतो का?
            if db_role != selected_role:
                flash(f"Unauthorized: You are not registered as a {selected_role}.", "danger")
                return render_template('login.html')

            # सर्व बरोबर असल्यास सेशन सेट करा
            session["user_id"] = str(user["_id"])
            session["role"] = db_role

            flash(f"Welcome {user.get('first_name')}!", "success")

            # योग्य डॅशबोर्डवर रिडायरेक्ट करा
            if db_role == "admin":
                return redirect(url_for("admin_videos"))
            elif db_role == "counselor":
                return redirect(url_for("counselor_dashboard"))
            else:
                return redirect(url_for("consent"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template('login.html')
@app.route("/submit", methods=["POST"])
def submit():
    # जुने fields
    first_name = request.form.get("first_name", "").strip()
    last_name  = request.form.get("last_name", "").strip()
    email      = request.form.get("email", "").strip().lower()
    phone      = request.form.get("phone", "").strip()
    dob        = request.form.get("dob", "").strip()
    gender     = request.form.get("gender", "").strip()
    password   = request.form.get("password")
    role       = request.form.get("role", "user")

    # नवीन fields (तुमच्या UI डिझाइननुसार)
    address    = request.form.get("address", "").strip()
    pincode    = request.form.get("pincode", "").strip()
    state      = request.form.get("state", "").strip()
    district   = request.form.get("district", "").strip()
    age        = request.form.get("age", "").strip()
    job        = request.form.get("job", "").strip()
    company    = request.form.get("company", "").strip()

    # Marital Status आणि Family Members (Checkboxes)
    marital_status = request.form.get("marital_status", "married")
    family_members = request.form.getlist("family") # ही एक list मिळेल जसे ['father', 'mother']

    # 1. Basic Validation
    if not first_name or not email or not password:
        flash("Required fields (Name, Email, Password) are missing.", "danger")
        return redirect(url_for("index"))

    # 2. User Check
    existing_user = mongo.db.users.find_one({"email": email})
    if existing_user:
        flash("Account already created with this email. Please login.", "warning")
        return redirect(url_for("login"))

    # 3. Password Hash
    hashed_password = generate_password_hash(password)

    # 4. Data Dictionary (सर्व नवीन माहितीसह)
    user_data = {
        "first_name" : first_name,
        "last_name"  : last_name,
        "full_name"  : f"{first_name} {last_name}",
        "email"      : email,
        "phone"      : phone,
        "address"    : address,
        "pincode"    : pincode,
        "state"      : state,
        "district"   : district,
        "age"        : age,
        "dob"        : dob,
        "gender"     : gender,
        "marital_status": marital_status,
        "family_members": family_members,
        "job"        : job,
        "company"    : company,
        "role"       : role,
        "password"   : hashed_password,
        "consented"  : False,
        "created_at" : datetime.utcnow()
    }

    # Database मध्ये insert करणे
    mongo.db.users.insert_one(user_data)

    flash("Registration successful! Please login to continue.", "success")
    return redirect(url_for("login"))
# ── Consent screen ────────────────────────────────────────
@app.route("/consent", methods=["GET"])
def consent():
    # १. लॉगिन असलेल्या युजरचा ID सेशनमधून मिळवा
    user_id = session.get("user_id")

    # २. जर युजर लॉगिन नसेल, तर त्याला लॉगिन पेजवर पाठवा
    if not user_id:
        flash("Please login to access the consent page.", "warning")
        return redirect(url_for("login"))

    # ३. डेटाबेसमधून त्या युजरची पूर्ण माहिती मिळवा
    user = mongo.db.users.find_one({"_id": ObjectId(user_id)})

    # ४. जर युजर डेटाबेसमध्ये सापडला नाही (Session करप्ट असल्यास)
    if not user:
        session.clear()
        flash("User not found. Please register again.", "danger")
        return redirect(url_for("index"))

    # ५. युजरची माहिती 'consent.html' ला पाठवा
    return render_template("consent.html", user=user)

from itsdangerous import URLSafeTimedSerializer

# १. Serializer सेट करा (सुरुवातीला app.secret_key च्या खाली ठेवा)
s = URLSafeTimedSerializer(app.secret_key)

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        # फॉर्ममधून ईमेल मिळवा
        email = request.form.get('email', "").strip().lower()

        if not email:
            flash("Please enter your email address.", "danger")
            return redirect(url_for('forgot_password'))

        # डेटाबेसमध्ये युजर तपासा
        user = mongo.db.users.find_one({"email": email})

        if user:
            # २. सुरक्षित टोकन तयार करा (३० मिनिटांसाठी)
            token = s.dumps(email, salt='password-reset-salt')

            # ३. पूर्ण रिसेट लिंक तयार करा
            reset_url = url_for('reset_password_with_token', token=token, _external=True)

            try:
                # ४. ईमेल कॉन्फिगरेशन
                msg = Message(
                    subject="MindSpace - Password Reset Link",
                    sender=app.config['MAIL_USERNAME'],
                    recipients=[email]
                )
                msg.body = f"""Hi {user.get('first_name', 'User')},

To reset your MindSpace password, please click on the link below:
{reset_url}

This link will expire in 30 minutes. If you did not request this, please ignore this email.

Regards,
MindSpace Team"""

                mail.send(msg)

                # यशाचा मेसेज (हा तुझ्या HTML मधील हिरव्या बॉक्समध्ये दिसेल)
                flash("Success! A password reset link has been sent to your email.", "success")
                return redirect(url_for('forgot_password'))

            except Exception as e:
                print(f"MAIL ERROR: {str(e)}")
                flash("System error while sending email. Please try again later.", "danger")
                return redirect(url_for('forgot_password'))
        else:
            # सुरक्षेसाठी: ईमेल सापडला नाही तरी मेसेज नीट द्या
            flash("No account found with this email address.", "danger")
            return redirect(url_for('forgot_password'))

    return render_template('forgot.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password_with_token(token):
    try:
        # टोकन तपासा (३० मिनिटांची वैधता)
        email = s.loads(token, salt='password-reset-salt', max_age=1800)
    except Exception as e:
        flash("The reset link is invalid or has expired. Please request a new one.", "danger")
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        # १. पासवर्ड मॅच होतात का ते तपासणे
        if not new_password or new_password != confirm_password:
            flash("Passwords do not match! Please try again.", "danger")
            return render_template('reset_password.html', token=token)

        try:
            # २. पासवर्ड हॅश करणे
            hashed_pw = generate_password_hash(new_password)

            # ३. डेटाबेस अपडेट करणे
            result = mongo.db.users.update_one(
                {"email": email},
                {"$set": {"password": hashed_pw}}
            )

            if result.modified_count > 0:
                # ✅ रिसेट झाल्यावर लॉगिन पेजवर मेसेज पाठवणे
                flash("Success! Your password has been reset successfully. Please login.", "success")
                session.clear()
                return redirect(url_for('login')) # इथे रिडायरेक्टच असायला हवे
            else:
                flash("No changes made. Please use a different password.", "warning")
                return render_template('reset_password.html', token=token)

        except Exception as e:
            print(f"Update Error: {e}")
            flash("An error occurred. Please try again.", "danger")
            return render_template('reset_password.html', token=token)

    return render_template('reset_password.html', token=token)
@app.route('/verify-code')
def verify_code():
    return render_template('verify.html')

@app.route("/agree", methods=["GET", "POST"])
def agree():
    # १. जर कुणी थेट URL वरून येण्याचा प्रयत्न केला तर त्याला कन्सेंट पेजवर पाठवा
    if request.method == "GET":
        return redirect(url_for("consent"))

    # २. लॉगिन असलेल्या युजरचा ID सेशनमधून मिळवा
    user_id = session.get("user_id")
    agreed = request.form.get("consent_check")

    # ३. युजर लॉगिन नसेल (Session Expired) तर लॉगिनला पाठवा
    if not user_id:
        flash("Session expired. Please login again.", "warning")
        return redirect(url_for("login"))

    # ४. जर चेकबॉक्स टिक केला नसेल तर परत कन्सेंटवर पाठवा
    if not agreed:
        flash("You must agree to the consent to continue.", "warning")
        return redirect(url_for("consent"))

    try:
        # ५. डेटाबेसमधील युजरचे रेकॉर्ड अपडेट करा (नवीन इन्सर्ट न करता)
        mongo.db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {
                "consented": True,
                "consent_at": datetime.utcnow()
            }}
        )

        flash("Consent recorded successfully!", "success")

        # ६. आता युजरला पुढच्या स्टेपवर (व्हिडिओ रेकॉर्डिंग) पाठवा
        return redirect(url_for("next_page"))

    except Exception as e:
        flash(f"Error updating consent: {str(e)}", "danger")
        return redirect(url_for("consent"))
# ── Camera / Video recording page ───────────────────────
@app.route("/next")
def next_page():
    user_id = session.get("user_id")
    if not user_id:
        flash("Session expired. Please start again.", "warning")
        return redirect(url_for("index"))
    return render_template("next.html")


@app.route("/upload-video", methods=["POST"])
def upload_video():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Session expired"}), 403

    video_file = request.files.get("video")
    if not video_file:
        return jsonify({"error": "No video received"}), 400

    try:
        # 1. User chi mahiti kadha (Navasathi)
        user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
        user_name = user.get("full_name", "user").replace(" ", "_")
        ts = int(time.time()) # Navin timestamp pratyek upload sathi

        # 2. 🔵 Upload to Cloudinary (MP4 format ani User Name sobat)
        video_file.seek(0)
        cloud_result = cloudinary.uploader.upload(
            video_file,
            resource_type="video",
            folder="mindspace/videos",
            public_id=f"video_{user_name}_{ts}", # Example: video_Rahul_Patil_1741452000
            format="mp4",                         # Video sathi MP4 best aahe
            unique_filename=False,
            use_filename=True
        )
        cloud_url = cloud_result["secure_url"]

        # 3. 🔵 Upload to GridFS (Backup sathi MongoDB madhe)
        video_file.seek(0)
        fs = gridfs.GridFS(mongo.db)
        file_id = fs.put(
            video_file.read(),
            filename=f"{user_name}_video_{ts}.mp4",
            content_type="video/mp4",
            user_id=user_id,
            uploaded_at=datetime.utcnow(),
        )

        # 4. 🔵 MongoDB Update (User record madhe links save karne)
        mongo.db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {
                "video_file_id": str(file_id),
                "video_cloud_url": cloud_url,
                "video_uploaded_at": datetime.utcnow()
            }}
        )

        return jsonify({"ok": True, "file_id": str(file_id), "url": cloud_url})

    except Exception as e:
        print(f"VIDEO UPLOAD ERROR: {str(e)}")
        return jsonify({"error": "Internal Server Error"}), 500

@app.route("/audio-letters")
def audio_letters():
    user_id = session.get("user_id")
    if not user_id:
        flash("Session expired. Please start again.", "warning")
        return redirect(url_for("index"))
    return render_template("audio_letters.html")

# ── Audio letters page ──────────────────────────────────────
import time # Sarvat var import madhe add kar

@app.route("/upload-audio-letters", methods=["POST"])
def upload_audio_letters():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Session expired"}), 403

    user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
    user_name = user.get("full_name", "user").replace(" ", "_")
    ts = int(time.time()) # Current Time

    f = request.files.get("audio")
    if not f:
        return jsonify({"error": "No audio received"}), 400

    # 🔵 Cloudinary Update: format="wav" add kela aahe
    f.seek(0)
    cloud_result = cloudinary.uploader.upload(
        f,
        resource_type="video",
        folder="mindspace/audio_letters",
        public_id=f"letters_{user_name}_{ts}", # Nav + Timestamp
        format="wav",                          # .wav format sathi
        unique_filename=False,
        use_filename=True
    )
    cloud_url = cloud_result["secure_url"]

    # --- Baki GridFS cha code same rahil ---
    f.seek(0)
    fs_letters = gridfs.GridFS(mongo.db, collection="audio_letters")
    fid = fs_letters.put(
        f.read(),
        filename=f"{user_name}_letters_{ts}.wav",
        content_type="audio/wav",
        user_id=user_id,
        uploaded_at=datetime.utcnow(),
    )

    mongo.db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {
            "audio_letters_id": str(fid),
            "audio_letters_cloud_url": cloud_url,
            "audio_letters_at": datetime.utcnow()
        }}
    )
    return jsonify({"ok": True, "file_id": str(fid)})
# ── Audio scenario page ──────────────────────────────────────
SCENARIOS = [
    {
        "id": 1,
        "title": "Lost in a New City",
        "text": "You have just arrived in a new city for the first time and realise you have lost your phone and wallet. You don't know anyone here. Describe what you are feeling right now and explain step by step what you would do to handle this situation.",
    },
    {
        "id": 2,
        "title": "Unexpected Conflict",
        "text": "You are at your workplace and a colleague takes credit for a project you worked very hard on in front of your manager. The manager praises your colleague. Describe how you feel and what you would say or do in response.",
    },
    {
        "id": 3,
        "title": "A Difficult Choice",
        "text": "You have been offered your dream job in another city, but accepting it means leaving your aging parents behind with no one to take care of them. Talk about how you would think through this decision and what you would ultimately choose.",
    },
]

@app.route("/audio-scenario")
def audio_scenario_page():
    user_id = session.get("user_id")
    if not user_id:
        flash("Session expired. Please start again.", "warning")
        return redirect(url_for("index"))

    return render_template("audio_scenario.html", scenario=SCENARIOS[0])


@app.route("/upload-audio-scenario", methods=["POST"])
def upload_audio_scenario():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Session expired"}), 403

    user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
    user_name = user.get("full_name", "user").replace(" ", "_")
    ts = int(time.time())

    audio_file = request.files.get("audio")
    transcript = request.form.get("transcript", "").strip()
    scenario_id = request.form.get("scenario_id", "").strip()
    scenario_title = request.form.get("scenario_title", "").strip()

    if not audio_file:
        return jsonify({"error": "No audio received"}), 400

    # 🔵 Cloudinary Update: format="wav" add kela aahe
    audio_file.seek(0)
    cloud_result = cloudinary.uploader.upload(
        audio_file,
        resource_type="video",
        folder="mindspace/audio_scenario",
        public_id=f"scenario_{user_name}_{ts}",
        format="wav",
        unique_filename=False,
        use_filename=True
    )
    cloud_url = cloud_result["secure_url"]

    # --- GridFS Logic ---
    audio_file.seek(0)
    fs_scenario = gridfs.GridFS(mongo.db, collection="audio_scenario")
    file_id = fs_scenario.put(
        audio_file.read(),
        filename=f"{user_name}_scenario_{ts}.wav",
        content_type="audio/wav",
        user_id=user_id,
        scenario_id=scenario_id,
        scenario_title=scenario_title,
        transcript=transcript,
        uploaded_at=datetime.utcnow(),
    )

    mongo.db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {
            "audio_scenario_id": str(file_id),
            "audio_scenario_transcript": transcript,
            "audio_scenario_title": scenario_title,
            "audio_scenario_at": datetime.utcnow(),
            "audio_scenario_cloud_url": cloud_url,
        }}
    )

    session.pop("user_id", None)
    return jsonify({"ok": True, "file_id": str(file_id)})
# ── Stream audio files ────────────────────────────────────────
@app.route("/audio-letters/<file_id>")
def stream_audio_letters(file_id):
    try:
        fs  = gridfs.GridFS(mongo.db, collection="audio_letters")
        out = fs.get(ObjectId(file_id))
        return Response(out.read(), mimetype="audio/webm")
    except Exception:
        return "Audio not found", 404


@app.route("/audio-scenario/<file_id>")
def stream_audio_scenario(file_id):
    try:
        fs  = gridfs.GridFS(mongo.db, collection="audio_scenario")
        out = fs.get(ObjectId(file_id))
        return Response(out.read(), mimetype="audio/webm")
    except Exception:
        return "Audio not found", 404


# ── Thank-you page ──────────────────────────────────────────────
@app.route("/thankyou")
def thankyou():
    return render_template("thankyou.html")


# ── Stream a video from GridFS ────────────────────────────
@app.route("/video/<file_id>")
def stream_video(file_id):
    try:
        fs   = gridfs.GridFS(mongo.db)
        grid_out = fs.get(ObjectId(file_id))
        return Response(
            grid_out.read(),
            mimetype=grid_out.content_type or "video/webm",
            headers={"Content-Disposition": "inline"}
        )
    except Exception:
        return "Video not found", 404

# ── Admin: All Videos (Full Corrected) ──────────────────────
@app.route("/admin/videos")
def admin_videos():
    # १. सुरक्षा तपासणी (Security Check)
    # जर युजर लॉगिन नसेल किंवा त्याचा रोल 'admin' नसेल, तर त्याला प्रवेश देऊ नका.
    if "user_id" not in session or session.get("role") != "admin":
        flash("Admin access required!", "danger")
        return redirect(url_for("login"))

    try:
        fs = gridfs.GridFS(mongo.db)
        # २. GridFS मधील सर्व व्हिडिओ फाईल्स मिळवा (नवीन फाईल्स आधी दिसतील)
        files = list(mongo.db["fs.files"].find().sort("uploadDate", -1))

        # ३. प्रत्येक फाईलसोबत युजरची माहिती जोडा
        for f in files:
            # युजर आयडी शोधण्याचे ३ मार्ग: metadata, थेट फील्ड, किंवा video_file_id दुवा
            uid = f.get("metadata", {}).get("user_id") or f.get("user_id")

            user = None
            if uid:
                try:
                    # ObjectId मध्ये रूपांतर करून युजर शोधा
                    user = mongo.db.users.find_one({"_id": ObjectId(uid)})
                except Exception:
                    user = None

            # जर युजर आयडी फाईलमध्ये नसेल, तर युजर रेकॉर्डमध्ये शोधण्याचा प्रयत्न करा
            if not user:
                user = mongo.db.users.find_one({"video_file_id": str(f["_id"])})

            # फाईल ऑब्जेक्टमध्ये user_info टाका जेणेकरून HTML मध्ये वापरता येईल
            f["user_info"] = user

        return render_template("admin_videos.html", files=files)

    except Exception as e:
        print(f"ADMIN VIDEO ERROR: {str(e)}")
        flash("Error fetching videos.", "danger")
        return redirect(url_for("index"))
# ── Admin: delete a video ─────────────────────────────────
@app.route("/admin/videos/delete/<file_id>", methods=["POST"])
def delete_video(file_id):
    try:
        fs = gridfs.GridFS(mongo.db)
        fs.delete(ObjectId(file_id))
        mongo.db.users.update_one(
            {"video_file_id": file_id},
            {"$unset": {"video_file_id": "", "video_uploaded_at": ""}}
        )
        flash("Video deleted.", "info")
    except Exception as e:
        flash(f"Error deleting video: {e}", "danger")
    return redirect(url_for("admin_videos"))


# ── Admin: recordings ────────────────────────────────
@app.route("/admin/recordings")
def admin_recordings():
    if session.get("role") != "admin":
        flash("Admin access required!", "danger")
        return redirect(url_for("login"))

    letters_files  = list(mongo.db["audio_letters.files"].find().sort("uploadDate", -1))
    scenario_files = list(mongo.db["audio_scenario.files"].find().sort("uploadDate", -1))

    def attach_user(files):
        for f in files:
            uid = f.get("user_id")
            try:
                f["user_info"] = mongo.db.users.find_one({"_id": ObjectId(uid)}) if uid else None
            except Exception:
                f["user_info"] = None

    attach_user(letters_files)
    attach_user(scenario_files)

    return render_template("admin_recordings.html",
                           letters_files=letters_files,
                           scenario_files=scenario_files)

# --- महत्त्वाचे: हे फंक्शन फक्त एकदाच ठेवा ---
@app.route("/admin/recordings/delete-letters/<file_id>", methods=["POST"])
def delete_audio_letters(file_id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))
    try:
        fs = gridfs.GridFS(mongo.db, collection="audio_letters")
        fs.delete(ObjectId(file_id))
        flash("Audio letter deleted.", "info")
    except Exception as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("admin_recordings"))

@app.route("/admin/recordings/delete-scenario/<file_id>", methods=["POST"])
def delete_audio_scenario(file_id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))
    try:
        fs = gridfs.GridFS(mongo.db, collection="audio_scenario")
        fs.delete(ObjectId(file_id))
        flash("Scenario audio deleted.", "info")
    except Exception as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("admin_recordings"))

# ── Admin: delete FULL record (user + all media) ──────────────
@app.route("/admin/delete-record/<user_id>", methods=["POST"])
def delete_full_record(user_id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))

    user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("users"))

    try:
        # Delete Video
        if user.get("video_file_id"):
            gridfs.GridFS(mongo.db).delete(ObjectId(user["video_file_id"]))

        # Delete Audio Letters
        fs_l = gridfs.GridFS(mongo.db, collection="audio_letters")
        if user.get("audio_letters_id"):
            fs_l.delete(ObjectId(user["audio_letters_id"]))

        # Delete Audio Scenario
        if user.get("audio_scenario_id"):
            gridfs.GridFS(mongo.db, collection="audio_scenario").delete(ObjectId(user["audio_scenario_id"]))

        # Delete User from DB
        mongo.db.users.delete_one({"_id": ObjectId(user_id)})
        flash(f"Full record for {user.get('full_name')} deleted.", "success")
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")

    return redirect(url_for("users"))

# ── Admin: view all users ─────────────────────────────────
@app.route("/users")
def users():
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))
    all_users = list(mongo.db.users.find().sort("created_at", -1))
    return render_template("users.html", users=all_users)

# ── MindSpace AI (Groq/Gemini) ──────────────────────────────
@app.route("/ask-ai", methods=["POST"])
def ask_ai():
    try:
        user_data = request.get_json(force=True)
        user_message = user_data.get("message")
        api_key = os.getenv("GROQ_API_KEY")

        if not user_message:
            return jsonify({"reply": "Please type something..."}), 400

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {
                    "role": "system",
                    "content": "You are 'MindSpace AI'. Reply in the user's language (Marathi/Hindi/English)."
                },
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.7
        }

        response = requests.post(url, headers=headers, json=payload, timeout=15)
        if response.status_code == 200:
            ai_reply = response.json()['choices'][0]['message']['content']
            return jsonify({"reply": ai_reply})
        return jsonify({"reply": "AI is busy, try later."}), 500
    except Exception:
        return jsonify({"reply": "Technical error."}), 500

# ─── 1. SETUP ROUTE (ही लिंक एकदा रन कर) ──────────────────────
@app.route("/setup-demo-url")
def setup_demo_url():
    # तुझी दिलेली Cloudinary लिंक
    demo_url = "https://res.cloudinary.com/dnkggly6e/video/upload/v1774413029/06Sep_Dipawali_Mam_nyzp3j.wav"

    # MongoDB मध्ये सेव्ह करा
    mongo.db.settings.update_one(
        {"type": "demo_config"},
        {"$set": {"letters_demo_url": demo_url}},
        upsert=True
    )
    return "✅ Demo URL successfully saved to MongoDB!"

# ─── 2. GET DEMO API (फ्रंटएंडसाठी) ────────────────────────────
@app.route("/get-demo-audio")
def get_demo_audio():
    config = mongo.db.settings.find_one({"type": "demo_config"})
    if config and "letters_demo_url" in config:
        return jsonify({"audio_url": config["letters_demo_url"]})

    # Backup: जर DB मध्ये नसेल तर
    return jsonify({"audio_url": "/static/audio/demo_letters.mp3"})

# --- 🛡️ SECRET STAFF REGISTRATION ROUTE ---
# ही लिंक कोणालाही दिसणार नाही, फक्त डायरेक्ट URL टाईप करून ओपन करता येईल.
@app.route('/staff-onboard-portal-secure-99', methods=['GET'])
def staff_register_page():
    return render_template('staff_register.html')

# --- STAFF DATA API ---
@app.route('/api/register-staff', methods=['POST'])
def api_register_staff():
    try:
        data = request.json
        email = data.get('email', "").strip().lower()

        # १. ईमेल आधीच आहे का ते तपासा
        if mongo.db.users.find_one({"email": email}):
            return jsonify({"ok": False, "error": "Email already registered!"}), 400

        # २. पासवर्ड हॅश करा
        hashed_pw = generate_password_hash(data.get('password'))

        # ३. स्टाफ डेटा तयार करा
        staff_data = {
            "first_name": data.get('name'),
            "full_name": data.get('name'),
            "email": email,
            "password": hashed_pw,
            "role": data.get('role'), # 'admin' किंवा 'counselor'
            "created_at": datetime.utcnow(),
            "consented": True # स्टाफला कन्सेंटची गरज नाही म्हणून True
        }

        mongo.db.users.insert_one(staff_data)
        return jsonify({"ok": True, "message": "Staff account created successfully!"})

    except Exception as e:
        print(f"Staff Reg Error: {str(e)}")
        return jsonify({"ok": False, "error": "Internal Server Error"}), 500


if __name__ == "__main__":
    app.run(debug=True)