#!/bin/bash

while [[ "$#" -gt 0 ]]; do
    case $1 in
        --lr) LR="$2"; shift ;;
        --run_idx) RUN="$2"; shift ;;
        --gpu_id) GPU="$2"; shift ;;
        --task_name) NAME="$2"; shift ;;
    esac
    shift
done

echo "Task=$NAME Run=$RUN GPU=$GPU LR=$LR"

python train.py --lr $LR --run_id $RUN
