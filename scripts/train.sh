#!/usr/bin/env bash
set -eo pipefail

# 激活训练环境
source "$HOME/anaconda3/etc/profile.d/conda.sh"
conda activate zww_mmseg_vmamba_hmtunet
# export CUDA_DEVICE_ORDER=PCI_BUS_ID

# 只读取配置路径和 GPU，跳过调度器附加的任务信息。
while (( $# )); do
    (( $# >= 2 )) || { echo "缺少参数值：$1" >&2; exit 2; }
    case "$1" in
        --conf|--config) export TRAIN_CONFIG="$2" ;;
        --gpu_id)        export CUDA_VISIBLE_DEVICES="$2" ;;
        --run_idx|--task_name) ;;
        *) echo "不支持的参数：$1" >&2; exit 2 ;;
    esac
    shift 2
done

cd /home/data/ZLH-24ZWW/zww/repos/mmsegmentation
exec python ./tools/train.py
