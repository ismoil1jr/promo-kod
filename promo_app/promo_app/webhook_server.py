from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/sms-status", methods=["POST"])
def sms_status():
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data"}), 400
    
    print("Received SMS status:", data)
    
    # Shu yerda xabar holatini faylga yoki bazaga yozishingiz mumkin
    # Masalan:
    import json
    with open("status_log.json", "a") as f:
        f.write(json.dumps(data) + "\n")
    
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
