@echo off
setlocal

cd /d "%~dp0"
:: ===== 激活conda =====
call D:\Software\Anaconda3-2024.06-1-Windows-x86_64\Scripts\activate.bat plpl

:: ===== 参数解析（你的原逻辑）=====
set LR=
set RUN=
set GPU=
set NAME=

:parse
if "%~1"=="" goto endparse

if "%~1"=="--lr" (
    set LR=%~2
    shift
) else if "%~1"=="--run_idx" (
    set RUN=%~2
    shift
) else if "%~1"=="--gpu_id" (
    set GPU=%~2
    shift
) else if "%~1"=="--task_name" (
    set NAME=%~2
    shift
)

shift
goto parse

:endparse

echo Task=%NAME% Run=%RUN% GPU=%GPU% LR=%LR%

set CUDA_VISIBLE_DEVICES=%GPU%

python "%~dp0..\prj\demo.py" --lr %LR% --run_idx %RUN% --gpu_id %GPU% --task_name %NAME%

endlocal