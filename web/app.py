from flask import Flask, jsonify, request, render_template
import subprocess
import yaml
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

app = Flask(__name__)

CONFIG_PATH = ROOT_DIR / "config.yaml"
STATE_PATH = ROOT_DIR / "runtime_state.json"
HISTORY_PATH = ROOT_DIR / "task_history.json"

@app.route("/history")
def history():
    if not os.path.exists(HISTORY_PATH):
        return jsonify({})
    
    with open(HISTORY_PATH) as f:
        return jsonify(json.load(f))

# ===== GPU =====
def get_gpu_status():
    result = subprocess.check_output([
        "nvidia-smi",
        "--query-gpu=index,memory.free,memory.used,utilization.gpu",
        "--format=csv,nounits,noheader"
    ])

    gpus = []
    for line in result.decode().strip().split("\n"):
        idx, free, used, util = line.split(", ")
        gpus.append({
            "gpu": int(idx),
            "free_mem": int(free),
            "used_mem": int(used),
            "util": int(util)
        })
    return gpus


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/gpu")
def gpu():
    return jsonify(get_gpu_status())


@app.route("/jobs")
def jobs():
    if not os.path.exists(STATE_PATH):
        return jsonify([])

    with open(STATE_PATH) as f:
        return jsonify(json.load(f))


@app.route("/config", methods=["GET"])
def get_config():
    with open(CONFIG_PATH) as f:
        return jsonify(yaml.safe_load(f))


@app.route("/config", methods=["POST"])
def update_config():
    data = request.json
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(data, f)
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)