# Heart Voice Backend API

基于 FastAPI 的后端服务，集成 OpenAI GPT-4o 和 MongoDB，支持智能对话、语音转文字和照片记忆管理功能。

## 📋 功能特性

- 🔐 **用户认证** - JWT 基于的用户注册、登录和认证
- 💬 **智能对话** - 集成 OpenAI GPT-4o，支持意图识别和多轮对话
- 🎤 **语音识别** - OpenAI Whisper 语音转文字
- 📸 **照片记忆** - AI 自动生成标签和描述的照片管理系统
- 🔍 **语义搜索** - 基于 ChromaDB 向量存储的记忆检索
- 👤 **用户管理** - 名字、头像、密码修改功能

## 🛠️ 技术栈

- **FastAPI 0.109.0** - 高性能异步 Web 框架
- **MongoDB + Motor 3.3.2** - 文档数据库（异步驱动）
- **OpenAI GPT-4o** - 对话生成和意图识别
- **OpenAI Whisper** - 语音转文字
- **ChromaDB** - 向量数据库
- **JWT** - 用户认证（30分钟过期）
- **Bcrypt** - 密码加密

## 📁 项目结构

```
Backend-mock/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口
│   ├── api/
│   │   ├── __init__.py
│   │   ├── auth.py          # 认证路由（注册/登录）
│   │   ├── chat.py          # 智能对话路由（意图识别）
│   │   ├── memory.py        # 照片记忆管理路由
│   │   └── upload.py        # 文件上传路由（图片/音频）
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # 配置管理
│   │   ├── database.py      # MongoDB 连接
│   │   └── security.py      # 安全/JWT认证
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py       # Pydantic 模型和意图类型
│   └── services/
│       ├── __init__.py
│       ├── conversation_ai_service.py  # 智能对话服务（意图识别和多轮对话）
│       ├── memory_service.py           # 记忆管理服务（自动标签生成）
│       └── speech_service.py           # 语音转文字服务
├── uploads/
│   └── images/              # 上传的图片存储
├── chroma_db/               # ChromaDB 向量数据库
├── .env                     # 环境变量配置
├── .env.example             # 环境变量示例
├── requirements.txt         # Python 依赖
├── README.md                # 项目文档
└── API_REFERENCE.md         # API 接口详细文档
```

## 🚀 快速开始

### 前置要求

1. **Python 3.10+** - [下载安装](https://www.python.org/downloads/)
2. **MongoDB** - 本地安装或使用 MongoDB Atlas
3. **OpenAI API Key** - [获取 API Key](https://platform.openai.com/api-keys) (需要付费账号以使用 GPT-4o)

### 安装 MongoDB（Windows）

**方式 A：本地安装（推荐）**
1. 下载 [MongoDB Community Server](https://www.mongodb.com/try/download/community)
2. 运行安装程序，选择 **Complete** 安装类型
3. ✅ 勾选 **Install MongoDB as a Service**（自动启动）
4. 完成后 MongoDB 自动运行在 `localhost:27017`

验证安装：
```powershell
mongosh --eval "db.version()"
```

**方式 B：使用 MongoDB Atlas（云服务，免费）**
1. 注册 [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. 创建免费 M0 集群
3. 获取连接字符串，格式如：`mongodb+srv://user:pass@cluster.mongodb.net/`
4. 在 `.env` 中配置 `MONGODB_URL`

### 安装与启动

```powershell
# 1. 进入项目目录
cd "D:\AI Human interaction\Backend-mock"

# 2. 激活虚拟环境（如果未创建，先运行 python -m venv venv）
.\venv\Scripts\Activate.ps1

# 3. 安装依赖（首次运行）
pip install -r requirements.txt

# 4. 配置环境变量（编辑 .env 文件）
notepad .env

# 5. 启动服务
python -m uvicorn app.main:app --reload --port 8000
```

**一键启动命令：**
```powershell
cd "D:\AI Human interaction\Backend-mock"; .\venv\Scripts\Activate.ps1; python -m uvicorn app.main:app --reload --port 8000
```

### 配置环境变量

编辑 `.env` 文件，必填项：

```env
# MongoDB
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=heart_voice

# OpenAI（必填，需要付费账号以使用 GPT-4o）
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-4o

# JWT 密钥（生产环境请修改）
JWT_SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS 配置
CORS_ORIGINS=http://localhost:3000,http://localhost:3001
DEBUG=true
```

### 验证运行

启动成功后，控制台会显示：
```
INFO:     Starting Heart Voice API v1.0.0...
INFO:     Connected to MongoDB: heart_voice
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

访问以下地址：
- 🌐 **API 文档 (Swagger)**: http://localhost:8000/docs
- 📘 **API 文档 (ReDoc)**: http://localhost:8000/redoc
- ❤️ **健康检查**: http://localhost:8000/

## 📡 API 端点

详细的 API 文档请参考 [API_REFERENCE.md](API_REFERENCE.md) 或访问 http://localhost:8000/docs

### 认证接口 (Authentication)

| 方法 | 端点 | 描述 |
|------|------|------|
| POST | `/api/v1/auth/register` | 用户注册 |
| POST | `/api/v1/auth/login` | 用户登录 |

### 聊天接口 (Chat)

| 方法 | 端点 | 描述 |
|------|------|------|
| POST | `/api/v1/chat/send` | 发送消息（支持意图识别）|
| GET | `/api/v1/chat/history` | 获取聊天历史（支持分页）|
| DELETE | `/api/v1/chat/history` | 清空聊天历史 |

### 照片记忆接口 (Memory)

| 方法 | 端点 | 描述 |
|------|------|------|
| POST | `/api/v1/memory/` | 创建记忆 |
| GET | `/api/v1/memory/` | 获取所有记忆 |
| GET | `/api/v1/memory/search?q=keyword` | 搜索记忆 |
| GET | `/api/v1/memory/{id}` | 获取单个记忆 |
| PUT | `/api/v1/memory/{id}` | 更新记忆 |
| DELETE | `/api/v1/memory/{id}` | 删除记忆 |

### 文件上传接口 (Upload)

| 方法 | 端点 | 描述 |
|------|------|------|
| POST | `/upload/image` | 上传图片 |
| POST | `/upload/audio` | 上传音频（自动转文字）|
| GET | `/uploads/images/{filename}` | 获取图片文件 |

## 🎯 核心功能说明

### 意图识别系统

系统支持以下 17 种意图类型，自动识别用户意图并进行多轮对话：

1. **chat** - 普通对话
2. **save_memory** - 保存照片记忆
3. **add_description** - 添加记忆描述
4. **memory_saved** - 记忆保存完成
5. **search_memory** - 搜索记忆
6. **confirm_delete** - 确认删除记忆
7. **memory_deleted** - 记忆删除完成
8. **edit_memory** - 编辑记忆
9. **ask_new_value** - 请求新值
10. **memory_updated** - 记忆更新完成
11. **update_name** - 修改用户名字
12. **name_changed** - 名字修改完成
13. **update_avatar** - 修改头像
14. **avatar_updated** - 头像修改完成
15. **update_password** - 修改密码
16. **confirm_password** - 确认新密码
17. **password_updated** - 密码修改完成

### 多轮对话流程示例

**保存记忆（4步）：**
1. 用户："我想保存一张照片" → AI 请求上传图片
2. 用户：上传图片 → AI 请求添加描述
3. 用户："这是海边的风景" → AI 自动生成标签
4. AI："记忆已保存" → 完成

**编辑记忆（4步）：**
1. 用户："我想编辑一个记忆" → AI 列出最近5条记忆供选择
2. 用户："1" → AI 询问修改哪个字段
3. 用户："修改描述" → AI 请求新内容
4. 用户："美丽的夕阳海滩" → AI 确认修改完成

### 语音功能

支持以下音频格式的语音转文字：
- flac, m4a, mp3, mp4, mpeg, mpga, oga, ogg, wav, webm

使用 OpenAI Whisper 模型，自动识别语言并转换为文字。

## 🔐 认证方式

使用 JWT Bearer Token 认证。登录后获取 token（30分钟有效），在请求头中添加：

```
Authorization: Bearer <your_token>
```

## 📝 使用示例

### 1. 注册用户

```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "password123",
    "name": "小明",
    "gender": "male",
    "age": 25
  }'
```

响应：
```json
{
  "success": true,
  "userId": "65abc123...",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

### 2. 登录

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "password123"
  }'
```

### 3. 发送聊天消息

```bash
curl -X POST "http://localhost:8000/api/v1/chat/send" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_token>" \
  -d '{
    "text": "你好，今天天气怎么样？"
  }'
```

响应：
```json
{
  "msgId": "ai-abc12345",
  "sender": "ai",
  "intent": "chat",
  "content": "你好！作为AI助手，我无法获取实时天气信息...",
  "timestamp": 1700000009,
  "type": "text"
}
```

### 4. 上传图片

```bash
curl -X POST "http://localhost:8000/upload/image" \
  -H "Authorization: Bearer <your_token>" \
  -F "file=@/path/to/image.jpg"
```

响应：
```json
{
  "success": true,
  "url": "http://localhost:8000/uploads/images/20250107_143022_uuid.jpg"
}
```

### 5. 保存照片记忆（多轮对话）

**第1步：请求保存**
```bash
curl -X POST "http://localhost:8000/api/v1/chat/send" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"text": "我想保存一张照片"}'
```

**第2步：发送图片URL**
```bash
curl -X POST "http://localhost:8000/api/v1/chat/send" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"imageUrl": "http://localhost:8000/uploads/images/20250107_143022_uuid.jpg"}'
```

**第3步：添加描述**
```bash
curl -X POST "http://localhost:8000/api/v1/chat/send" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"text": "这是海边的风景"}'
```

AI 会自动生成标签并保存记忆。

### 6. 搜索记忆

```bash
curl -X GET "http://localhost:8000/api/v1/memory/search?q=海边" \
  -H "Authorization: Bearer <your_token>"
```

或通过对话：
```bash
curl -X POST "http://localhost:8000/api/v1/chat/send" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"text": "帮我找海边的照片"}'
```

## 💾 数据库结构

### MongoDB Collections

- **users** - 用户信息（用户名、密码哈希、名字、头像、年龄、性别）
- **messages** - 聊天消息（用户ID、发送者、内容、意图、时间戳）
- **memories** - 照片记忆（用户ID、图片URL、描述、标签、创建时间）
- **conversation_states** - 对话状态（多轮对话的临时状态）

### ChromaDB Collections

- 记忆向量存储（用于语义搜索）

## 🔧 开发与测试

### 运行测试

```bash
# 进入测试目录
cd tests

# 运行所有测试
pytest -v

# 运行特定测试文件
pytest test_auth.py -v
```

### 常见问题

**Q: MongoDB 连接失败？**
A: 确保 MongoDB 服务正在运行，检查 `.env` 中的 `MONGODB_URL` 配置。

**Q: OpenAI API 调用失败？**
A: 确认 API Key 有效且账号有余额，GPT-4o 需要付费账号。

**Q: 图片上传失败？**
A: 检查 `uploads/images/` 目录是否存在且有写入权限。

**Q: Token 过期？**
A: Token 默认30分钟过期，需要重新登录获取新 token。

### 生产部署注意事项

1. **修改 JWT 密钥**：将 `.env` 中的 `JWT_SECRET_KEY` 改为强随机字符串
2. **CORS 配置**：更新 `CORS_ORIGINS` 为实际前端域名
3. **关闭调试模式**：设置 `DEBUG=false`
4. **数据库备份**：定期备份 MongoDB 数据
5. **监控 OpenAI 使用**：关注 API 调用量和费用
6. **使用 HTTPS**：生产环境务必使用 HTTPS 协议

## 📄 相关文档

- [API_REFERENCE.md](API_REFERENCE.md) - 完整的 API 接口文档
- [Heart Voice API Documentation.pdf](Heart%20Voice%20API%20Documentation.pdf) - 原始 API 规范文档

## 📜 许可证

MIT License
