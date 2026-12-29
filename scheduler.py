import subprocess
import atexit
import time
import os
import yaml
import json
import sys
from pathlib import Path
from typing import NamedTuple

CONFIG_PATH = "config.yaml"
STATE_PATH = "runtime_state.json"
HISTORY_PATH = "task_history.json"

task_history = {}

config_mtime = 0
priority_tasks = []
default_task = None
enabled = True

class Job(NamedTuple):
    proc: subprocess.Popen
    gpu: int
    name: str
    run_idx: int
    log: Path


running_jobs = []

# ===== 自动识别系统，构建正确命令 =====
def build_cmd(script, args_dict):
    # 判断是不是 Windows
    is_windows = sys.platform.startswith("win")

    # Windows：用 cmd.exe 执行 .bat 脚本
    if is_windows:
        cmd = ["cmd.exe", "/c", script]
    # Linux / macOS：用 bash 执行 .sh 脚本
    else:
        cmd = ["bash", script]

    # 追加所有参数
    for k, v in args_dict.items():
        cmd.append(f"--{k}")
        cmd.append(str(v))

    return cmd


def load_history():
    global task_history
    if os.path.exists(HISTORY_PATH):
        with open(HISTORY_PATH) as f:
            task_history = json.load(f)
    else:
        task_history = {}


def save_history():
    with open(HISTORY_PATH, "w+") as f:
        json.dump(task_history, f, indent=2)


def update_history(task_name, ret, log):
    if task_name not in task_history:
        task_history[task_name] = {
            "success": 0,
            "fail": 0,
            "last_status": "None" # -1 step
        }

    if ret == 0:
        task_history[task_name]["success"] += 1
        task_history[task_name]["last_status"] = "successful"
    else:
        task_history[task_name]["fail"] += 1
        task_history[task_name]["last_status"] = "failed"
        task_history[task_name]["last_failure_log"] = str(log)
        task_history[task_name]["last_failure_code"] = ret

    save_history()


def dump_state():
    data = {
        "running_jobs": [
            {
                "task": job.name,
                "gpu": job.gpu,
                "pid": job.proc.pid,
                "log": str(job.log),
                "status": "running" if job.proc.poll() is None else "done"
            }
            for job in running_jobs
        ]
    }
    with open(STATE_PATH, "w") as f:
        json.dump(data, f, indent=2)


# 退出时要做的事
def cleanup():
    # 清空运行状态文件，标记没有任务在运行
    with open(STATE_PATH, "w") as f:
        json.dump({"running_jobs": []}, f)

# 注册：程序退出时自动调用
atexit.register(cleanup)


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
    for t in config.get("priority_tasks", []):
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


def report_result(name, run_idx, gpu, ret, log):
    status = "FAILED" if ret else "DONE"
    print(f"[{status}] {name} #{run_idx} GPU={gpu} return={ret} log={log}", flush=True)
    if ret:
        try:
            with log.open("rb") as f:
                f.seek(max(0, f.seek(0, os.SEEK_END) - 4096))
                lines = f.read().decode("utf-8", errors="replace").splitlines()
            if lines:
                print("\n".join(lines[-10:]), flush=True)
        except OSError as exc:
            print(f"[ERROR] {exc}", flush=True)
    update_history(name, ret, log)


def clean_finished_jobs():
    global running_jobs
    new_jobs = []

    for job in running_jobs:
        ret = job.proc.poll()

        if ret is None:
            # 还在运行
            new_jobs.append(job)
        else:
            report_result(job.name, job.run_idx, job.gpu, ret, job.log)

    running_jobs = new_jobs


def get_used_gpus():
    return [job.gpu for job in running_jobs]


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
    log = Path("logs") / f"{time.time_ns()}_gpu{gpu_id}_run{run_idx}.log"
    log.parent.mkdir(exist_ok=True)
    label = f"{task['name']} #{run_idx} GPU={gpu_id}"
    print(f"[RUN] {label} log={log}", flush=True)

    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = str(gpu_id)
    env["PYTHONUNBUFFERED"] = "1"

    args = dict(task["args"])
    args["run_idx"] = run_idx
    args["gpu_id"] = gpu_id
    args["task_name"] = task["name"]

    cmd = build_cmd(task["script"], args)

    with log.open("x", encoding="utf-8") as output:
        print(f"[RUN] {label}", file=output, flush=True)
        try:
            proc = subprocess.Popen(cmd, env=env, stdout=output, stderr=subprocess.STDOUT)
        except OSError as exc:
            print(f"[START ERROR] {exc}", file=output, flush=True)
            report_result(task["name"], run_idx, gpu_id, "launch_error", log)
            return

    running_jobs.append(Job(proc, gpu_id, task["name"], run_idx, log))


# ===== 主循环 =====
if __name__ == "__main__":
    print("[INFO] Scheduler started", flush=True)
    load_history()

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
            print("[ERROR]", e, flush=True)
            time.sleep(CHECK_INTERVAL)
