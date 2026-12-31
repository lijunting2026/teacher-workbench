# 05 · API 与 AI 接入

## 1. API 分类

### 内部 API

前端与 FastAPI 后端之间统一使用 `/api/v1`。

| 领域 | API | 作用 |
|---|---|---|
| 认证 | `/auth` | 登录、会话、TOTP |
| 设置 | `/settings` | 存储、备份、远程、AI |
| 档案 | `/profile` | 教师基本信息 |
| 今日工作台 | `/today` | 日程、待办、备忘录与首页聚合 |
| 日程 | `/schedule` | 新建、修改、提醒规则、日期查询 |
| 待办 | `/todos` | 新增、完成、到期提醒、来源关联 |
| 备忘录 | `/memos` | 本地便签、保存状态 |
| 成长档案 | `/growth` | 分类、记录、文件、筛选 |
| 教育活动 | `/activities` | 活动、图片、关联证书 |
| 工作经历 | `/career` | 时间轴、日期精度、履历 |
| 申报中心 | `/application` | 项目、评审标准分析、缺口、编排、生成 |
| 班主任 | `/classwork` | 学生动态、周报、相册、沟通、评价 |
| 座位表 | `/classwork/seat-layouts` | 布局、座位、换座、历史 |
| 学生档案 | `/classwork/students/{id}` | 基本信息、表现记录、阶段图表 |
| 知识库 | `/knowledge` | 资料、专题、引用、IMA |
| 搜索 | `/search` | 全局检索、OCR 全文 |
| 任务 | `/jobs` | OCR、PDF、DOCX、AI |
| 教学适配 | `/teaching` | 本地班级、作业、考试 |

### 外部 API

| 能力 | 建议 | 优先级 |
|---|---|---|
| 云端 AI | OpenAI 兼容接口；默认 DeepSeek `deepseek-chat` | P1 |
| 腾讯 ima | 有 API 则接，无 API 则导入/导出/跳转 | P2 |
| 学校教务 | 未来统一 API | P2 |
| 学校通知 | 未来同步或导入 | P2 |
| 邮件/微信 | 可选通知通道 | P2 |
| 云备份 | 加密后上传 | P2 |
| 软件更新 | 检查更新 | P2 |

PDF、DOCX、Excel、OCR、图片处理优先使用本地库，不做外部 API。

## 2. 适配层

```text
TeachingProvider
├─ LocalTeachingProvider
└─ RemoteTeachingProvider（未来）

KnowledgeProvider
├─ LocalKnowledgeProvider
└─ IMAProvider

AIProvider
├─ OpenAICompatibleProvider
├─ SchoolGatewayProvider
└─ DisabledProvider
```

业务代码只依赖接口，不直接依赖具体服务商。

## 3. AI 产品原则

- 默认关闭
- 不启用 AI 也能完整使用系统
- 教师自行填写个人 API
- 未来支持学校统一 API
- 云端为主，本地 OCR 独立
- API Key 只存后端，加密保存
- 不把证书原图默认上传
- 评审标准分析只发送用户选定的评审文件文本，不上传个人证书原件
- AI 失败自动降级为模板和规则生成

## 4. AI 配置

字段：

| 字段 | 说明 |
|---|---|
| `provider_type` | personal / school / custom |
| `base_url` | 接口地址 |
| `api_key_enc` | 加密 Key |
| `chat_model` | 文本模型 |
| `vision_model` | 视觉模型，可选 |
| `embedding_model` | 向量模型，可选 |
| `enabled` | 是否启用 |
| `managed_by` | self / school |
| `privacy_mode` | strict / standard / confirm |

## 5. AI 功能开关

| 功能 | 默认 |
|---|---|
| 个人简介生成 | 开 |
| 工作经历润色 | 开 |
| 材料说明 / 活动说明 | 开 |
| 知识库问答 | 开 |
| 证书分类建议 | 可选 |
| 图片说明草稿 | 可选 |
| 评审文件解析与标准提取 | 开（需用户选定知识库文件） |
| 材料完整度比对与缺口说明 | 开（辅助提示，不作资格判定） |
| 申报资格判断 | 禁止 |
| 生成证书或活动图片 | 禁止 |

## 6. 隐私模式

| 模式 | 行为 |
|---|---|
| 严格 | 只发脱敏文本，不发图片、不发学生姓名 |
| 标准 | 发必要文本，身份证号、手机号打码 |
| 每次确认 | 调用前展示将发送的内容 |

## 7. 失败降级

| 功能 | 降级 |
|---|---|
| 个人简介 | 模板生成 |
| 分类建议 | 规则分类 |
| 图片说明 | 手工填写 |
| 知识库问答 | 全文检索 |
| 材料匹配 | 模板检查 |
| 评审标准提取 | 保留文件与原文，手工录入标准；不自动生成缺口 |

## 7.1 评审标准分析接口

```text
POST /api/v1/application/projects/{id}/standards/analyze
body: { knowledge_item_ids: [], cutoff_date, time_window }
```

流程：

1. 校验文件属于当前教师知识库
2. 提取选定文件的文本/OCR 内容，不发送未选文件
3. 由 AI 返回结构化标准：条件、材料类别、时间口径、硬性要求、原文位置
4. 保存 `application_criterion`，保留来源文件和定位
5. 规则引擎与成长档案、教育活动、附件比对
6. 生成 `application_gap`，不直接修改原始材料
7. AI 失败时保留任务失败状态，允许手工录入标准或重试

## 8. 安全

- API Key 使用 DPAPI 或应用级加密
- 前端只显示掩码
- Key 不写日志
- AI 服务只监听本机
- 不暴露到 Tailscale
- 调用日志只记录元数据
- 远程修改 AI 设置需二次验证

## 9. 学校统一 API 预留

```text
provider_type = school
managed_by = school
base_url = 学校网关
chat_model = 学校模型
api_key = 教师令牌或 SSO
```

学校统一 Key 不写入安装包。学校可以下发配置，教师导入后使用个人令牌。

## 10. DeepSeek 默认接入（2026-12-08 确认）

### 10.1 默认配置

| 字段 | 值 |
|---|---|
| `provider_type` | `personal` |
| `base_url` | `https://api.deepseek.com/v1` |
| `chat_model` | `deepseek-chat` |
| `api_key_enc` | 教师在设置页填写，后端加密保存 |
| `enabled` | 默认关闭 |
| `privacy_mode` | `strict` |

### 10.2 调用方式

- 后端调用 `POST {base_url}/chat/completions`，使用 `Authorization: Bearer <key>`。
- 支持流式（SSE）和非流式；流式失败时回退非流式。
- 连接测试优先调用 `GET {base_url}/models`；不支持时发送一条最小对话测试。
- 需要工具调用时使用 OpenAI 兼容的 `tools` / `tool_calls` 格式；实现时验证 `deepseek-chat` 的 tool calling 兼容性，不支持时降级为 JSON 输出解析和本地命令。
- 不在前端拼接请求；所有模型调用经后端代理，避免 Key 暴露。

### 10.3 Key 安全

- Key 使用 DPAPI 或应用级加密保存，前端只显示掩码。
- Key 不写入日志、不进入导出文件、不提交 Git。
- 设置页提供「测试连接」「清除 Key」「查看本月用量」。
- 远程修改 AI 设置需二次验证；远程默认不允许查看完整 Key。

### 10.4 失败降级

| 情况 | 降级 |
|---|---|
| 未配置 Key | 本地命令栏、FTS5 检索、事实版总结 |
| 网络超时 | 非流式重试一次，再失败则提示 |
| 模型不支持工具调用 | JSON 输出解析 + 本地工具校验 |
| 额度不足 | 提示切换模型或关闭 AI，保留本地功能 |
| 内容过长 | 摘要上下文或分段生成，不截断关键证据 |

### 10.5 成本控制

- 设置页显示本月 token 用量和估算费用。
- 支持每月预算提醒和硬上限；达到上限后只保留本地功能。
- 天气、总结提纲和常见问答做缓存；同一问题短时间内不重复调用。
- 长对话自动摘要，避免上下文无限增长。

### 10.6 S9-7 AI 可选增强接口（已实现，2026-12-28）

S9-7 已落地可选 AI 增强，统一挂载在 `/api/v1/teaching/evaluation/ai` 下，不改变核心教学功能的本地可用性。

#### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 空 | 未配置时自动进入提示词降级模式 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容接口地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 文本模型 |
| `DEEPSEEK_VISION_MODEL` | 空（回退到文本模型） | 答卷图片识别模型，需支持图像输入 |

Key 仅从后端环境变量读取，不进入前端、日志或 Git。

#### 接口列表

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/status` | 返回是否配置 Key、模型、视觉能力与隐私模式 |
| POST | `/grading-draft` | 根据题目、参考答案、作答文本或答卷图片生成批改草稿 |
| POST | `/lecture-outline` | 根据正式错题统计生成错题讲评提纲 |
| POST | `/practice-draft` | 围绕错题生成分层变式或同类变式 |
| POST | `/student-comment` | 根据学生画像生成评语草稿 |
| POST | `/tutoring-plan` | 根据学生画像、考试与目标信息生成个别化辅导计划 |

#### 请求与响应约定

- 所有生成接口都接受 `mode: auto | prompt | paste` 与 `pasted_result`。
- 统一返回 `available / mode / prompt / draft / message / draft_only / degraded / privacy`。
- `mode=auto` 且未配置 Key 时返回 `mode=prompt`、`draft=null` 与完整提示词，前端支持复制提示词、粘贴 AI 返回 JSON 后调用 `mode=paste` 回填。
- 批改图片仅支持 PNG / JPG / WebP，最大 5 MB，后端校验 MIME 与文件头；未配置 `DEEPSEEK_VISION_MODEL` 时回退到 `DEEPSEEK_MODEL`。
- 所有结果均为草稿：不自动写入成绩、错题、练习篮或学情报告，必须由教师确认后走现有正式接口。
- 学生姓名发送前映射为 `学生01` 等稳定别名，手机号与身份证号隐藏，返回时恢复；`privacy` 字段记录脱敏与还原状态。
- 前端设置页只读取 `/status` 展示配置状态，不提供浏览器存储 Key 的入口。
