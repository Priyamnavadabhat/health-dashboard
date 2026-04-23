from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from handler import lambda_handler

app = Flask(__name__)
CORS(app)

@app.route("/")
def index():
    return send_from_directory(".", "upTime.html")

@app.route("/uptime")
def uptime():
    res = lambda_handler({}, {})
    return jsonify(res["body"])

if __name__ == "__main__":
    app.run(port=5000)