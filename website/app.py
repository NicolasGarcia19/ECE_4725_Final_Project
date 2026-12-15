# Flask server that passes messages between the website and Pi
from flask import Flask, render_template, jsonify, request
from gpiozero import LED
from gpiozero import OutputDevice
from pathlib import Path
import socket
import threading
import time
import json

app = Flask(__name__)

# LED numberings
#yellow = LED(5)
#green = LED(19)
#red = LED(6)
#blue = LED(13)

# Motor
# motor = OutputDevice(26)

#mood_leds = {
#    "hello": yellow,
#    "love": red,
#    "miss": blue,
#    "proud": green
#}

recieved_messages = []
next_id = 1 # every message should a get unique increasing id, prevents showing the same message twice
messages_lock = threading.Lock() # lock to use one thread at a time

def add_message(kind, value, sender):
    global next_id
    with messages_lock:
        recieved_messages.append({"id": next_id, "type": kind, "value": value,
        "from": sender, "time": time.time()})
        next_id += 1

def pi_listener():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    server.bind(("127.0.0.1", 5003))
    server.listen(5)
    
    print("Listening for PiTFT on 5003...")
    
    with server:
        while True:
            conn, addr = server.accept()         
            with conn, conn.makefile("r", encoding="utf-8") as f:
                msg = f.readline().strip() 
                if msg:
                    print("From PiTFT:", msg)
                    try:
                        data = json.loads(msg)
                        add_message(data["type"], data["value"], "pi")
                        if data["type"] == "drawing":
                            save_drawing(data["value"])
                    except (json.JSONDecodeError, KeyError) as e:
                        print("Bad message from PiTFT:", msg, e)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/led/on", methods=["POST"])
def turn_led_on():
    mood = request.get_json().get("mood")
#    led = mood_leds.get(mood)
#    if led is None:
#        return jsonify({"error": "unknown mood"}), 400

#    led.on()
    send_to_pitft(mood)
    add_message("mood", mood, "phone")

    return jsonify({"status": "on", "mood": mood})

# fetch new messages that have arrived after a specific message ID
@app.route("/messages")
def get_messages():
    #reads the number the browser puts in the URL and stores in after
    after = int(request.args.get("after", 0))
    with messages_lock:
        new = [m for m in recieved_messages if m["id"] > after] #only keeping messages whose id is greater than the after number
    return jsonify(new)

@app.route("/drawing",methods = ["POST"])
def send_drawing():
    payload = request.get_json()
    if not payload or payload.get("type") != "drawing":
        return jsonify ({"error": "bad drawing"}), 400
    if send_to_pitft(json.dumps(payload)):
        return jsonify({"status": "sent"})
    return jsonify({"error": "pi not reachable"}), 502

@app.route("/hug", methods=["POST"])
def send_hug():
    payload = request.get_json()
    if not payload or payload.get("type") != "hug":
        return jsonify({"error": "bad hug"}), 400
    if send_to_pitft(json.dumps(payload)):
        return jsonify({"status": "sent"})
    return jsonify({"error": "pi not reachable"}), 502
    
# the website cleared a notification, so tell the piTFT it was received
@app.route("/seen", methods=["POST"])
def send_seen():
    value = (request.get_json() or {}).get("value")
    if value not in ("hello", "love", "miss", "proud", "drawing", "hug"):
        return jsonify({"error": "bad seen"}), 400
    if send_to_pitft(json.dumps({"type": "seen", "value": value})):
        return jsonify({"status": "sent"})
    return jsonify({"error": "pi not reachable"}), 502

def send_to_pitft(message):
    HOST = '127.0.0.1'
    PORT = 5001

    try:
        with socket.create_connection((HOST, PORT), timeout=2) as client:
            client.sendall((message + '\n').encode('utf-8'))

        print("Sent to PiTFT:", message[:80])
        return True

    except OSError as e:
        print("TCP communication error:", e)
        return False

# setting up the file for archived drawings
ARCHIVE_FILE = Path(__file__).parent / "drawings.jsonl"
archive_lock = threading.Lock()

def save_drawing(drawing):
    entry = {"value": drawing}
    try:
        with archive_lock, open(ARCHIVE_FILE, "a", encoding="utf-8") as x:
            x.write(json.dumps(entry) + "\n")
    except OSError as e:
        print("Couldn't save drawing:", e)

# saving archived drawings
@app.route("/archive")
def get_archive():
    if not ARCHIVE_FILE.exists():
        return jsonify([])
    with archive_lock, open(ARCHIVE_FILE, encoding="utf-8") as f:
        drawings = [json.loads(line) for line in f if line.strip()]
    return jsonify(drawings[::-1])

if __name__ == "__main__":
    # use_reloader=False: stops Flask from starting the file twice,
    # which would try to open the port 5003 listener twice
    threading.Thread(target = pi_listener, daemon = True).start()
    app.run(host="0.0.0.0", port=5002, debug=True, use_reloader=False)
