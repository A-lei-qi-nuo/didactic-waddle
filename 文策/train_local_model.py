import argparse
import os

from local_model import generate_with_local_model, train_local_model
from local_memory import count_memory_entries


def parse_args():
    parser = argparse.ArgumentParser(description="本地模型训练与测试脚本")
    parser.add_argument("--history-dir", default="chat_history", help="对话历史保存目录")
    parser.add_argument("--output-dir", default="local_model", help="训练后模型保存目录")
    parser.add_argument("--base-model", default="gpt2", help="基础预训练模型名称或路径")
    parser.add_argument("--epochs", type=int, default=2, help="训练轮数")
    parser.add_argument("--batch-size", type=int, default=2, help="每卡训练批次大小")
    parser.add_argument("--learning-rate", type=float, default=5e-5, help="学习率")
    parser.add_argument("--max-length", type=int, default=768, help="输入最大长度")
    parser.add_argument("--device", default=None, help="训练设备，例如 cuda 或 cpu")
    parser.add_argument("--save-steps", type=int, default=500, help="模型保存步数间隔")
    parser.add_argument("--prompt", default="", help="训练完成后用于测试生成的示例prompt")
    return parser.parse_args()


def main():
    args = parse_args()
    history_dir = os.path.abspath(args.history_dir)
    output_dir = os.path.abspath(args.output_dir)
    print(f"使用历史目录: {history_dir}")
    print(f"当前记忆条目: {count_memory_entries()}")
    print(f"开始训练本地模型: {args.base_model}")

    os.makedirs(output_dir, exist_ok=True)
    trained_dir = train_local_model(
        history_dir=history_dir,
        output_dir=output_dir,
        base_model=args.base_model,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        max_length=args.max_length,
        device=args.device,
        save_steps=args.save_steps,
    )
    print(f"训练完成，模型已保存到: {trained_dir}")

    if args.prompt:
        print("正在生成测试输出...")
        output = generate_with_local_model(
            model_dir=trained_dir,
            prompt=args.prompt,
            max_new_tokens=128,
            temperature=0.8,
            top_p=0.9,
            device=args.device,
        )
        print("=== 生成结果 ===")
        print(output)


if __name__ == "__main__":
    main()
