from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)
CORS(app)

BASE_URL = "https://ecampus.psgtech.ac.in/studzone/"
ATT_MENU = "https://ecampus.psgtech.ac.in/studzone/Attendance/AttendanceMenu"
ATT_URL  = "https://ecampus.psgtech.ac.in/studzone/Attendance/StudentPercentage"


def do_login(username, password):
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/121.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    })

    # GET login page — captures antiforgery cookie + token
    r0 = session.get(BASE_URL, timeout=15)
    soup = BeautifulSoup(r0.text, "html.parser")

    # Collect only the form's own hidden inputs (antiforgery token etc.)
    payload = {}
    for inp in soup.find_all("input"):
        name = inp.get("name")
        if name:
            payload[name] = inp.get("value", "")

    # Exact field names from the real form
    payload["rollno"]   = username
    payload["password"] = password
    payload["chkterms"] = "on"

    session.headers.update({
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": BASE_URL,
        "Origin": "https://ecampus.psgtech.ac.in",
    })

    resp = session.post(BASE_URL, data=payload, timeout=15, allow_redirects=True)

    # Check login succeeded: session cookie must be present
    has_session = any("session" in k.lower() or "cookies" in k.lower()
                      for k in session.cookies.keys())
    still_login = 'name="rollno"' in resp.text

    if still_login or not has_session:
        return None, "Invalid credentials. Check your Roll Number and Password."

    return session, None


def fetch_attendance(session):
    # Navigate through menu chain (portal checks Referer)
    session.headers.update({"Referer": "https://ecampus.psgtech.ac.in/studzone/Home/Menu"})
    session.get(ATT_MENU, timeout=15)
    session.headers.update({"Referer": ATT_MENU})
    r = session.get(ATT_URL, timeout=15)

    if "login" in r.url.lower():
        return None, "Session expired."

    soup = BeautifulSoup(r.text, "html.parser")
    return parse_table(soup), None


def parse_table(soup):
    """
    Columns: Course Code | Total hr | Exemp hr | Tot Absent | Total Present | (%) Attendance ...
    Indices:     0             1          2          3              4                5
    """
    subjects = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue

        headers = [th.get_text(strip=True).lower() for th in rows[0].find_all(["th", "td"])]
        if "course code" not in " ".join(headers) and "total hr" not in " ".join(headers):
            continue

        def col(keys):
            for k in keys:
                for i, h in enumerate(headers):
                    if k in h:
                        return i
            return None

        code_idx    = col(["course code", "code"])
        total_idx   = col(["total hr"])
        present_idx = col(["total present"])
        pct_idx     = col(["%) attendance"])

        if total_idx is None or present_idx is None:
            continue

        for row in rows[1:]:
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cols) < 5:
                continue
            try:
                code    = cols[code_idx].strip() if code_idx is not None else f"Subject {len(subjects)+1}"
                total   = int(float(cols[total_idx]))
                present = int(float(cols[present_idx]))
                if total <= 0 or present < 0 or present > total:
                    continue
                pct = float(cols[pct_idx]) if pct_idx is not None and cols[pct_idx] else round(present / total * 100, 2)
                subjects.append({
                    "subject":    code,
                    "conducted":  total,
                    "attended":   present,
                    "percentage": pct,
                })
            except:
                continue

    return subjects


def bunk_stats(conducted, attended):
    pct    = attended / conducted * 100 if conducted > 0 else 0
    target = 75.0
    can_bunk = max(0, int(attended / target * 100 - conducted))
    needed   = max(0, int((target * conducted - 100 * attended) / (100 - target)) + 1) if pct < target else 0
    status   = "safe" if pct >= 85 else ("warning" if pct >= 75 else "danger")
    return {"can_bunk": can_bunk, "classes_needed": needed, "status": status}


@app.route("/api/attendance", methods=["POST"])
def get_attendance():
    data     = request.json or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    session, err = do_login(username, password)
    if err:
        return jsonify({"error": err}), 401

    subjects, err = fetch_attendance(session)
    if err:
        return jsonify({"error": err}), 422
    if not subjects:
        return jsonify({"error": "No subjects found in attendance table."}), 422

    for s in subjects:
        s.update(bunk_stats(s["conducted"], s["attended"]))
    return jsonify({"subjects": subjects})


@app.route("/api/calculate", methods=["POST"])
def calculate():
    data      = request.json or {}
    conducted = int(data.get("conducted", 0))
    attended  = int(data.get("attended", 0))
    if conducted <= 0:
        return jsonify({"error": "conducted must be > 0"}), 400
    return jsonify({"percentage": round(attended / conducted * 100, 2), **bunk_stats(conducted, attended)})


if __name__ == "__main__":
    print("PSG BunkMeter → http://localhost:5000")
    app.run(debug=True, port=5000)
