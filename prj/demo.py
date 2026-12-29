import torch
import torch.nn as nn
import torch.optim as optim
import argparse
import time


# ===== 简单模型 =====
class SimpleSegNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(3, 16, 3, padding=1),
            nn.ReLU(),
            nn.Conv2d(16, 16, 3, padding=1),
            nn.ReLU(),
            nn.Conv2d(16, 1, 1)
        )

    def forward(self, x):
        return self.net(x)


# ===== 随机数据 =====
def get_batch(batch_size, size):
    x = torch.rand(batch_size, 3, size, size)
    y = (torch.rand(batch_size, 1, size, size) > 0.5).float()
    return x, y


# ===== 验证 =====
def validate(model, device, steps=10):
    model.eval()
    total_loss = 0
    criterion = nn.BCEWithLogitsLoss()

    with torch.no_grad():
        for _ in range(steps):
            x, y = get_batch(8, 128)
            x, y = x.to(device), y.to(device)

            out = model(x)
            loss = criterion(out, y)
            total_loss += loss.item()

    return total_loss / steps


# ===== 主函数 =====
def main(args):
    device = torch.device(f"cuda:{args.gpu_id}" if torch.cuda.is_available() else "cpu")

    model = SimpleSegNet().to(device)
    optimizer = optim.Adam(model.parameters(), lr=args.lr)
    criterion = nn.BCEWithLogitsLoss()

    print(f"[INFO] Start training | run_idx={args.run_idx}")

    for epoch in range(args.epochs):
        model.train()
        epoch_loss = 0

        for step in range(args.steps_per_epoch):
            x, y = get_batch(args.batch_size, args.img_size)
            x, y = x.to(device), y.to(device)

            optimizer.zero_grad()
            out = model(x)
            loss = criterion(out, y)
            loss.backward()
            optimizer.step()

            epoch_loss += loss.item()

        val_loss = validate(model, device)

        print(f"[Epoch {epoch}] "
              f"Train Loss: {epoch_loss / args.steps_per_epoch:.4f} | "
              f"Val Loss: {val_loss:.4f}")

        time.sleep(1)  # 👈 模拟真实训练时间（可删）

    print("[INFO] Training finished")


# ===== 参数 =====
if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch_size", type=int, default=8)
    parser.add_argument("--img_size", type=int, default=32)
    parser.add_argument("--steps_per_epoch", type=int, default=2)

    # 👇 调度器传入
    parser.add_argument("--run_idx", type=int, default=0)
    # CUDA_VISIBLE_DEVICES 只暴露一张卡时，进程内的设备编号为 0。
    parser.add_argument("--gpu_id", type=int, default=0)
    parser.add_argument("--task_name", type=str, default="debug")

    args = parser.parse_args()

    main(args)
