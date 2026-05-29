# 本地模型训练与记忆模块说明

## 文件结构

- `local_memory.py`
  - 本地记忆存储与检索模块
  - 将 `chat_history/` 会话写入 `memory_store/`
  - 支持基于历史对话内容的检索与参考

- `local_model.py`
  - 本地模型训练与推理模块
  - 支持从 `chat_history/` 中提取用户/助手对话对
  - 使用 `transformers` 直接微调小模型并保存到本地
  - 提供本地生成接口 `generate_with_local_model()`

- `train_local_model.py`
  - 训练入口脚本
  - 通过命令行参数控制训练数据目录、输出目录、基模型、训练轮数、批次大小、学习率等

## 训练流程

1. 将当前应用中的对话历史保存到 `chat_history/`。
2. 运行训练脚本：

```bash
python train_local_model.py --history-dir chat_history --output-dir local_model --base-model gpt2 --epochs 2 --batch-size 2 --learning-rate 5e-5 --prompt "请帮我润色这段文字。"
```

3. 脚本会读取 `chat_history/` 中的会话，生成训练样本，并将微调后模型保存到 `local_model/`。

## 本地推理

训练完成后，可以通过 `local_model.generate_with_local_model()` 直接加载本地模型并生成回答：

```python
from local_model import generate_with_local_model
result = generate_with_local_model("local_model", "用户: 你好，帮我润色下面这段话。助手:")
print(result)
```

## CUDA 加速

代码默认会自动选择 `cuda`（如果可用），否则回退到 `cpu`。你也可以通过命令行参数 `--device cuda` 或 `--device cpu` 强制指定。

## 备注

- 该方案适合轻量级本地模型微调与推理。
- 如果你希望进一步集成本地模型到 GUI 应用中，可以继续把 `local_model.py` 的生成接口接入 `chat APP2.0.py`。
