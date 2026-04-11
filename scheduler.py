import subprocess
import atexit
import time
import os
import yaml
import json

CONFIG_PATH = "config.yaml"
STATE_PATH = "runtime_state.json"
HISTORY_PATH = "task_history.json"

task_history = {}

config_mtime = 0
priority_tasks = []
default_task = None
enabled = True

running_jobs = []

# ===== 工具 =====
import sys  # 记得在文件顶部加上这一行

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


def update_history(task_name, ret):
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

    save_history()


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


def clean_finished_jobs():
    global running_jobs
    new_jobs = []

    for proc, gpu_id, name in running_jobs:
        ret = proc.poll()

        if ret is None:
            # 还在运行
            new_jobs.append((proc, gpu_id, name))
        else:
            # 任务刚结束
            print(f"[DONE] {name} on GPU {gpu_id}, return={ret}")

            # 👇 在这里记录成功/失败
            update_history(name, ret)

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

    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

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
