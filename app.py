from flask import Flask, render_template, request, jsonify, session, redirect, url_for, Response
import mysql.connector
import datetime
import requests 
import re
import time
import sys
import io
import cv2  # 💡 Added missing OpenCV import for your live monitoring webcam
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.secret_key = "aura_chatbot_secret"


def send_alert_email(user_email, subject, body_text):
    """
    Connects securely to Gmail's STMP relays and fires off real-time 
    notification alerts straight to a user's mobile device or inbox.
    """
    # 💡 Configuration Parameters
    sender_email = "nitingunjavate48@gmail.com"  # Put your Gmail here
    app_password = "gsip amip elgd vcnl"          # Put your 16-character App Password here

    try:
        # Create structural email headers
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = user_email
        msg['Subject'] = subject
        
        # Attach message body text
        msg.attach(MIMEText(body_text, 'plain'))
        
        # Setup secure TLS connection to Google Server relays on Port 5887 or 587
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()  # Upgrade connection protocol to secure encrypted SSL/TLS
        
        server.login(sender_email, app_password)
        server.sendmail(sender_email, user_email, msg.as_string())
        server.quit()
        print(f"✅ Real-time alert email dispatched successfully to {user_email}")
        return True
    except Exception as e:
        print(f"❌ Failed to deliver email alert: {e}")
        return False

# ===============================
# CONFIGURATION
# ===============================
GPT4ALL_URL = "http://localhost:4891/v1/completions"
MAX_RETRIES = 3
INITIAL_DELAY = 1.0 

# ===============================
# AGENTIC AI UTILITIES (NEW)
# ===============================
class CodeAgent:
    """Helper class to provide Agentic Execution capabilities."""
    
    @staticmethod
    def run_python(code):
        """Executes code and captures output/errors."""
        output_capture = io.StringIO()
        sys.stdout = output_capture
        success = True
        try:
            # Execute in a clean dictionary to avoid messing with server globals
            exec_globals = {}
            exec(code, exec_globals)
        except Exception as e:
            success = False
            print(f"Error: {e}")
        finally:
            sys.stdout = sys.__stdout__
            
        return success, output_capture.getvalue()

    @staticmethod
    def clean_code(text):
        """Extracts raw code from LLM markdown blocks."""
        # Remove markdown backticks and language labels
        code = re.sub(r'```[a-z]*\s*', '', text).replace('```', '')
        # Remove common AI prefixes
        code = re.sub(r'^(Python Code:|Here is the code:)', '', code, flags=re.IGNORECASE).strip()
        return code

# ===============================
# DB Connection & Utility
# ===============================
def get_db_connection():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="programming_bot"
        )
    except mysql.connector.Error as err:
        print(f"Database connection error: {err}")
        return None

def insert_new_qa(language, question, answer):
    conn = get_db_connection()
    if not conn: return False
    try:
        cursor = conn.cursor()
        if not language: language = 'Unknown'
        query = "INSERT INTO qa_bank (language, question, answer) VALUES (%s, %s, %s)"
        cursor.execute(query, (language.strip(), question.strip(), answer.strip()))
        conn.commit()
        cursor.close()
        return True
    except mysql.connector.Error as err:
        return False
    finally:
        if conn and conn.is_connected(): conn.close()

def format_answer(answer):
    if '```' in answer or answer.count('\n') > 1:
        cleaned_answer = re.sub(r'```[a-z]*\s*', '', answer).replace('```', '')
        return f"<pre class='code-block'>\n{cleaned_answer}\n</pre>"
    return answer

def fetch_single_answer(question):

    """Fetches a single answer from the database based on a LIKE search."""
    conn = get_db_connection()
    if not conn: return None
    try:

        cursor = conn.cursor(buffered=True)

        # Simple case-insensitive search

        query = "SELECT answer FROM qa_bank WHERE question LIKE %s"

        cursor.execute(query, ("%" + question.lower() + "%",))

        result = cursor.fetchone()



        cursor.close()

        return result[0] if result else None



    except mysql.connector.Error as err:

        print(f"Database fetch error: {err}")

        return None

    finally:

        if conn and conn.is_connected():

            conn.close()

def fetch_multi_answers(full_text):
    cleaned = full_text.lower().replace(" and ", " | ").replace(" or ", " | ").replace(",", " | ")
    parts = [p.strip() for p in cleaned.split("|") if p.strip()]
    final = []
    for q in parts:
        ans = fetch_single_answer(q)
        if ans:
            final.append(f"🔹 <strong>{q.title()}</strong>\n{format_answer(ans)}")
        else:
            final.append(f"⚠ No answer found for <strong>{q.title()}</strong>")
    return "\n\n".join(final)

# ==================================
# Rule-Based Responses
# ==================================
def calculate_expression(question):
    q = question.lower()
    word_values = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
    for word, val in word_values.items(): q = q.replace(word, str(val))
    
    replacements = {"plus": "+", "minus": "-", "times": "*", "divided by": "/", "square": "**2", "cube": "**3"}
    for word, symbol in replacements.items(): q = q.replace(word, symbol)
    
    try:
        if any(op in q for op in ["+", "-", "*", "/", "%", "**"]):
            clean_q = re.sub(r'[^0-9+\-*/%*().]', '', q)
            return f"✅ Answer: {eval(clean_q)}"
    except: return None
    return None

def get_basic_response(question):
    """Provides simple, time-based, or greeting responses."""
    q = question.lower()
    now = datetime.datetime.now()
    hour = now.hour

    if any(g in q for g in ["hello","hi","hey"]):
        return "👋 Hello! I am Aura — your programming chatbot AI!"

    elif "how are you" in q:
        return "🤖 I'm functioning perfectly! Thanks for asking 😄"
    
    elif "what are you doing" in q:
        return "🤖 I'm just a bunch of code, but I'm doing great! Thanks for asking 😄"
    
    elif "who made you" in q:
        return "🤖 You made me, of course! 💡"

    elif "what's your name" in q or "your name" in q:
        return "🤖 My name is Aura — your friendly assistant! ✨"

    elif "how can you help me" in q or "help me" in q:
        return "🤖 I can answer your questions about C, C++, Python, Java, and more! Ask me anything, or try adding new Q&A pairs to my knowledge base. 💻"
    
    elif "thanks" in q or "thank you" in q or "thank" in q:
        return "🤖 You're welcome, my pleasure! 😄"
    
    elif "do you know my name" in q or "my name" in q:
        return f"🤖 I only know your username from the login, which is **{session.get('username', 'Guest')}**!"

    if "morning" in q or "evening" in q or "night" in q or "afternoon" in q:
        if 5 <= hour < 12:
            return "🌄 Good Morning!"
        elif 12 <= hour < 16:
            return "☀️ Good Afternoon!"
        elif 16 <= hour < 20:
            return "🌆 Good Evening!"
        else:
            return "🌙 Good Night!"

    if "time" in q:
        return f"⏰ Time: {now.strftime('%I:%M %p')}"

    if "date" in q:
        return f"📅 Date: {now.strftime('%B %d, %Y')}"

    if "day" in q:
        return f"🗓 Day: {now.strftime('%A')}"
    
    return None

# ===============================
# GPT4All API Call (Dynamic LLM Response)
# ===============================
def get_gpt4all_response(question, system_prompt="You are Aura, a professional and helpful Agentic AI assistant."):
    for attempt in range(MAX_RETRIES):
        try:
            prompt = f"{system_prompt}\nUser Question: {question}\nResponse:"
            payload = {
                "model": "gpt4all-model",
                "prompt": prompt,
                "max_tokens": 500,
                "temperature": 0.5,
                "stream": False
            }
            response = requests.post(GPT4ALL_URL, json=payload, timeout=90)
            response.raise_for_status() 
            data = response.json()
            if data.get('choices'):
                return data['choices'][0]['text'].strip()
        except:
            time.sleep(INITIAL_DELAY * (2 ** attempt))
    return "❌ **Error:** LLM connection failed."

# ===============================
# Auth Routes
# ===============================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username, password = request.form["username"], request.form["password"]
        conn = get_db_connection()
        if not conn: return render_template("login.html", error="DB Error")
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user["password_hash"], password):
            session["username"] = username
            
            # 🚀 REAL-TIME LOGIN DETECTION NOTIFICATION TRIGGER
            if "@" in username:
                current_time = datetime.datetime.now().strftime('%Y-%m-%d %I:%M %p')
                subject = "🔒 Security Alert: New Login Detected"
                body = f"Hello,\n\nA new login was authorized for your account account ({username}) on {current_time}.\n\nIf this wasn't you, please secure your local workspace parameters immediately.\n\nSecurely logged via,\nAura Kernel Network"
                send_alert_email(username, subject, body)
                
            return redirect(url_for("home"))
        return render_template("login.html", error="Invalid Credentials")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username, password = request.form["username"], request.form["password"]
        hashed = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s,%s)", (username, hashed))
            conn.commit()
            
            # 🚀 REAL-TIME REGISTERED NOTIFICATION TRIGGER
            # Assumes the user typed their email address into the username text field
            if "@" in username:
                subject = "🎉 Welcome to Aura AI Bot Network!"
                body = f"Hello,\n\nYour registration was successful! You can now log into your live workspace using the identifier: {username}.\n\nBest regards,\nAura Development Engine Node"
                send_alert_email(username, subject, body)

            return redirect(url_for("login"))
        except: 
            return render_template("register.html", error="Username/Email Taken")
        finally: 
            conn.close()
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))

@app.route("/")
def home():
    if "username" not in session: return redirect(url_for("login"))
    return render_template("index.html", username=session["username"])

# ===============================
# Chat Endpoint (Agentic Logic)
# ===============================
@app.route("/ask", methods=["POST"])
def ask():
    question = request.json.get("question", "").strip()
    if "username" not in session: return jsonify({"answer": "Please log in."})
    if not question: return jsonify({"answer": "Please enter a question."})

    # 1. ADD Q/A Logic
    match = re.match(r"ADD\s*(?:LANG:\s*([^Q]+?))?\s*Q:\s*(.*?)\s*A:\s*(.*)", question, re.IGNORECASE | re.DOTALL)
    if match:
        lang, q, a = match.groups()
        if insert_new_qa(lang, q, a): return jsonify({"answer": "✅ Entry added to DB!"})

    # 2. Simple Responses
    basic = get_basic_response(question)
    if basic: return jsonify({"answer": basic})

    # 3. Arithmetic
    calc = calculate_expression(question)
    if calc: return jsonify({"answer": calc})

    # 4. Multi-Question Check
    if any(x in question.lower() for x in [" and ", " or ", ",", "|"]):
        return jsonify({"answer": fetch_multi_answers(question)})

    # 5. DB Fetch
    ans = fetch_single_answer(question)
    if ans: return jsonify({"answer": format_answer(ans)})

    # 6. AGENTIC AI LAYER (THE COMPETITION WINNER)
    if any(word in question.lower() for word in ["run", "execute", "write", "print", "script"]):
        gen_prompt = "You are a Python expert. Provide ONLY the code needed to solve the user's request. No chatter."
        raw_code_resp = get_gpt4all_response(question, gen_prompt)
        clean_code = CodeAgent.clean_code(raw_code_resp)

        success, output = CodeAgent.run_python(clean_code)

        if not success:
            fix_prompt = f"The code you wrote failed with this error: {output}. Fix the code and return only the fixed version."
            fixed_code_resp = get_gpt4all_response(clean_code, fix_prompt)
            clean_code = CodeAgent.clean_code(fixed_code_resp)
            success, output = CodeAgent.run_python(clean_code)

        status = "✅ Agent Success" if success else "⚠️ Agent Debug Mode"
        return jsonify({
            "answer": f"🤖 **{status}**\n\n**Output:**\n<pre class='code-block'>{output if output else 'Code executed with no output'}</pre>\n\n**Generated Script:**\n{format_answer(clean_code)}"
        })

    # 7. GPT4All Fallback
    fallback = get_gpt4all_response(question)
    return jsonify({"answer": f"🤖 **(Aura 4.8 AI)**:\n{format_answer(fallback)}"})


# ==========================================================
# 🛠️ LIVE STREAMING & CODING WORKSPACE BACKGROUND UTILITIES
# ==========================================================

def generate_webcam_frames():
    """Captures frames, computes facial bounding boxes, and flags real-time frustration shifts."""
    camera = cv2.VideoCapture(0)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    # Track states over sequential frames
    consecutive_stress_frames = 0

    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            # Downscale frame size slightly to drastically speed up OpenCV processing speed
            frame = cv2.resize(frame, (480, 360))
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5) # Fine-tuned scaling thresholds
            
            # Default tracking state layout values
            status_text = "Status: Calm & Focused"
            box_color = (34, 197, 94) # Elegant Green Border

            if len(faces) == 0:
                # User looked away completely or buried head in frustration
                consecutive_stress_frames += 1
            else:
                for (x, y, w, h) in faces:
                    # Telemetry check: If face height-to-width ratio distorts significantly
                    # or user leans too close to screen indicating tension
                    if w > 180: 
                        consecutive_stress_frames += 1
                    else:
                        if consecutive_stress_frames > 0:
                            consecutive_stress_frames -= 1

            # If stress patterns persist for more than 20 consecutive camera frames
            if consecutive_stress_frames >= 20:
                status_text = "⚠️ STRESS DETECTED: Stuck on Logic?"
                box_color = (239, 68, 68) # Deep Warning Red Border
                
            # Draw tracking assets over matrix frame coordinates
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), box_color, 2)
                cv2.putText(frame, status_text, (x, y-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, box_color, 1)

            ret, buffer = cv2.imencode('.jpg', frame)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')


# ==========================================================
# 🌐 FIXED INDENTATION WORKSPACE ROUTES (OUTSIDE OF ASK())
# ==========================================================

@app.route("/video_feed")
def video_feed():
    """Video streaming route for the small dashboard window."""
    if "username" not in session: return redirect(url_for("login"))
    return Response(generate_webcam_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/coding_workspace")
def coding_workspace():
    """Renders the main layout interface for live coding."""
    if "username" not in session: return redirect(url_for("login"))
    return render_template("coding_workspace.html")

@app.route("/automate_code", methods=["POST"])
def automate_code():
    """Takes partial code, sends it to GPT4All, and returns a fully completed script."""
    user_partial_code = request.json.get("code", "").strip()

    automation_prompt = (
        "You are an expert pair programmer. Analyze the following partial or broken Python code, "
        "complete it perfectly so it runs without syntax errors, and return ONLY the executable Python script inside markdown blocks."
    )

    completed_text = get_gpt4all_response(user_partial_code, system_prompt=automation_prompt)
    clean_completed_code = CodeAgent.clean_code(completed_text)

    return jsonify({"completed_code": clean_completed_code})


if __name__ == "__main__":
    app.run(debug=True)