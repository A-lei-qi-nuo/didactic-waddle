# 编程检测流 · AI 多角色协作引擎

> 六角色 AI 协作流水线：需求分析 → 架构设计 → 编码实现 → 测试校验 → 优化调优 → 项目交付

---

## 快速启动

**方式一（推荐）：** 双击 `启动.bat`

**方式二：**
```bash
python 编程多任务流程.py
```

**首次使用：** 打开程序后，在左侧「⚙ 设置」填入 API Key，点击「💾 保存配置」。

---

## 功能概览

| 模块 | 说明 |
|------|------|
| 角色窗口 | 点击切换查看任意角色的输入/输出内容 |
| 素材库 | 导入代码文件、文档作为上下文参考 |
| 工作区 | 指定项目根目录，浏览项目结构，双击打开编辑 |
| 知识库 | AI 自动学习导入内容，生成可复用知识摘要 |
| API 反馈面板 | 实时显示请求次数 / Token 估算 / 耗时 / 错误 |
| 报告导出 | 一键导出 Markdown / TXT / DOCX 格式报告 |

---

## 项目结构

```
编程检测流/
├── 编程多任务流程.py     主程序（GUI 入口）
├── config.py            环境配置、API Key 管理
├── models.py            数据模型（StepResult、FlowState 等）
├── roles.py             六角色类定义
├── api_client.py        API 客户端（含备用 Key 自动切换）
├── workflow.py          工作流图管理
├── orchestrator.py      流程编排引擎
├── prompt_manager.py    提示词管理器（YAML 优先，默认兜底）
├── yaml_parser.py       手写 YAML 解析器
├── prompts.py           提示词工具类（供参考）
├── workflow.yaml        工作流拓扑配置
│
├── prompts/             角色提示词 YAML（可自定义修改）
│   ├── requirement_analyst.yaml
│   ├── architect.yaml
│   ├── coder.yaml
│   ├── tester.yaml
│   ├── optimizer.yaml
│   └── project_manager.yaml
│
├── ui/                  UI 组件模块
│   ├── __init__.py
│   ├── theme.py         主题色板 + ttk 样式
│   ├── components.py    通用组件（StatusBadge、ModernCard 等）
│   └── pages.py         页面组件（Sidebar、Footer 等）
│
├── 启动.bat              Windows 一键启动脚本
└── README.md            本文件
```

---

## 提示词自定义

直接编辑 `prompts/` 目录下的 YAML 文件即可修改角色行为。模板变量：

| 变量 | 说明 |
|------|------|
| `{context}` | 当前步骤的输入（需求或上一步输出） |
| `{full_context}` | 完整历史上下文 |
| `{imported_files}` | 素材库文件列表 |

---

## API Key 配置

1. **界面设置**：打开程序 → 左侧「⚙ 设置」→ 填入 Key → 「💾 保存配置」
2. **环境变量**：`API_KEY` / `QIANWEN_API_KEY` / `OPENAI_API_KEY`
3. **备用 Key**：若以上均未配置，程序自动使用内置备用 Key（仅供内部使用）

---

## 依赖

```
python-docx    # DOCX 导出（可选，pip install python-docx）
python-dotenv  # .env 文件加载（可选）
keyring        # 安全存储 API Key（可选，pip install keyring）
```

---

## 许可证

内部使用，禁止外传。
