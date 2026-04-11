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
在线配置修改


✅ UI 美化 卡片式 状态可视化

✅ 展示任务历史
每个任务：
成功次数
失败次数

✅ 低耦合 Web UI与scheduler相互独立

## ui展示
![alt text](./resources/image.png)

## 启动
```
# 调度器
nohup python scheduler.py >schedule.log 2>&1 &
# web
python web/app.py

```