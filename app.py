import hashlib
import json
import time
import os
import qrcode
import io
import base64
import barcode
from barcode.writer import ImageWriter
from flask import Flask, render_template_string, request, redirect

app = Flask(__name__)

# --- GLOBAL STORAGE FOR IMAGES (Ensures full visibility) ---
last_generated_assets = {"qr": None, "bc": None, "pid": None}

# --- BLOCKCHAIN CORE ---
class Blockchain:
    def __init__(self):
        self.chain = []
        # Create Genesis Block
        self.create_block(proof=1, previous_hash='0', data={"id": "0", "name": "Genesis", "mfg": "System"})

    def create_block(self, proof, previous_hash, data):
        block = {
            'index': len(self.chain) + 1,
            'timestamp': time.ctime(),
            'data': data,
            'previous_hash': previous_hash
        }
        self.chain.append(block)
        return block

    def get_previous_block(self):
        return self.chain[-1]

    def hash(self, block):
        # Secure SHA-256 Hashing
        encoded_block = json.dumps(block, sort_keys=True).encode()
        return hashlib.sha256(encoded_block).hexdigest()

blockchain = Blockchain()

# --- THE DESIGN (SCAN2TRUST UI) ---
CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600&display=swap');
    :root { --primary: #6366f1; --accent: #a855f7; }
    body { 
        font-family: 'Poppins', sans-serif; 
        background: radial-gradient(circle at top right, #1e1b4b, #0f172a);
        margin: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; color: white;
    }
    .platform-header { position: absolute; top: 20px; font-size: 1.5rem; font-weight: 600; letter-spacing: 2px; color: rgba(255,255,255,0.8); }
    .glass-card { 
        background: rgba(255, 255, 255, 0.03); backdrop-filter: blur(20px);
        border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 30px;
        padding: 2.5rem; width: 90%; max-width: 480px; text-align: center;
        box-shadow: 0 25px 50px rgba(0,0,0,0.5); margin-top: 60px;
    }
    .portal-toggle { display: flex; background: rgba(0,0,0,0.3); border-radius: 15px; padding: 5px; margin-bottom: 2rem; }
    .portal-toggle a { flex: 1; padding: 10px; text-decoration: none; color: #94a3b8; font-size: 0.85rem; border-radius: 10px; transition: 0.3s; }
    .portal-toggle a.active { background: var(--primary); color: white; }
    .brand-h1 { font-size: 1.8rem; font-weight: 600; margin: 0; background: linear-gradient(to right, #818cf8, #c084fc); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .tagline { font-size: 0.75rem; color: #94a3b8; letter-spacing: 1.5px; margin-bottom: 2rem; }
    #reader { width: 100%; border-radius: 20px; display: none; margin-bottom: 20px; border: 2px solid var(--primary); overflow: hidden; background: #000; }
    .scan-instruction { background: rgba(255,255,255,0.05); padding: 25px; border-radius: 20px; border: 1px dashed rgba(255,255,255,0.2); margin-bottom: 20px; cursor: pointer; }
    input[type="text"] { width: 100%; padding: 14px; margin-bottom: 15px; background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.2); border-radius: 12px; color: white; outline: none; box-sizing: border-box; }
    .btn { width: 100%; padding: 15px; border-radius: 12px; border: none; font-weight: 600; cursor: pointer; background: var(--primary); color: white; transition: 0.3s; }
    .asset-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 20px; }
    .asset-item { background: rgba(255,255,255,0.05); padding: 10px; border-radius: 15px; border: 1px solid rgba(255,255,255,0.1); }
    .asset-item img { background: white; padding: 5px; border-radius: 8px; width: 100%; height: auto; margin-top: 10px; display: block; }
    .registry-table { width: 100%; margin-top: 25px; font-size: 0.7rem; color: #94a3b8; border-collapse: collapse; text-align: left; }
    .registry-table td { padding: 6px 0; border-top: 1px solid rgba(255,255,255,0.05); }
</style>
"""

# --- USER PORTAL ---
@app.route('/')
def index():
    searched = request.args.get('searched')
    res_json = request.args.get('result')
    result = json.loads(res_json) if res_json else None
    return render_template_string(f"""
    <!DOCTYPE html>
    <html>
    <head><title>Scan2Trust</title>{CSS}<script src="https://unpkg.com/html5-qrcode"></script></head>
    <body>
        <div class="platform-header">SCAN2TRUST</div>
        <div class="glass-card">
            <div class="portal-toggle"><a href="/" class="active">User Portal</a><a href="/admin">Admin Portal</a></div>
            <h1 class="brand-h1">Verify Product</h1>
            <p class="tagline">BLOCKCHAIN POWERED AUTHENTICATION</p>
            <div id="reader"></div>
            <div class="scan-instruction" id="startScan">
                <span style="font-size: 2.5rem; display: block; margin-bottom: 10px;">📱</span>
                <span style="font-weight: 600;">Open Camera Scanner</span>
            </div>
            <form action="/verify" method="post" id="vForm">
                <input type="text" name="pid" id="pidInput" placeholder="Enter Product ID Manually">
                <div style="background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.2); padding: 12px; border-radius: 12px; margin-bottom: 15px; position: relative;">
                    <span style="font-size: 0.85rem; color: #94a3b8;">📁 Choose Image File</span>
                    <input type="file" id="fileInput" accept="image/*" style="opacity: 0; position: absolute; left: 0; top: 0; width: 100%; height: 100%; cursor: pointer;">
                </div>
                <button type="submit" class="btn">Verify Authenticity</button>
            </form>
            {f'''<div style="margin-top: 20px; padding: 15px; border-radius: 15px; border: 1px solid {'#22c55e' if result else '#ef4444'}; color: {'#22c55e' if result else '#ef4444'}; background: rgba({'34,197,94' if result else '239,68,68'}, 0.1); font-weight:600;">
                {'✅ GENUINE PRODUCT FOUND' if result else '❌ FAKE / NOT REGISTERED'}
            </div>''' if searched else ""}
        </div>
        <script>
            const scanner = new Html5Qrcode("reader");
            document.getElementById('startScan').onclick = () => {{
                document.getElementById('startScan').style.display = 'none';
                document.getElementById('reader').style.display = 'block';
                scanner.start({{ facingMode: "environment" }}, {{ fps: 10, qrbox: 250 }}, (txt) => {{
                    document.getElementById('pidInput').value = txt;
                    document.getElementById('vForm').submit();
                }}).catch(err => alert("Use 'localhost' for camera access."));
            }};
            document.getElementById('fileInput').addEventListener('change', e => {{
                scanner.scanFile(e.target.files[0], true).then(txt => {{
                    document.getElementById('pidInput').value = txt;
                    document.getElementById('vForm').submit();
                }}).catch(err => alert("No code detected."));
            }});
        </script>
    </body>
    </html>
    """)

# --- ADMIN PORTAL ---
@app.route('/admin')
def admin():
    qr = last_generated_assets['qr']; bc = last_generated_assets['bc']; pid = last_generated_assets['pid']
    assets_html = f'''
        <div class="asset-grid">
            <div class="asset-item"><span style="font-size:0.6rem; color:#a855f7; font-weight:600;">QR CODE</span><img src="data:image/png;base64,{qr}"><a href="data:image/png;base64,{qr}" download="QR_{pid}.png" style="font-size:0.65rem; color:#818cf8; text-decoration:none; font-weight:bold;">DOWNLOAD</a></div>
            <div class="asset-item"><span style="font-size:0.6rem; color:#a855f7; font-weight:600;">BARCODE</span><img src="data:image/png;base64,{bc}"><a href="data:image/png;base64,{bc}" download="BC_{pid}.png" style="font-size:0.65rem; color:#818cf8; text-decoration:none; font-weight:bold;">DOWNLOAD</a></div>
        </div>
    ''' if qr else ""
    return render_template_string(f"""
    <!DOCTYPE html>
    <html>
    <head><title>Scan2Trust Admin</title>{CSS}</head>
    <body>
        <div class="platform-header">SCAN2TRUST</div>
        <div class="glass-card">
            <div class="portal-toggle"><a href="/">User Portal</a><a href="/admin" class="active">Admin Portal</a></div>
            <h1 class="brand-h1">Admin Registry</h1>
            <p class="tagline">SECURE PRODUCT REGISTRATION</p>
            <form action="/register" method="post">
                <input type="text" name="pid" placeholder="Unique ID" required>
                <input type="text" name="name" placeholder="Product Name" required>
                <input type="text" name="mfg" placeholder="Manufacturer" required>
                <button type="submit" class="btn" style="background:white; color:#0f172a;">Generate & Save</button>
            </form>
            {assets_html}
            <div style="margin-top:25px; text-align:left;">
                <p style="font-size: 0.75rem; color: #94a3b8; font-weight: bold; margin-bottom: 8px;">🛡️ Blockchain Ledger History</p>
                <table class="registry-table">
                    {''.join([f"<tr><td>Block #{b['index']}</td><td>{b['data']['name']}</td><td>{b['timestamp'][11:19]}</td></tr>" for b in blockchain.chain[1:]])}
                </table>
            </div>
        </div>
    </body>
    </html>
    """)

@app.route('/register', methods=['POST'])
def register():
    pid = request.form['pid']
    data = {"id": pid, "name": request.form['name'], "mfg": request.form['mfg']}
    # Blockchain creation
    prev_h = blockchain.hash(blockchain.get_previous_block())
    blockchain.create_block(proof=100, previous_hash=prev_h, data=data)

    # QR and Barcode Gen
    q = qrcode.QRCode(box_size=10, border=1)
    q.add_data(pid); q.make(fit=True)
    q_img = q.make_image(fill_color="black", back_color="white")
    q_io = io.BytesIO(); q_img.save(q_io, format='PNG')
    q_b64 = base64.b64encode(q_io.getvalue()).decode()

    CODE128 = barcode.get_barcode_class('code128')
    bar = CODE128(pid, writer=ImageWriter())
    b_io = io.BytesIO(); bar.write(b_io)
    b_b64 = base64.b64encode(b_io.getvalue()).decode()

    last_generated_assets['qr'] = q_b64; last_generated_assets['bc'] = b_b64; last_generated_assets['pid'] = pid
    return redirect('/admin')

@app.route('/verify', methods=['POST'])
def verify():
    pid = request.form['pid']
    found = next((b['data'] for b in blockchain.chain if isinstance(b['data'], dict) and str(b['data']['id']) == str(pid)), None)
    return redirect(f'/?searched=True&result={json.dumps(found) if found else ""}')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)