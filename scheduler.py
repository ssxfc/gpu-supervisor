import subprocess
import time
import os
import yaml
import json

CONFIG_PATH = "config.yaml"
STATE_PATH = "runtime_state.json"

config_mtime = 0
priority_tasks = []
default_task = None
enabled = True

running_jobs = []

# ===== 工具 =====
def build_cmd(script, args_dict):
    cmd = ["bash", script]
    for k, v in args_dict.items():
        cmd.append(f"--{k}")
        cmd.append(str(v))
    return cmd


def dump_state():
    data = {
        "running_jobs": [
            {
                "task": name,
                "gpu": gpu_id,
                "pid": proc.pid,
                "status": "running" if proc.poll() is None else "done"
            }
            for proc, gpu_id, name in running_jobs
        ]
    }
    with open(STATE_PATH, "w") as f:
        json.dump(data, f, indent=2)


# ===== 配置热更新 =====
def load_config():
    global config_mtime, priority_tasks, default_task, enabled
    global MAX_JOBS, MEM_THRESHOLD, CHECK_INTERVAL

    mtime = os.path.getmtime(CONFIG_PATH)
    if mtime == config_mtime:
        return

    print("[INFO] Reload config")
    config_mtime = mtime

    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)

    enabled = config.get("enabled", True)
    MAX_JOBS = config["max_jobs"]
    MEM_THRESHOLD = config["mem_threshold"]
    CHECK_INTERVAL = config["check_interval"]

    # priority tasks
    priority_tasks.clear()
    for t in config["priority_tasks"]:
        priority_tasks.append({
            "name": t["name"],
            "script": t["script"],
            "repeat": t["repeat"],
            "current": 0,
            "args": t.get("args", {})
        })

    # default task
    global default_task
    default_task = {
        "name": config["default_task"]["name"],
        "script": config["default_task"]["script"],
        "repeat": config["default_task"]["repeat"],
        "current": 0,
        "args": config["default_task"].get("args", {})
    }


# ===== GPU =====
def get_gpu_free_memory():
    result = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,nounits,noheader"]
    )
    return [int(x) for x in result.decode().strip().split("\n")]


def clean_finished_jobs():
    global running_jobs
    new_jobs = []
    for proc, gpu_id, name in running_jobs:
        if proc.poll() is None:
            new_jobs.append((proc, gpu_id, name))
        else:
            print(f"[DONE] {name} on GPU {gpu_id}")
    running_jobs = new_jobs


def get_used_gpus():
    return [gpu_id for _, gpu_id, _ in running_jobs]


# ===== 调度 =====
def get_next_task():
    for task in priority_tasks:
        if task["current"] < task["repeat"]:
            task["current"] += 1
            return task, task["current"]

    if default_task["current"] < default_task["repeat"]:
        default_task["current"] += 1
        return default_task, default_task["current"]

    return None, None


def launch_job(task, gpu_id, run_idx):
    print(f"[RUN] {task['name']} #{run_idx} on GPU {gpu_id}")

    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = str(gpu_id)

    args = dict(task["args"])
    args["run_idx"] = run_idx
    args["gpu_id"] = gpu_id
    args["task_name"] = task["name"]

    cmd = build_cmd(task["script"], args)

    proc = subprocess.Popen(cmd, env=env)

    running_jobs.append((proc, gpu_id, task["name"]))


# ===== 主循环 =====
if __name__ == "__main__":
    print("[INFO] Scheduler started")

    while True:
        try:
            load_config()
            clean_finished_jobs()
            dump_state()

            if not enabled:
                print("[INFO] Scheduler paused")
                time.sleep(CHECK_INTERVAL)
                continue

            if len(running_jobs) >= MAX_JOBS:
                time.sleep(CHECK_INTERVAL)
                continue

            free_mem_list = get_gpu_free_memory()
            used_gpus = get_used_gpus()

            for gpu_id, free_mem in enumerate(free_mem_list):

                if len(running_jobs) >= MAX_JOBS:
                    break

                if gpu_id in used_gpus:
                    continue

                if free_mem > MEM_THRESHOLD:
                    task, run_idx = get_next_task()

                    if task is None:
                        break

                    launch_job(task, gpu_id, run_idx)

            time.sleep(CHECK_INTERVAL)

        except Exception as e:
            print("[ERROR]", e)
            time.sleep(CHECK_INTERVAL)
