# PrivFill · 隐填

**本地身份保险柜与自动填表协调 Skill**
*Automate form filling — keep your ID documents off the remote LLM.*

办签证、入职、开户时，我们习惯把身份证、银行卡拍下来上传给在线 AI 帮忙填表——可这些照片和识别出的身份证号到底去了哪，没人说得清。

PrivFill（隐填）换了个思路：**OCR 用 RapidOCR + OpenVINO 在本机推理，身份字段只从用户指定的本地「保险柜」目录读取，敏感信息绝不进入远程大模型上下文；真正的填写动作交给浏览器、Word、PDF、Excel 等现成工具，最后统一验收哪些填了、哪些缺失、哪些需确认。**

它不是又一个万能填表插件，而是一道隔离远程大模型与个人敏感信息、并把自动填表流程管住的护城河。

---

## 它做什么 / 不做什么

**负责（保险柜 + 流程）**
- 读取用户明确提供的本地私密材料（图片走本地 OCR，文档走本地解析）
- 用 RapidOCR + OpenVINO 在 CPU / GPU / NPU 上做端侧 OCR
- 提取身份字段候选（姓名、身份证号、生日、性别、地址、手机、银行卡、开户行），保留来源证据
- 从身份证号派生出生日期与性别
- 把字段映射到目标表单需要的字段，标出缺失与冲突
- 协调 Agent 把填写动作交给合适的下游工具
- 最后产出验收报告：已填 / 缺失 / 需确认 / 冲突

**不负责（交给现成工具）**
- 不自己写网页、Word、PDF、Excel 的填写模块
- 不点击提交
- 不把证件照片、OCR 原文、身份证号、银行卡号、住址等发给远程 LLM 或无关网络路径

---

## 架构

```
┌──────────────── 本机（隐私保险柜）────────────────┐
│ 证件图片 ─► 本地 OCR：RapidOCR + OpenVINO          │
│            （CPU / GPU / NPU / AUTO）              │
│ 文档     ─► 本地解析：source_extract               │
│                     ▼                              │
│ 身份字段包：identity_extract                       │
│ 字段值 + 来源 + 证据 + 派生 + 需确认项             │
│ 🔒 原始证件与隐私字段不进入远程 LLM                │
└────────────────────────┬──────────────────────────┘
                         ▼  字段包 / 目标映射
              Agent 调度层：只把必要字段交给目标工具
                         ▼
              最终验收：已填 / 缺失 / 冲突 / 需确认
```

---

## 安装

```bash
pip install -r yintian-skill/requirements.txt
```

依赖：`rapidocr-openvino`、`openvino`（端侧 OCR）、`mcp`（接口）、`pillow`、`pypdf`、`python-docx`、`openpyxl`（本地文件解析）。

> 纯文本/文档链路无需 OCR 后端即可运行；只有识别图片证件时才需要 `rapidocr-openvino` + `openvino`。

---

## 快速开始

```bash
# 离线演示（无需 OCR 依赖）
python yintian-skill/scripts/demo.py

# 从本地私密材料提取身份字段包
python yintian-skill/scripts/identity_extract.py /path/to/id-card.txt /path/to/bank-card.jpg

# 提取单个源文件的本地文本
python yintian-skill/scripts/source_extract.py /path/to/private-file.pdf

# 启动 MCP 服务，供 Agent 自动发现调用
python yintian-skill/scripts/mcp_server.py
```

---

## 配置（全部走环境变量，无需改代码）

| 变量 | 默认 | 说明 |
|---|---|---|
| `YINTIAN_OCR_DEVICE` | `AUTO` | OpenVINO 推理设备：`CPU` / `GPU` / `NPU` / `AUTO` |
| `YINTIAN_VAULT_DIR` | 空（不限制） | 私密素材目录；设置后只允许读取此目录内文件，目录外一律拒读 |
| `YINTIAN_MAX_SIDE` | `1600` | 单图识别最长边，过大先等比缩放以控制 NPU 负载 |
| `YINTIAN_MIN_SCORE` | `0.5` | 低于此置信度的文本块标记为 `low_confidence` |

---

## 隐私边界

1. **敏感信息不提供给远程大模型** —— 证件照片、OCR 原文、身份证号、银行卡号、住址不作为 prompt / 上下文 / 附件 / 入参交给远程 LLM。
2. **原始证件默认不出机** —— `YINTIAN_VAULT_DIR` 限定可读目录。
3. **下游填写仅写入用户指定目标** —— 不偷偷转发第三方。
4. **缺失不编造** —— 找不到的字段列给用户补充。
5. **验收可复现** —— 最终报告明确列出 filled / missing / needs_confirmation / conflicts。

---

## 目录结构

```
yintian-skill/
├── SKILL.md                  # Skill 定义与工作流
├── requirements.txt
├── references/               # 隐私提取工作流说明
├── agents/                   # Agent 接入配置
├── assets/                   # MCP 示例 / 样例数据
└── scripts/
    ├── ocr_engine.py         # RapidOCR + OpenVINO 端侧 OCR
    ├── source_extract.py     # 本地文件文本提取
    ├── identity_extract.py   # 身份字段候选 + 派生 + 冲突标记
    ├── privacy.py            # 保险柜边界 + 敏感串检测
    ├── config.py             # 环境变量配置
    ├── mcp_server.py         # MCP 工具接口
    └── demo.py               # 离线演示
```

---

*PrivFill 是为 OpenVINO 端侧 AI 场景设计的 Skill：OCR 这类高频、可加速的感知任务放在端侧，语义对齐与流程调度交给 Agent，高敏身份数据无论流程如何混合都不打包提供给远程大模型。*
