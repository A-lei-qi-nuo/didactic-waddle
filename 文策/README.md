# 文策 · DocEdit Agent

一个本地 Python + PyQt6 的智能文档编辑助手，支持上传 DOCX 文档、自然语言对话、自动生成和应用文档修改、版本快照与本地模型支持。

## 功能简介

- 上传 DOCX 文档并在界面中查看／编辑
- 与 AI 聊天，获取写作建议、润色、改写、补充内容
- 自动解析编辑指令并生成待处理修改
- 保存文档、另存为、版本快照与历史记录
- 支持 OpenAI API 和本地模型两种调用方式
- 支持知识库导入、搜索和记忆检索

## 截图

> 在这里插入项目界面截图

![App Screenshot](screenshot.png)

## 安装步骤

1. 克隆仓库：

```bash
git clone <仓库地址>
cd ai课
```

2. 安装依赖：

```bash
pip install -r requirements.txt
```

## 运行方式

```bash
python ui_main.py
```

如果你使用的是 venv，请先激活虚拟环境。

## API Key 配置

项目支持两种方式配置 API Key：

1. `config.json` 文件

   运行时会在项目目录下读取 `config.json`，如不存在则使用环境变量。

2. 环境变量 `GEMAI_API_KEY` / `OPENAI_API_KEY` / `DASHSCOPE_API_KEY`

```bash
export GEMAI_API_KEY="your_api_key"
```

Windows PowerShell：

```powershell
$env:GEMAI_API_KEY = "your_api_key"
```

默认 Base URL 为 `https://api.gemai.cc/v1`，如果你需要使用其他兼容地址，可通过环境变量 `OPENAI_BASE_URL` 覆盖。

## 项目结构说明

- `ui_main.py` - 主窗口与入口
- `ui_toolbar.py` - 工具栏构建
- `ui_panels.py` - 左中右三栏面板布局
- `ui_doc_area.py` - 文档区功能逻辑（Mixin）
- `ui_chat_area.py` - 聊天区功能逻辑（Mixin）
- `document_handler.py` - DOCX 文档处理与版本管理
- `api_worker.py` - API 调用与异步请求线程
- `local_model.py` - 本地模型加载、训练与生成逻辑
- `theme.qss` - 全局界面样式配置
- `tasks_store.json` - 任务列表持久化文件（自动生成，已加入 `.gitignore`）
- `history_manager.py` - 聊天历史管理
- `task_manager.py` - 任务项定义与管理
- `ui_dialogs.py` - 设置 / 历史记录弹窗
- `utils.py` - 全局路径、配置与常量

## 说明与建议

- `chat_APP2_0_legacy.py` 为旧版遗留文件，不是当前主入口
- 若要切换本地模型，请先配置本地模型目录或开启本地模型选项
- 建议后续将样式抽离到 `theme.qss`，减少 Python 代码中的 `setStyleSheet(...)` 调用
