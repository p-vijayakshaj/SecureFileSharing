import os
import json
import hashlib
from flask import Flask, request, render_template_string, redirect, session, send_file
from cryptography.fernet import Fernet
import tempfile

app = Flask(__name__)
app.secret_key = "super_secret_key"

# -------------------------------
# FILES
# -------------------------------
ALLOWED_IP_FILE = "allowed_ips.txt"
USER_PASS_FILE = "user_password.txt"
ADMIN_PASS_FILE = "admin_password.txt"
BLOCKCHAIN_FILE = "blockchain.json"
UPLOAD_FOLDER = "uploads"

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# -------------------------------
# HELPERS
# -------------------------------
def load_lines(fname):
    if not os.path.exists(fname):
        return []
    return [line.strip() for line in open(fname).readlines()]

def save_lines(fname, lines):
    with open(fname, "w") as f:
        f.write("\n".join(lines))

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

def check_password(p, hashed):
    return hash_password(p) == hashed

# -------------------------------
# BLOCKCHAIN
# -------------------------------
class Block:
    def __init__(self, index, data, prev_hash):
        self.index = index
        self.data = data
        self.prev_hash = prev_hash
        self.hash = self.compute_hash()

    def compute_hash(self):
        s = json.dumps({"index": self.index, "data": self.data, "prev_hash": self.prev_hash}, sort_keys=True)
        return hashlib.sha256(s.encode()).hexdigest()

class Blockchain:
    def __init__(self):
        if os.path.exists(BLOCKCHAIN_FILE):
            self.load_chain()
        else:
            self.chain = []
            self.create_genesis()

    def create_genesis(self):
        g = Block(0, "Genesis Block", "0")
        self.chain.append(g)
        self.save_chain()

    def add_log(self, data):
        prev = self.chain[-1]
        new = Block(prev.index + 1, data, prev.hash)
        self.chain.append(new)
        self.save_chain()

    def save_chain(self):
        json.dump([b.__dict__ for b in self.chain], open(BLOCKCHAIN_FILE, "w"), indent=4)

    def load_chain(self):
        raw = json.load(open(BLOCKCHAIN_FILE))
        self.chain = []
        for b in raw:
            blk = Block(b["index"], b["data"], b["prev_hash"])
            blk.hash = b["hash"]
            self.chain.append(blk)

blockchain = Blockchain()

# -------------------------------
# ENCRYPTION KEY
# -------------------------------
if not os.path.exists("file_key.key"):
    k = Fernet.generate_key()
    open("file_key.key", "wb").write(k)
else:
    k = open("file_key.key", "rb").read()

cipher = Fernet(k)

# -------------------------------
# HTML TEMPLATES
# -------------------------------
LOGIN_PAGE = """
<!DOCTYPE html>
<html lang='en'>
<head>
    <meta charset='UTF-8'>
    <title>Neon Vault • User Login</title>
    <link rel='preconnect' href='https://fonts.googleapis.com'>
    <link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>
    <link href='https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600&display=swap' rel='stylesheet'>
    <style>
        :root {
            --bg: #05051a;
            --panel: rgba(15, 15, 40, 0.9);
            --accent: #ff39c6;
            --accent-2: #00f5ff;
            --text: #f1f1ff;
            --glow: 0 0 25px rgba(255, 57, 198, 0.5);
        }
        * { box-sizing: border-box; font-family: 'Space Grotesk', sans-serif; }
        body {
            margin: 0;
            min-height: 100vh;
            background: radial-gradient(circle at top, rgba(255, 57, 198, 0.15), transparent 50%),
                        radial-gradient(circle at 20% 20%, rgba(0, 245, 255, 0.2), transparent 45%),
                        var(--bg);
            color: var(--text);
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
        }
        .orbs::before,
        .orbs::after {
            content: '';
            position: absolute;
            width: 450px;
            height: 450px;
            border-radius: 50%;
            filter: blur(90px);
            opacity: 0.4;
            animation: float 12s ease-in-out infinite alternate;
        }
        .orbs::before { background: var(--accent); top: -100px; left: -150px; }
        .orbs::after { background: var(--accent-2); bottom: -120px; right: -80px; animation-delay: 3s; }
        @keyframes float { to { transform: translate3d(50px, 30px, 0) scale(1.05); } }
        .panel {
            position: relative;
            background: var(--panel);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 24px;
            padding: 48px;
            width: min(420px, 90vw);
            box-shadow: var(--glow);
            z-index: 2;
        }
        h1 {
            margin-top: 0;
            font-size: 2.4rem;
            letter-spacing: 1px;
        }
        p { opacity: 0.8; margin-bottom: 32px; }
        form { display: flex; flex-direction: column; gap: 18px; }
        input {
            padding: 14px 16px;
            border-radius: 12px;
            border: 1px solid rgba(255, 255, 255, 0.2);
            background: rgba(5, 5, 30, 0.8);
            color: var(--text);
            font-size: 1rem;
        }
        button {
            border: none;
            padding: 14px;
            border-radius: 12px;
            font-size: 1.05rem;
            font-weight: 600;
            color: #05051a;
            background: linear-gradient(120deg, var(--accent), var(--accent-2));
            cursor: pointer;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
            box-shadow: 0 15px 35px rgba(0, 0, 0, 0.35);
        }
        button:hover { transform: translateY(-2px) scale(1.01); }
        .floating-tag {
            position: absolute;
            top: 24px;
            right: 32px;
            font-size: 0.8rem;
            letter-spacing: 4px;
            text-transform: uppercase;
            color: rgba(255, 255, 255, 0.45);
        }
    </style>
</head>
<body>
    <div class='orbs'></div>
    <div class='panel'>
        <span class='floating-tag'>user</span>
        <h1>Neon Vault Login</h1>
        <p>Enter the secret phrase to step into the encrypted lounge.</p>
        <form method='POST'>
            <input type='password' name='password' placeholder='Super secret password'>
            <button type='submit'>Enter Portal</button>
        </form>
    </div>
</body>
</html>
"""

SET_USER_PASSWORD = """
<!DOCTYPE html>
<html lang='en'>
<head>
    <meta charset='UTF-8'>
    <title>Neon Vault • First-Time Setup</title>
    <link rel='preconnect' href='https://fonts.googleapis.com'>
    <link href='https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600&display=swap' rel='stylesheet'>
    <style>
        body {
            margin: 0;
            min-height: 100vh;
            background: radial-gradient(circle at top right, rgba(0, 245, 255, 0.25), transparent 60%),
                        radial-gradient(circle at 15% 20%, rgba(255, 57, 198, 0.2), transparent 45%),
                        #040312;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #f1f1ff;
            font-family: 'Space Grotesk', sans-serif;
            overflow: hidden;
        }
        .grid {
            position: absolute;
            inset: 0;
            background: linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px),
                        linear-gradient(0deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
            background-size: 40px 40px;
            opacity: 0.4;
            animation: drift 20s linear infinite;
        }
        @keyframes drift { to { transform: translate3d(20px, 40px, 0); } }
        .card {
            position: relative;
            width: min(460px, 90vw);
            padding: 54px 48px;
            border-radius: 28px;
            background: rgba(10, 10, 35, 0.85);
            border: 1px solid rgba(255, 255, 255, 0.08);
            box-shadow: 0 30px 80px rgba(0, 0, 0, 0.65);
            z-index: 2;
        }
        h1 { margin: 0 0 12px; font-size: 2.2rem; }
        p { margin: 0 0 30px; opacity: 0.8; }
        form { display: flex; flex-direction: column; gap: 16px; }
        input, button {
            padding: 16px;
            border-radius: 14px;
            border: none;
            font-size: 1rem;
        }
        input {
            background: rgba(255, 255, 255, 0.06);
            color: #fff;
        }
        button {
            font-weight: 600;
            cursor: pointer;
            color: #05051a;
            background: linear-gradient(120deg, #d345fc, #00f5ff);
            box-shadow: 0 10px 25px rgba(0, 245, 255, 0.25);
        }
    </style>
</head>
<body>
    <div class='grid'></div>
    <div class='card'>
        <h1>Initialize Vault</h1>
        <p>Drop a fresh passphrase to boot up this node of the cyber vault.</p>
        <form method='POST'>
            <input type='password' name='password' placeholder='Define your master key'>
            <button type='submit'>Save &amp; Enter</button>
        </form>
    </div>
</body>
</html>
"""

ADMIN_LOGIN_PAGE = """
<!DOCTYPE html>
<html lang='en'>
<head>
    <meta charset='UTF-8'>
    <title>Neon Vault • Admin Login</title>
    <link href='https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600&display=swap' rel='stylesheet'>
    <style>
        body {
            margin: 0;
            min-height: 100vh;
            background: radial-gradient(circle at center, rgba(0, 245, 255, 0.2), transparent 50%),
                        #030310;
            display: grid;
            place-items: center;
            color: #f6f6ff;
            font-family: 'Space Grotesk', sans-serif;
        }
        .terminal {
            width: min(500px, 92vw);
            padding: 40px;
            border-radius: 24px;
            background: linear-gradient(135deg, rgba(10, 10, 45, 0.95), rgba(5, 5, 20, 0.95));
            border: 1px solid rgba(255, 255, 255, 0.09);
            box-shadow: 0 35px 80px rgba(0, 0, 0, 0.7);
            position: relative;
        }
        .terminal::after {
            content: 'admin core';
            position: absolute;
            top: 18px;
            right: 24px;
            font-size: 0.75rem;
            letter-spacing: 5px;
            text-transform: uppercase;
            opacity: 0.4;
        }
        h1 { margin: 0 0 10px; font-size: 2.3rem; }
        span {
            display: inline-block;
            margin-bottom: 28px;
            opacity: 0.7;
        }
        form { display: flex; flex-direction: column; gap: 18px; }
        input {
            padding: 15px;
            border-radius: 14px;
            border: 1px solid rgba(255, 255, 255, 0.25);
            background: rgba(3, 3, 30, 0.65);
            color: #fff;
        }
        button {
            padding: 16px;
            border-radius: 14px;
            border: none;
            font-size: 1.05rem;
            font-weight: 600;
            background: linear-gradient(115deg, #14ffe9, #ff00e0);
            color: #030310;
            cursor: pointer;
            box-shadow: 0 18px 35px rgba(255, 0, 224, 0.35);
        }
    </style>
</head>
<body>
    <div class='terminal'>
        <h1>Admin Command Deck</h1>
        <span>Slide in the quantum key to unlock every lever.</span>
        <form method='POST'>
            <input type='password' name='password' placeholder='Admin passphrase'>
            <button type='submit'>Jack In</button>
        </form>
    </div>
</body>
</html>
"""

USER_PAGE = """
<!DOCTYPE html>
<html lang='en'>
<head>
    <meta charset='UTF-8'>
    <title>Neon Vault • User Console</title>
    <link href='https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600&display=swap' rel='stylesheet'>
    <style>
        body {
            margin: 0;
            min-height: 100vh;
            background: radial-gradient(circle at 15% 20%, rgba(255, 57, 198, 0.25), transparent 45%),
                        radial-gradient(circle at 80% 10%, rgba(0, 245, 255, 0.18), transparent 55%),
                        #050510;
            color: #fbfbff;
            font-family: 'Space Grotesk', sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 60px 20px;
        }
        .console {
            width: min(900px, 100%);
            background: rgba(8, 8, 35, 0.9);
            border-radius: 32px;
            padding: 50px;
            border: 1px solid rgba(255, 255, 255, 0.08);
            box-shadow: 0 35px 80px rgba(0, 0, 0, 0.7);
            position: relative;
        }
        .console::before {
            content: '';
            position: absolute;
            inset: 20px;
            border-radius: 28px;
            border: 1px dashed rgba(255, 255, 255, 0.08);
            pointer-events: none;
        }
        h1 { margin: 0 0 6px; font-size: 2.7rem; }
        p { margin: 0 0 32px; opacity: 0.7; }
        form {
            display: flex;
            flex-wrap: wrap;
            gap: 18px;
            align-items: center;
        }
        input {
            flex: 1;
            min-width: 240px;
            padding: 16px;
            border-radius: 16px;
            border: none;
            font-size: 1rem;
            background: rgba(255, 255, 255, 0.08);
            color: #fff;
        }
        button {
            padding: 16px 30px;
            border-radius: 16px;
            border: none;
            font-size: 1.05rem;
            font-weight: 600;
            background: linear-gradient(120deg, #f5f7a1, #00e7ff);
            color: #050510;
            cursor: pointer;
        }
        a {
            margin-top: 28px;
            display: inline-block;
            color: #00e7ff;
            text-decoration: none;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class='console'>
        <h1>Welcome back, Operator.</h1>
        <p>Summon any encrypted artifact – the vault will decrypt on the fly.</p>
        <form method='POST' action='/download'>
            <input name='filename' placeholder='Type filename e.g. secrets.pdf.enc'>
            <button type='submit'>Beam It Down</button>
        </form>
        <a href='/logout'>Sign out of the matrix</a>
    </div>
</body>
</html>
"""

ADMIN_PAGE = """
<!DOCTYPE html>
<html lang='en'>
<head>
    <meta charset='UTF-8'>
    <title>Neon Vault • Admin Control</title>
    <link href='https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600&display=swap' rel='stylesheet'>
    <style>
        body {
            margin: 0;
            min-height: 100vh;
            background: radial-gradient(circle at 20% 20%, rgba(255, 57, 198, 0.3), transparent 40%),
                        radial-gradient(circle at 80% 0%, rgba(0, 245, 255, 0.25), transparent 50%),
                        #020205;
            color: #f8f8ff;
            font-family: 'Space Grotesk', sans-serif;
            padding: 60px 30px 90px;
        }
        .layout { max-width: 1200px; margin: 0 auto; }
        header {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 20px;
            margin-bottom: 40px;
        }
        h1 { margin: 0; font-size: 3rem; }
        .badge {
            padding: 10px 20px;
            border-radius: 999px;
            border: 1px solid rgba(255, 255, 255, 0.2);
            text-transform: uppercase;
            letter-spacing: 2px;
            font-size: 0.78rem;
            opacity: 0.75;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
            gap: 28px;
        }
        .card {
            background: rgba(7, 7, 25, 0.92);
            border-radius: 26px;
            padding: 28px;
            border: 1px solid rgba(255, 255, 255, 0.06);
            box-shadow: 0 25px 60px rgba(0, 0, 0, 0.6);
        }
        .card h2 { margin-top: 0; }
        form {
            display: flex;
            flex-direction: column;
            gap: 14px;
            margin-top: 14px;
        }
        input, button {
            padding: 14px;
            border-radius: 14px;
            border: none;
            font-size: 1rem;
        }
        input {
            background: rgba(255, 255, 255, 0.08);
            color: #fff;
        }
        button {
            font-weight: 600;
            cursor: pointer;
            color: #050510;
            background: linear-gradient(115deg, #ff39c6, #00f5ff);
            box-shadow: 0 12px 25px rgba(0, 0, 0, 0.35);
        }
        .data-view {
            background: rgba(0, 0, 0, 0.4);
            border-radius: 18px;
            padding: 18px;
            font-family: 'Fira Code', monospace;
            font-size: 0.92rem;
            max-height: 220px;
            overflow: auto;
            border: 1px solid rgba(255, 255, 255, 0.05);
        }
        .logout {
            margin-top: 40px;
            display: inline-block;
            text-decoration: none;
            color: #00f5ff;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class='layout'>
        <header>
            <div>
                <p class='badge'>administrator node</p>
                <h1>Control Nexus</h1>
                <p>Encrypt, decrypt, whitelist IPs, mutate passwords, and audit the blockchain feed.</p>
            </div>
            <a class='logout' href='/logout'>Log out</a>
        </header>
        <div class='grid'>
            <div class='card'>
                <h2>Encrypt / Decrypt Upload</h2>
                <form method='POST' enctype='multipart/form-data' action='/admin-upload'>
                    <input type='file' name='file'>
                    <button type='submit'>Process Artifact</button>
                </form>
            </div>
            <div class='card'>
                <h2>Allow New IP</h2>
                <form method='POST' action='/add-ip'>
                    <input name='ip' placeholder='e.g. 10.0.0.42'>
                    <button type='submit'>Whitelist</button>
                </form>
                <h2 style='margin-top:32px;'>Remove IP</h2>
                <form method='POST' action='/remove-ip'>
                    <input name='ip' placeholder='IP to drop'>
                    <button type='submit'>Blacklist</button>
                </form>
            </div>
            <div class='card'>
                <h2>Rotate User Password</h2>
                <form method='POST' action='/change-user-pass'>
                    <input type='password' name='newpass' placeholder='Fresh user key'>
                    <button type='submit'>Update User</button>
                </form>
                <h2 style='margin-top:32px;'>Rotate Admin Password</h2>
                <form method='POST' action='/change-admin-pass'>
                    <input type='password' name='newpass' placeholder='New admin key'>
                    <button type='submit'>Update Admin</button>
                </form>
            </div>
            <div class='card'>
                <h2>Allowed IPs</h2>
                <pre class='data-view'>{{ips}}</pre>
            </div>
            <div class='card' style='grid-column: span 2;'>
                <h2>Blockchain Activity Feed</h2>
                <pre class='data-view'>{{logs}}</pre>
            </div>
        </div>
    </div>
</body>
</html>
"""

# -------------------------------
# IP CHECK
# -------------------------------
def ip_allowed(ip):
    allowed = load_lines(ALLOWED_IP_FILE)
    return ip in allowed or ip == "127.0.0.1"

@app.before_request
def restrict_ip():
    open_paths = ["/admin-login", "/login", "/set-user-password"]
    admin_paths = ["/admin", "/admin-upload", "/add-ip", "/remove-ip", "/change-user-pass", "/change-admin-pass"]

    path = request.path
    ip = request.remote_addr

    if path in open_paths or path.startswith("/static"):
        return

    if path in admin_paths:
        if "admin" not in session:
            return redirect("/admin-login")
        return

    if not ip_allowed(ip):
        return "Access Denied: Your IP is not allowed."

# -------------------------------
# ROUTES
# -------------------------------
@app.route("/set-user-password", methods=["GET", "POST"])
def set_user_password():
    if os.path.exists(USER_PASS_FILE):
        return redirect("/login")

    if request.method == "POST":
        pw = request.form["password"]
        open(USER_PASS_FILE, "w").write(hash_password(pw))
        return redirect("/login")

    return SET_USER_PASSWORD

@app.route("/login", methods=["GET", "POST"])
def login():
    if not os.path.exists(USER_PASS_FILE):
        return redirect("/set-user-password")

    if request.method == "POST":
        pw = request.form["password"]
        saved = open(USER_PASS_FILE).read().strip()
        if check_password(pw, saved):
            session["user"] = True
            return redirect("/")
        return "Wrong Password"

    return LOGIN_PAGE

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        pw = request.form["password"]
        saved = open(ADMIN_PASS_FILE).read().strip()
        if check_password(pw, saved):
            session["admin"] = True
            return redirect("/admin")
        return "Wrong Password"

    return ADMIN_LOGIN_PAGE

@app.route("/admin")
def admin_panel():
    ips = "\n".join(load_lines(ALLOWED_IP_FILE))
    logs = "\n".join([f"Block {b.index}: {b.data}" for b in blockchain.chain])
    return render_template_string(ADMIN_PAGE, ips=ips, logs=logs)

@app.route("/admin-upload", methods=["POST"])
def admin_upload():
    file = request.files["file"]
    name = file.filename
    data = file.read()

    if name.endswith(".enc"):
        dec = cipher.decrypt(data)
        out = name.replace(".enc", "_decrypted")
        open(os.path.join(UPLOAD_FOLDER, out), "wb").write(dec)
        blockchain.add_log({"file": name, "action": "decrypt"})
        return "Decrypted: " + out

    enc = cipher.encrypt(data)
    out = name + ".enc"
    open(os.path.join(UPLOAD_FOLDER, out), "wb").write(enc)
    blockchain.add_log({"file": name, "action": "encrypt"})
    return "Encrypted: " + out

@app.route("/add-ip", methods=["POST"])
def add_ip():
    ip = request.form["ip"]
    ips = load_lines(ALLOWED_IP_FILE)
    if ip not in ips:
        ips.append(ip)
    save_lines(ALLOWED_IP_FILE, ips)
    return redirect("/admin")

@app.route("/remove-ip", methods=["POST"])
def remove_ip():
    ip = request.form["ip"]
    ips = load_lines(ALLOWED_IP_FILE)
    if ip in ips:
        ips.remove(ip)
    save_lines(ALLOWED_IP_FILE, ips)
    return redirect("/admin")

@app.route("/change-user-pass", methods=["POST"])
def change_user_pass():
    new = request.form["newpass"]
    open(USER_PASS_FILE, "w").write(hash_password(new))
    return redirect("/admin")

@app.route("/change-admin-pass", methods=["POST"])
def change_admin_pass():
    new = request.form["newpass"]
    open(ADMIN_PASS_FILE, "w").write(hash_password(new))
    return redirect("/admin")

@app.route("/")
def home():
    if "user" not in session:
        return redirect("/login")
    return USER_PAGE

# -------------------------------
# DOWNLOAD – AUTO DECRYPT
# -------------------------------
@app.route("/download", methods=["POST"])
def download():
    name = request.form["filename"]
    path = os.path.join(UPLOAD_FOLDER, name)

    if not os.path.exists(path):
        return "File not found"

    # If encrypted → decrypt automatically
    if name.endswith(".enc"):
        encrypted = open(path, "rb").read()

        try:
            decrypted = cipher.decrypt(encrypted)
        except:
            return "Decryption failed (wrong or corrupted file)"

        real_name = name.replace(".enc", "")

        # Create temporary decrypted file
        temp = tempfile.NamedTemporaryFile(delete=False)
        temp.write(decrypted)
        temp.close()

        blockchain.add_log({"file": real_name, "action": "auto-decrypt-download"})

        # Send decrypted file
        return send_file(temp.name, as_attachment=True, download_name=real_name)

    # Normal file download
    blockchain.add_log({"file": name, "action": "download"})
    return send_file(path, as_attachment=True)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# -------------------------------
# FIRST TIME ADMIN PASSWORD
# -------------------------------
if not os.path.exists(ADMIN_PASS_FILE):
    open(ADMIN_PASS_FILE, "w").write(hash_password("admin123"))

# -------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
