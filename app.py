import os
import cv2
import time
import pandas as pd
from flask import Flask, render_template, request, redirect, session, send_from_directory, Response, send_file
from datetime import datetime
from ultralytics import YOLO

from detector import read_plate_text
from database import save_record, get_all_records, init_db
from auth import check_login, register_user

app = Flask(__name__)
app.secret_key = "secret123"

UPLOAD_FOLDER = "uploads"
EVIDENCE_FOLDER = "evidence"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(EVIDENCE_FOLDER, exist_ok=True)

# INIT DB
init_db()

# LOAD MODEL
helmet_model = YOLO("models/helmet_model.pt")


# ================= LOGIN =================
@app.route("/", methods=["GET", "POST"])
def login():
    msg = ""
    if request.method == "POST":
        res = check_login(request.form["username"], request.form["password"])
        if res == "success":
            session["user"] = request.form["username"]
            return redirect("/upload")
        else:
            msg = "❌ Login Failed"
    return render_template("login.html", message=msg)


# ================= REGISTER =================
@app.route("/register", methods=["GET", "POST"])
def register():
    msg = ""
    if request.method == "POST":
        res = register_user(request.form["username"], request.form["password"])
        if res == "exists":
            msg = "❌ Username exists"
        else:
            msg = "✅ Registered"
    return render_template("register.html", message=msg)


# ================= UPLOAD =================
@app.route("/upload")
def upload():
    if "user" not in session:
        return redirect("/")
    return render_template("upload.html")


# ================= VIDEO PROCESS =================
@app.route("/process", methods=["POST"])
def process():
    file = request.files["file"]

    video_name = file.filename
    path = os.path.join(UPLOAD_FOLDER, video_name)
    file.save(path)

    cap = cv2.VideoCapture(path)

    final_result = "HELMET OK"
    final_plate = "UNKNOWN"
    violation_frame = None

    frame_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        if frame_count % 5 != 0:
            continue

        results = helmet_model(frame)[0]

        with_conf = 0
        without_conf = 0

        for box in results.boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])

            x1, y1, x2, y2 = map(int, box.xyxy[0])

            if cls == 0:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,255,0), 2)
                with_conf = max(with_conf, conf)

            elif cls == 1:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,0,255), 2)
                without_conf = max(without_conf, conf)

        if without_conf > 0.7 and without_conf > (with_conf + 0.2):
            final_result = "NO HELMET"

            plate = read_plate_text(frame)
            if plate != "NOT DETECTED":
                final_plate = plate
            else:
                final_plate = "UNKNOWN"

            violation_frame = frame
            break

    cap.release()

    fine = 1000 if final_result == "NO HELMET" else 0
    time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    evidence_path = ""
    if violation_frame is not None:
        evidence_path = f"{EVIDENCE_FOLDER}/{final_plate}_{int(time.time())}.jpg"
        cv2.imwrite(evidence_path, violation_frame)

    save_record(final_plate, final_result, fine, time_now, evidence_path, video_name)

    return render_template("result.html",
                           plate=final_plate,
                           result=final_result,
                           fine=fine,
                           time=time_now)


# ================= LIVE CAMERA =================
def gen_frames():
    cap = cv2.VideoCapture(0)
    last_saved = ""
    last_time = 0   # duplicate control

    while True:
        success, frame = cap.read()
        if not success:
            break

        results = helmet_model(frame)[0]

        with_conf = 0
        without_conf = 0

        for box in results.boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])

            x1, y1, x2, y2 = map(int, box.xyxy[0])

            if cls == 0:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,255,0), 2)
                with_conf = max(with_conf, conf)

            elif cls == 1:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,0,255), 2)
                without_conf = max(without_conf, conf)

        # ================= FIXED LOGIC =================
        if without_conf > 0.7 and without_conf > (with_conf + 0.2):

            temp = read_plate_text(frame)

            if temp != "NOT DETECTED":
                plate = temp
            else:
                plate = "UNKNOWN"

            text = f"NO HELMET | {plate}"
            color = (0, 0, 255)

            current_time = time.time()

            # ✅ Save only if new OR 5 sec gap
            if plate != last_saved or (current_time - last_time > 5):

                last_saved = plate
                last_time = current_time

                time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                evidence_path = f"{EVIDENCE_FOLDER}/{plate}_{int(current_time)}.jpg"
                cv2.imwrite(evidence_path, frame)

                save_record(
                    plate,
                    "NO HELMET",
                    1000,
                    time_now,
                    evidence_path,
                    "Live Camera"
                )

        else:
            text = "HELMET"
            color = (0, 255, 0)

        cv2.putText(frame, text, (30, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1,
                    color, 3)

        _, buffer = cv2.imencode('.jpg', frame)

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' +
               buffer.tobytes() + b'\r\n')


@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


# ================= LIVE PAGE =================
@app.route("/live")
def live():
    return render_template("live.html")


# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    data = get_all_records()

    for d in data:
        if d["Video"]:
            d["Video"] = d["Video"].split("/")[-1]

    return render_template("dashboard.html", data=data)


# ================= DOWNLOAD =================
@app.route("/download")
def download():
    if "user" not in session:
        return redirect("/")

    data = get_all_records()

    if not data:
        return "No data available"

    df = pd.DataFrame(data)

    file_path = "violations.xlsx"
    df.to_excel(file_path, index=False)

    return send_file(file_path, as_attachment=True)


# ================= FILE SERVE =================
@app.route('/evidence/<path:filename>')
def evidence_file(filename):
    return send_from_directory('evidence', filename)


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)


# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)