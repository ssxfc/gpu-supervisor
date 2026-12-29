# soft real-time gpu-supervisor(by GPT)
## 关键特性

调度器（✔）
队列系统（✔）
参数系统（✔）
控制系统（✔）
可视化（✔）

✅ 调度能力
自动GPU检测
多任务并行
显存触发

✅ 任务系统
优先级队列
默认兜底
执行次数控制

✅ 动态能力
配置热更新
参数动态注入
支持扩展

✅ 安全性（核心）
非侵入式
不影响他人
不抢占资源

✅ 可视化
GPU状态监控
任务状态展示
Web 端只读查看配置，修改请编辑服务器上的 `config.yaml`


✅ UI 美化 卡片式 状态可视化

✅ 展示任务历史
每个任务：
成功次数
失败次数

✅ 低耦合 Web UI与scheduler相互独立

## ui展示
![alt text](./resources/image.png)

## Linux MMSegmentation

`scripts/train.sh` 激活 `zww_mmseg_vmamba_hmtunet` 后，在训练项目目录执行 `python ./tools/train.py`。请根据服务器修改脚本中的 Conda 路径和项目目录，并确保训练入口从环境变量 `TRAIN_CONFIG` 读取配置文件路径。下面的配置示例用于替换 `config.yaml` 中的 `default_task`。

```yaml
default_task:
  name: train_a
  script: scripts/train.sh
  repeat: 1
  args:
    conf: ./configs/example.py
```

## 查看任务失败原因

在项目根目录运行 `tail -F schedule.log` 查看下方启动命令产生的调度日志。每条 `[RUN]` 都包含独立日志路径，使用 `tail -F logs/对应文件名.log` 可以在任务运行期间查看标准输出和错误输出。

调度器在下一次轮询时报告退出状态。遇到 `[FAILED]` 时，查看该行的 GPU、退出码和日志路径，后面会附上日志末尾最多 10 行（最多读取 4 KiB）。`task_history.json` 的 `last_failure_log` 和 `last_failure_code` 保留该任务最近一次失败记录。任务日志不会自动清理。

## 启动
```
# 调度器
nohup python scheduler.py >schedule.log 2>&1 &
# web
python web/app.py

```
