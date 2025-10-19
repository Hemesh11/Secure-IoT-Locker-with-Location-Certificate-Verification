# server.py
import os, json, math, base64, datetime
from flask import Flask, request, jsonify
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

# ================= CONFIG =================
KEY_DIR = "./keys"
PRIVATE_KEY_PATH = os.path.join(KEY_DIR, "private_key.pem")
PUBLIC_KEY_PATH = os.path.join(KEY_DIR, "public_key.pem")
ALLOWED_ZONES_PATH = "./allowed_zones.json"

CERT_VALIDITY_SECONDS = 60 * 5  # 5 minutes

app = Flask(__name__)

# ================= HELPERS =================
def ensure_key_dir():
    os.makedirs(KEY_DIR, exist_ok=True)

def generate_keypair():
    ensure_key_dir()
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    with open(PRIVATE_KEY_PATH, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))
    with open(PUBLIC_KEY_PATH, "wb") as f:
        f.write(public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ))
    print("Generated new EC keypair")
    return private_key, public_key

def load_keys():
    if not (os.path.exists(PRIVATE_KEY_PATH) and os.path.exists(PUBLIC_KEY_PATH)):
        return generate_keypair()
    with open(PRIVATE_KEY_PATH, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)
    with open(PUBLIC_KEY_PATH, "rb") as f:
        public_key = serialization.load_pem_public_key(f.read())
    return private_key, public_key

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def load_allowed_zones():
    if not os.path.exists(ALLOWED_ZONES_PATH):
        default = {
            "LOCKER_001": [
                {"lat": 11.973753, "lon": 79.159135, "radius_m": 50}
            ]
        }
        with open(ALLOWED_ZONES_PATH, "w") as f:
            json.dump(default, f, indent=2)
        return default
    with open(ALLOWED_ZONES_PATH, "r") as f:
        return json.load(f)

def canonical_message(device_id, lat, lon, issued_at, valid_until):
    return f"{device_id}|{lat:.6f}|{lon:.6f}|{issued_at}|{valid_until}".encode()

def sign_certificate(private_key, message_bytes):
    signature = private_key.sign(message_bytes, ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(signature).decode()

# ================= INIT =================
private_key, public_key = load_keys()
allowed_zones = load_allowed_zones()

# ================= ROUTES =================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "time": datetime.datetime.utcnow().isoformat() + "Z"})

@app.route("/get_certificate", methods=["POST"])
def get_certificate():
    try:
        data = request.get_json(force=True)
    except:
        return jsonify({"error": "invalid_json"}), 400

    device_id, lat, lon = data.get("device_id"), data.get("latitude"), data.get("longitude")
    if not device_id or lat is None or lon is None:
        return jsonify({"error": "missing_fields"}), 400

    try:
        lat, lon = float(lat), float(lon)
    except:
        return jsonify({"error": "invalid_lat_lon"}), 400

    zones = allowed_zones.get(device_id, [])
    inside = False
    matched_zone = None
    for z in zones:
        d = haversine_m(lat, lon, z["lat"], z["lon"])
        if d <= z["radius_m"]:
            inside, matched_zone = True, z
            break

    if not inside:
        return jsonify({"error": "outside_allowed_zone"}), 403

    issued_at = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    valid_until = (datetime.datetime.utcnow() + datetime.timedelta(seconds=CERT_VALIDITY_SECONDS)).replace(microsecond=0).isoformat() + "Z"

    msg = canonical_message(device_id, lat, lon, issued_at, valid_until)
    signature = sign_certificate(private_key, msg)

    cert = {
        "device_id": device_id,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "issued_at": issued_at,
        "valid_until": valid_until,
        "signature": signature
    }
    return jsonify(cert)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)


# # server.py
# import os, json, math, base64, datetime
# from flask import Flask, request, jsonify
# from cryptography.hazmat.primitives import hashes, serialization
# from cryptography.hazmat.primitives.asymmetric import ec

# # ================= CONFIG =================
# KEY_DIR = "./keys"
# PRIVATE_KEY_PATH = os.path.join(KEY_DIR, "private_key.pem")
# PUBLIC_KEY_PATH = os.path.join(KEY_DIR, "public_key.pem")
# ALLOWED_ZONES_PATH = "./allowed_zones.json"

# CERT_VALIDITY_SECONDS = 60 * 5  # 5 minutes

# app = Flask(__name__)

# # ================= HELPERS =================
# def ensure_key_dir():
#     os.makedirs(KEY_DIR, exist_ok=True)

# def generate_keypair():
#     ensure_key_dir()
#     private_key = ec.generate_private_key(ec.SECP256R1())
#     public_key = private_key.public_key()
#     with open(PRIVATE_KEY_PATH, "wb") as f:
#         f.write(private_key.private_bytes(
#             encoding=serialization.Encoding.PEM,
#             format=serialization.PrivateFormat.TraditionalOpenSSL,
#             encryption_algorithm=serialization.NoEncryption()
#         ))
#     with open(PUBLIC_KEY_PATH, "wb") as f:
#         f.write(public_key.public_bytes(
#             encoding=serialization.Encoding.PEM,
#             format=serialization.PublicFormat.SubjectPublicKeyInfo
#         ))
#     print("Generated new EC keypair")
#     return private_key, public_key

# def load_keys():
#     if not (os.path.exists(PRIVATE_KEY_PATH) and os.path.exists(PUBLIC_KEY_PATH)):
#         return generate_keypair()
#     with open(PRIVATE_KEY_PATH, "rb") as f:
#         private_key = serialization.load_pem_private_key(f.read(), password=None)
#     with open(PUBLIC_KEY_PATH, "rb") as f:
#         public_key = serialization.load_pem_public_key(f.read())
#     return private_key, public_key

# def haversine_m(lat1, lon1, lat2, lon2):
#     R = 6371000.0
#     phi1, phi2 = math.radians(lat1), math.radians(lat2)
#     dphi = math.radians(lat2 - lat1)
#     dlambda = math.radians(lon2 - lon1)
#     a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
#     return 2 * R * math.asin(math.sqrt(a))

# def load_allowed_zones():
#     if not os.path.exists(ALLOWED_ZONES_PATH):
#         default = {
#             "LOCKER_001": [
#                 {"lat": 12.9716, "lon": 77.5946, "radius_m": 20}
#             ]
#         }
#         with open(ALLOWED_ZONES_PATH, "w") as f:
#             json.dump(default, f, indent=2)
#         return default
#     with open(ALLOWED_ZONES_PATH, "r") as f:
#         return json.load(f)

# def canonical_message(device_id, lat, lon, issued_at, valid_until):
#     return f"{device_id}|{lat:.6f}|{lon:.6f}|{issued_at}|{valid_until}".encode()

# def sign_certificate(private_key, message_bytes):
#     signature = private_key.sign(message_bytes, ec.ECDSA(hashes.SHA256()))
#     return base64.b64encode(signature).decode()

# # ================= INIT =================
# private_key, public_key = load_keys()
# allowed_zones = load_allowed_zones()

# # ================= ROUTES =================
# @app.route("/health", methods=["GET"])
# def health():
#     return jsonify({"status": "ok", "time": datetime.datetime.utcnow().isoformat() + "Z"})

# @app.route("/public_key", methods=["GET"])
# def get_public_key():
#     with open(PUBLIC_KEY_PATH, "rb") as f:
#         pem = f.read().decode()
#     return jsonify({"public_key_pem": pem})

# @app.route("/get_certificate", methods=["POST"])
# def get_certificate():
#     try:
#         data = request.get_json(force=True)
#     except:
#         return jsonify({"error": "invalid_json"}), 400

#     device_id, lat, lon = data.get("device_id"), data.get("latitude"), data.get("longitude")
#     if not device_id or lat is None or lon is None:
#         return jsonify({"error": "missing_fields"}), 400

#     try:
#         lat, lon = float(lat), float(lon)
#     except:
#         return jsonify({"error": "invalid_lat_lon"}), 400

#     # Geofence check
#     zones = allowed_zones.get(device_id, [])
#     inside = False
#     matched_zone = None
#     for z in zones:
#         d = haversine_m(lat, lon, z["lat"], z["lon"])
#         if d <= z["radius_m"]:
#             inside, matched_zone = True, z
#             break

#     if not inside:
#         return jsonify({"error": "outside_allowed_zone"}), 403

#     issued_at = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
#     valid_until = (datetime.datetime.utcnow() + datetime.timedelta(seconds=CERT_VALIDITY_SECONDS)).replace(microsecond=0).isoformat() + "Z"

#     msg = canonical_message(device_id, lat, lon, issued_at, valid_until)
#     signature = sign_certificate(private_key, msg)

#     cert = {
#         "device_id": device_id,
#         "latitude": round(lat, 6),
#         "longitude": round(lon, 6),
#         "issued_at": issued_at,
#         "valid_until": valid_until,
#         "signature": signature
#     }
#     return jsonify(cert)

# # ================= MAIN =================
# if __name__ == "__main__":
#     host, port = "0.0.0.0", 5000
#     # For now: run without TLS (HTTP). Add ssl_context for HTTPS.
#     app.run(host=host, port=port, debug=True)
