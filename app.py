from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import cgi
import html
import json
import mimetypes
import os
import secrets
import shutil
import sqlite3
import time
import uuid


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR)).resolve()
DB_PATH = DATA_DIR / "svu_submissions.db"
UPLOAD_DIR = DATA_DIR / "uploads"
ADMIN_PASSWORD = os.environ.get("SVU_ADMIN_PASSWORD", "admin123")
SESSIONS = set()


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                roll_number TEXT NOT NULL,
                semester TEXT NOT NULL,
                mobile TEXT NOT NULL,
                email TEXT NOT NULL,
                subjects TEXT NOT NULL,
                amount INTEGER NOT NULL,
                transaction_id TEXT NOT NULL,
                screenshot_file TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def db_rows():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(
            "SELECT * FROM submissions ORDER BY id DESC"
        ).fetchall()


def update_status(submission_id, status):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE submissions SET status = ? WHERE id = ?",
            (status, submission_id),
        )
        conn.commit()


def page(title, body):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: Arial, sans-serif; background: #eef2f7; color: #172033; }}
    a {{ color: #1f6feb; }}
    .wrap {{ width: min(1100px, calc(100% - 28px)); margin: 24px auto; }}
    .panel {{ background: #fff; border: 1px solid #d9e1ec; border-radius: 10px; box-shadow: 0 14px 40px rgba(23,32,51,.1); overflow: hidden; }}
    .bar {{ display: flex; justify-content: space-between; gap: 12px; align-items: center; padding: 16px 20px; border-bottom: 1px solid #d9e1ec; background: #fbfdff; }}
    .brand {{ font-size: 20px; font-weight: 800; color: #174ea6; }}
    .content {{ padding: 22px; }}
    h1, h2 {{ margin: 0 0 10px; color: #12336d; }}
    p {{ color: #637083; line-height: 1.55; }}
    input, select, button {{ width: 100%; padding: 12px 13px; border-radius: 8px; font-size: 15px; }}
    input, select {{ border: 1px solid #c7d0dc; margin: 7px 0 14px; }}
    button {{ border: 0; background: #1f6feb; color: white; font-weight: 800; cursor: pointer; }}
    button:hover {{ background: #174ea6; }}
    .small-btn {{ width: auto; padding: 8px 10px; font-size: 13px; }}
    .muted {{ color: #637083; }}
    .login {{ max-width: 420px; margin: 60px auto; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
    th, td {{ text-align: left; border-bottom: 1px solid #d9e1ec; padding: 12px 10px; vertical-align: top; }}
    th {{ background: #f5f8fc; color: #2c384d; font-size: 13px; }}
    .status {{ display: inline-block; padding: 5px 8px; border-radius: 999px; font-size: 12px; font-weight: 800; background: #fff4cc; color: #674d00; }}
    .status.Verified {{ background: #e8f7ef; color: #138a46; }}
    .status.Rejected {{ background: #fff0f0; color: #ba1a1a; }}
    .row-actions {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .danger {{ background: #ba1a1a; }}
    .danger:hover {{ background: #8f1414; }}
    @media (max-width: 780px) {{
      .bar {{ align-items: flex-start; flex-direction: column; }}
      table, thead, tbody, th, td, tr {{ display: block; }}
      thead {{ display: none; }}
      tr {{ border: 1px solid #d9e1ec; border-radius: 8px; margin-bottom: 12px; overflow: hidden; }}
      td {{ border-bottom: 1px solid #edf1f6; }}
      td::before {{ content: attr(data-label); display: block; font-weight: 800; color: #2c384d; margin-bottom: 5px; }}
    }}
  </style>
</head>
<body>{body}</body>
</html>"""


def portal_page():
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SVU Notes Membership Portal</title>
  <style>
    :root { --bg:#eef2f7; --panel:#fff; --text:#172033; --muted:#637083; --line:#d9e1ec; --primary:#1f6feb; --dark:#174ea6; --success:#138a46; --danger:#ba1a1a; }
    * { margin:0; padding:0; box-sizing:border-box; font-family:Arial, sans-serif; }
    body { min-height:100vh; background:linear-gradient(135deg,#f8fbff,var(--bg)); color:var(--text); padding:24px 14px; }
    .container { width:min(920px,100%); margin:auto; background:var(--panel); border:1px solid var(--line); border-radius:12px; box-shadow:0 18px 50px rgba(23,32,51,.12); overflow:hidden; }
    .topbar { display:flex; justify-content:space-between; gap:18px; align-items:center; padding:18px 24px; border-bottom:1px solid var(--line); background:#fbfdff; }
    .brand { font-size:20px; font-weight:800; color:var(--dark); }
    .step-pill { font-size:13px; color:var(--muted); background:#e9f2ff; padding:8px 12px; border-radius:999px; white-space:nowrap; }
    .content { padding:28px; }
    h1,h2 { margin-bottom:10px; color:#12336d; line-height:1.2; }
    h1 { font-size:clamp(28px,5vw,42px); }
    h2 { font-size:clamp(24px,4vw,32px); }
    h3 { margin:12px 0; color:#24324a; }
    p { color:var(--muted); line-height:1.6; }
    .lead { max-width:640px; margin-bottom:24px; font-size:16px; }
    .section { display:none; }
    .section.active { display:block; }
    .grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
    .field { display:flex; flex-direction:column; gap:7px; }
    label { font-size:14px; font-weight:700; color:#2c384d; }
    input,select { width:100%; padding:13px 14px; border:1px solid #c7d0dc; border-radius:8px; color:var(--text); background:#fff; font-size:15px; outline:none; }
    input:focus,select:focus { border-color:var(--primary); box-shadow:0 0 0 3px rgba(31,111,235,.14); }
    .full { grid-column:1/-1; }
    .error { display:none; margin-top:14px; padding:12px; border-radius:8px; background:#fff0f0; border:1px solid #ffc8c8; color:var(--danger); font-weight:700; }
    .actions { display:flex; gap:12px; justify-content:space-between; align-items:center; margin-top:22px; }
    button { border:0; border-radius:8px; padding:14px 18px; font-size:16px; font-weight:800; cursor:pointer; transition:background .2s; }
    .primary { background:var(--primary); color:#fff; min-width:190px; }
    .primary:hover { background:var(--dark); }
    .secondary { color:#1e365f; background:#fff; border:1px solid var(--line); }
    .subjects { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin:18px 0; }
    .subject { display:flex; align-items:flex-start; gap:12px; min-height:84px; padding:15px; border:1px solid var(--line); border-radius:8px; background:#fff; cursor:pointer; }
    .subject.selected { border-color:var(--primary); background:#f5f9ff; box-shadow:0 8px 20px rgba(31,111,235,.08); }
    .subject input { width:18px; height:18px; margin-top:2px; accent-color:var(--primary); flex:0 0 auto; }
    .subject-title { display:block; font-weight:800; color:#1d2a40; line-height:1.35; }
    .subject-price { display:block; margin-top:4px; color:var(--muted); font-size:13px; font-weight:600; }
    .price-row { display:grid; grid-template-columns:1fr auto; gap:18px; align-items:center; padding:18px; border-radius:10px; background:#e8f7ef; border:1px solid #bde8cf; margin-top:12px; }
    .price { font-size:clamp(30px,7vw,42px); font-weight:900; color:var(--success); white-space:nowrap; }
    .notice { background:#fff4cc; border:1px solid #f4d56b; color:#674d00; padding:14px; border-radius:8px; margin:18px 0; line-height:1.5; font-weight:700; }
    .payment-card { display:grid; grid-template-columns:1.2fr .8fr; gap:18px; margin-top:18px; }
    .payment-box { border:1px solid var(--line); border-radius:8px; padding:18px; background:#fbfdff; }
    .upi { display:inline-flex; padding:10px 12px; margin:10px 0; border-radius:8px; color:#11356d; background:#e9f2ff; font-weight:900; word-break:break-word; }
    .summary-list { list-style:none; display:grid; gap:10px; margin-top:10px; color:var(--muted); }
    .summary-list li { display:flex; justify-content:space-between; gap:14px; padding-bottom:10px; border-bottom:1px solid var(--line); }
    .success { text-align:center; padding:30px 10px; }
    .success-mark { width:68px; height:68px; display:grid; place-items:center; margin:0 auto 18px; border-radius:50%; background:#e8f7ef; color:var(--success); font-size:38px; font-weight:900; }
    @media (max-width:720px) { body{padding:10px}.topbar,.content{padding:18px}.topbar,.actions{flex-direction:column;align-items:stretch}.grid,.subjects,.payment-card,.price-row{grid-template-columns:1fr}.primary,.secondary{width:100%} }
  </style>
</head>
<body>
  <main class="container">
    <header class="topbar"><div class="brand">SVU Notes Membership</div><div class="step-pill" id="stepLabel">Step 1 of 4: Registration</div></header>
    <div class="content">
      <section id="register" class="section active">
        <h1>Join SVU Notes</h1><p class="lead">Register your details, choose the subjects you need, and submit your UPI payment information for verification.</p>
        <form id="registrationForm" novalidate>
          <div class="grid">
            <div class="field"><label for="fullName">Full Name</label><input id="fullName" name="fullName" type="text" placeholder="Enter your full name" required></div>
            <div class="field"><label for="rollNumber">University Roll Number</label><input id="rollNumber" name="rollNumber" type="text" placeholder="Enter roll number" required></div>
            <div class="field"><label for="semester">Semester</label><select id="semester" name="semester" required><option value="">Select semester</option><option>1st Semester</option><option>2nd Semester</option><option>3rd Semester</option><option>4th Semester</option><option>5th Semester</option><option>6th Semester</option></select></div>
            <div class="field"><label for="mobile">Mobile Number</label><input id="mobile" name="mobile" type="tel" placeholder="10-digit mobile number" pattern="[0-9]{10}" required></div>
            <div class="field full"><label for="email">Email Address</label><input id="email" name="email" type="email" placeholder="Enter email address" required></div>
          </div>
          <div id="registrationError" class="error">Please fill all fields correctly before continuing.</div>
          <div class="actions"><span></span><button class="primary" type="submit">Continue</button></div>
        </form>
      </section>
      <section id="groups" class="section">
        <h2>Select Subjects</h2><p class="lead">Pick one or more subjects. Four or more subjects automatically apply the complete bundle price.</p>
        <div class="subjects" id="subjectList">
          <label class="subject"><input type="checkbox" value="30" data-name="Supply Chain & Logistic Management"><span><span class="subject-title">Supply Chain & Logistic Management</span><span class="subject-price">Rs. 30</span></span></label>
          <label class="subject"><input type="checkbox" value="30" data-name="Compensation Management"><span><span class="subject-title">Compensation Management</span><span class="subject-price">Rs. 30</span></span></label>
          <label class="subject"><input type="checkbox" value="30" data-name="Strategic Management"><span><span class="subject-title">Strategic Management</span><span class="subject-price">Rs. 30</span></span></label>
          <label class="subject"><input type="checkbox" value="30" data-name="Indian Financial System"><span><span class="subject-title">Indian Financial System</span><span class="subject-price">Rs. 30</span></span></label>
          <label class="subject"><input type="checkbox" value="30" data-name="Business Economics"><span><span class="subject-title">Business Economics</span><span class="subject-price">Rs. 30</span></span></label>
        </div>
        <div class="price-row"><div><strong>Total Price</strong><p id="bundleNote">Select subjects to calculate the amount.</p></div><div class="price">Rs. <span id="price">0</span></div></div>
        <div id="subjectError" class="error">Please select at least one subject.</div>
        <div class="actions"><button class="secondary" type="button" onclick="goTo('register')">Back</button><button class="primary" type="button" onclick="showPayment()">Proceed to Payment</button></div>
      </section>
      <section id="payment" class="section">
        <h2>Payment Details</h2><p class="lead">Pay the displayed amount through UPI, then submit your transaction details for verification.</p>
        <div class="notice">Single Subject = Rs. 30<br>All Subjects Bundle = Rs. 100</div>
        <div class="payment-card">
          <div class="payment-box">
            <h3>Pay Using UPI</h3><p>Send the amount to this UPI ID:</p><div class="upi">YOURUPI@okaxis</div><h3>Total Amount: Rs. <span id="finalPrice">0</span></h3>
            <div class="field"><label for="transactionId">Transaction ID</label><input id="transactionId" type="text" placeholder="Enter UPI transaction ID" required></div>
            <div class="field" style="margin-top:14px;"><label for="screenshot">Upload Payment Screenshot</label><input id="screenshot" type="file" accept="image/*,.pdf" required></div>
            <div id="paymentError" class="error">Please enter the transaction ID and upload the payment screenshot.</div>
          </div>
          <div class="payment-box"><h3>Order Summary</h3><ul class="summary-list" id="summaryList"></ul></div>
        </div>
        <div class="actions"><button class="secondary" type="button" onclick="goTo('groups')">Back</button><button class="primary" type="button" onclick="submitPayment()">Submit Payment</button></div>
      </section>
      <section id="success" class="section success"><div class="success-mark">✓</div><h2>Payment Submitted Successfully</h2><p>Your payment details have been submitted for verification.</p><p>WhatsApp group joining link will be provided within 24 hours after verification.</p><br><p><strong>Support Number:</strong> +91 XXXXX XXXXX</p></section>
    </div>
  </main>
  <script>
    const steps = { register:'Step 1 of 4: Registration', groups:'Step 2 of 4: Subject Selection', payment:'Step 3 of 4: Payment', success:'Step 4 of 4: Submitted' };
    const registrationForm = document.getElementById('registrationForm');
    const registrationError = document.getElementById('registrationError');
    const subjectError = document.getElementById('subjectError');
    const paymentError = document.getElementById('paymentError');
    const price = document.getElementById('price');
    const finalPrice = document.getElementById('finalPrice');
    const bundleNote = document.getElementById('bundleNote');
    const summaryList = document.getElementById('summaryList');
    const student = {};
    function goTo(sectionId) {
      document.querySelectorAll('.section').forEach(section => section.classList.remove('active'));
      document.getElementById(sectionId).classList.add('active');
      document.getElementById('stepLabel').textContent = steps[sectionId];
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
    registrationForm.addEventListener('submit', event => {
      event.preventDefault();
      registrationError.style.display = 'none';
      if (!registrationForm.checkValidity()) { registrationError.style.display = 'block'; registrationForm.reportValidity(); return; }
      student.fullName = document.getElementById('fullName').value.trim();
      student.rollNumber = document.getElementById('rollNumber').value.trim();
      student.semester = document.getElementById('semester').value;
      student.mobile = document.getElementById('mobile').value.trim();
      student.email = document.getElementById('email').value.trim();
      goTo('groups');
    });
    document.querySelectorAll('#subjectList input[type="checkbox"]').forEach(checkbox => checkbox.addEventListener('change', calculatePrice));
    function getSelectedSubjects() { return Array.from(document.querySelectorAll('#subjectList input[type="checkbox"]:checked')); }
    function calculatePrice() {
      const selected = getSelectedSubjects();
      const count = selected.length;
      const total = count >= 4 ? 100 : count * 30;
      document.querySelectorAll('.subject').forEach(card => card.classList.toggle('selected', card.querySelector('input').checked));
      price.textContent = total;
      subjectError.style.display = 'none';
      bundleNote.textContent = count >= 4 ? 'Bundle price applied for selected subjects.' : count > 0 ? count + ' subject' + (count > 1 ? 's' : '') + ' selected.' : 'Select subjects to calculate the amount.';
    }
    function showPayment() {
      const amount = Number(price.textContent);
      if (amount === 0) { subjectError.style.display = 'block'; return; }
      finalPrice.textContent = amount;
      renderSummary();
      goTo('payment');
    }
    function renderSummary() {
      const selected = getSelectedSubjects();
      summaryList.innerHTML = '';
      selected.forEach(subject => {
        const item = document.createElement('li');
        item.innerHTML = '<span>' + subject.dataset.name + '</span><strong>Rs. 30</strong>';
        summaryList.appendChild(item);
      });
      if (selected.length >= 4) {
        const discount = document.createElement('li');
        discount.innerHTML = '<span>Bundle discount</span><strong>Applied</strong>';
        summaryList.appendChild(discount);
      }
      const total = document.createElement('li');
      total.innerHTML = '<span>Total</span><strong>Rs. ' + price.textContent + '</strong>';
      summaryList.appendChild(total);
    }
    async function submitPayment() {
      const transactionId = document.getElementById('transactionId');
      const screenshot = document.getElementById('screenshot');
      paymentError.style.display = 'none';
      if (!transactionId.value.trim() || !screenshot.files.length) { paymentError.style.display = 'block'; return; }
      const data = new FormData();
      Object.entries(student).forEach(([key, value]) => data.append(key, value));
      data.append('subjects', JSON.stringify(getSelectedSubjects().map(item => item.dataset.name)));
      data.append('amount', price.textContent);
      data.append('transactionId', transactionId.value.trim());
      data.append('screenshot', screenshot.files[0]);
      try {
        const response = await fetch('/api/submit', { method: 'POST', body: data });
        if (!response.ok) throw new Error('Submit failed');
        goTo('success');
      } catch (error) {
        paymentError.textContent = 'Submission failed. Please check the server and try again.';
        paymentError.style.display = 'block';
      }
    }
  </script>
</body>
</html>"""


class App(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self.send_html(portal_page())
        elif path == "/admin":
            if self.is_logged_in():
                self.send_html(self.admin_page())
            else:
                self.send_html(self.login_page())
        elif path.startswith("/uploads/"):
            if not self.is_logged_in():
                self.redirect("/admin")
                return
            self.send_upload(path.removeprefix("/uploads/"))
        else:
            self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/submit":
            self.handle_submit()
        elif path == "/admin/login":
            self.handle_login()
        elif path == "/admin/status":
            if not self.is_logged_in():
                self.redirect("/admin")
                return
            self.handle_status()
        elif path == "/admin/logout":
            self.handle_logout()
        else:
            self.send_error(404)

    def handle_submit(self):
        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": self.headers.get("Content-Type"),
            },
        )
        required = ["fullName", "rollNumber", "semester", "mobile", "email", "subjects", "amount", "transactionId"]
        values = {key: form.getfirst(key, "").strip() for key in required}
        file_item = form["screenshot"] if "screenshot" in form else None

        if any(not values[key] for key in required) or not file_item or not getattr(file_item, "filename", ""):
            self.send_json({"ok": False, "error": "Missing required fields"}, 400)
            return

        try:
            amount = int(values["amount"])
            subjects = json.loads(values["subjects"])
            if not isinstance(subjects, list) or amount <= 0:
                raise ValueError
        except (ValueError, json.JSONDecodeError):
            self.send_json({"ok": False, "error": "Invalid submission"}, 400)
            return

        original = Path(file_item.filename).name
        extension = Path(original).suffix.lower()[:10] or ".bin"
        saved_name = f"{int(time.time())}-{uuid.uuid4().hex}{extension}"
        with (UPLOAD_DIR / saved_name).open("wb") as output:
            shutil.copyfileobj(file_item.file, output)

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO submissions
                (full_name, roll_number, semester, mobile, email, subjects, amount, transaction_id, screenshot_file)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    values["fullName"],
                    values["rollNumber"],
                    values["semester"],
                    values["mobile"],
                    values["email"],
                    json.dumps(subjects),
                    amount,
                    values["transactionId"],
                    saved_name,
                ),
            )
            conn.commit()

        self.send_json({"ok": True})

    def handle_login(self):
        length = int(self.headers.get("Content-Length", "0"))
        fields = parse_qs(self.rfile.read(length).decode("utf-8"))
        password = fields.get("password", [""])[0]
        if secrets.compare_digest(password, ADMIN_PASSWORD):
            token = secrets.token_urlsafe(32)
            SESSIONS.add(token)
            self.send_response(303)
            self.send_header("Location", "/admin")
            self.send_header("Set-Cookie", f"session={token}; HttpOnly; SameSite=Lax; Path=/")
            self.end_headers()
        else:
            self.send_html(self.login_page("Wrong password. Please try again."), 401)

    def handle_logout(self):
        token = self.session_token()
        if token in SESSIONS:
            SESSIONS.remove(token)
        self.send_response(303)
        self.send_header("Location", "/admin")
        self.send_header("Set-Cookie", "session=; Max-Age=0; Path=/")
        self.end_headers()

    def handle_status(self):
        length = int(self.headers.get("Content-Length", "0"))
        fields = parse_qs(self.rfile.read(length).decode("utf-8"))
        submission_id = fields.get("id", [""])[0]
        status = fields.get("status", ["Pending"])[0]
        if status not in {"Pending", "Verified", "Rejected"}:
            status = "Pending"
        if submission_id.isdigit():
            update_status(int(submission_id), status)
        self.redirect("/admin")

    def login_page(self, error=""):
        error_html = f"<p style='color:#ba1a1a;font-weight:800'>{html.escape(error)}</p>" if error else ""
        return page(
            "Admin Login",
            f"""
            <div class="wrap login">
              <div class="panel">
                <div class="bar"><div class="brand">SVU Admin</div></div>
                <div class="content">
                  <h1>Admin Login</h1>
                  <p>Enter the admin password to view student submissions.</p>
                  {error_html}
                  <form method="post" action="/admin/login">
                    <label>Password</label>
                    <input type="password" name="password" placeholder="Admin password" required>
                    <button type="submit">Login</button>
                  </form>
                  <p class="muted">Default password: admin123</p>
                </div>
              </div>
            </div>
            """,
        )

    def admin_page(self):
        rows = db_rows()
        row_html = ""
        for row in rows:
            subjects = ", ".join(json.loads(row["subjects"]))
            screenshot = f"/uploads/{html.escape(row['screenshot_file'])}"
            row_html += f"""
            <tr>
              <td data-label="ID">{row['id']}</td>
              <td data-label="Student"><strong>{html.escape(row['full_name'])}</strong><br><span class="muted">{html.escape(row['roll_number'])}</span><br>{html.escape(row['semester'])}</td>
              <td data-label="Contact">{html.escape(row['mobile'])}<br>{html.escape(row['email'])}</td>
              <td data-label="Subjects">{html.escape(subjects)}</td>
              <td data-label="Amount"><strong>Rs. {row['amount']}</strong><br>{html.escape(row['transaction_id'])}</td>
              <td data-label="Screenshot"><a href="{screenshot}" target="_blank">View file</a></td>
              <td data-label="Status"><span class="status {html.escape(row['status'])}">{html.escape(row['status'])}</span></td>
              <td data-label="Actions">
                <form class="row-actions" method="post" action="/admin/status">
                  <input type="hidden" name="id" value="{row['id']}">
                  <button class="small-btn" name="status" value="Verified">Verify</button>
                  <button class="small-btn danger" name="status" value="Rejected">Reject</button>
                </form>
              </td>
              <td data-label="Date">{html.escape(row['created_at'])}</td>
            </tr>
            """
        if not row_html:
            row_html = "<tr><td colspan='9'>No submissions yet.</td></tr>"

        return page(
            "SVU Admin Dashboard",
            f"""
            <div class="wrap">
              <div class="panel">
                <div class="bar">
                  <div><div class="brand">SVU Admin Dashboard</div><p class="muted">View registrations, payments, screenshots, and verification status.</p></div>
                  <form method="post" action="/admin/logout"><button class="small-btn" type="submit">Logout</button></form>
                </div>
                <div class="content">
                  <h1>Submissions</h1>
                  <table>
                    <thead>
                      <tr><th>ID</th><th>Student</th><th>Contact</th><th>Subjects</th><th>Amount / Txn</th><th>Screenshot</th><th>Status</th><th>Actions</th><th>Date</th></tr>
                    </thead>
                    <tbody>{row_html}</tbody>
                  </table>
                </div>
              </div>
            </div>
            """,
        )

    def session_token(self):
        raw_cookie = self.headers.get("Cookie", "")
        jar = cookies.SimpleCookie(raw_cookie)
        return jar.get("session").value if "session" in jar else ""

    def is_logged_in(self):
        return self.session_token() in SESSIONS

    def send_upload(self, filename):
        safe_name = Path(filename).name
        target = UPLOAD_DIR / safe_name
        if not target.exists() or not target.is_file():
            self.send_error(404)
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(target.stat().st_size))
        self.end_headers()
        with target.open("rb") as file:
            shutil.copyfileobj(file, self.wfile)

    def send_html(self, content, status=200):
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, content, status=200):
        data = json.dumps(content).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location):
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = ThreadingHTTPServer((host, port), App)
    print(f"SVU portal running on {host}:{port}")
    print(f"Local portal: http://127.0.0.1:{port}")
    print(f"Local admin page: http://127.0.0.1:{port}/admin")
    print("Default admin password: admin123")
    server.serve_forever()
