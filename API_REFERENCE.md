# Heart Voice API - 完整接口文档

本文档描述了 Heart Voice 后端的所有 API 接口，与原始 API 文档规范完全一致。

**基础URL**: `http://localhost:8000`

**认证方式**: JWT Bearer Token (除注册和登录接口外，所有接口都需要认证)

## 目录

1. [认证接口](#1-认证接口-authentication)
2. [聊天接口](#2-聊天接口-chat)
3. [上传接口](#3-上传接口-upload)
4. [记忆接口](#4-记忆接口-memory)
5. [意图类型说明](#5-意图类型说明)
6. [使用流程示例](#6-使用流程示例)

---

## 1. 认证接口 (Authentication)

### POST /api/v1/auth/register
注册新用户

**请求体:**
```json
{
  "username": "string",
  "password": "string",
  "name": "string",
  "gender": "male|female|other",
  "age": 25
}
```

**响应体:**
```json
{
  "success": true,
  "userId": "65abc123...",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

### POST /api/v1/auth/login
用户登录

**请求体:**
```json
{
  "username": "string",
  "password": "string"
}
```

**响应体:**
```json
{
  "success": true,
  "userId": "65abc123...",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

---

## 2. 聊天接口 (Chat)

### POST /api/v1/chat/send
发送消息并获取AI响应（支持意图识别和多轮对话）

**请求头:**
```
Authorization: Bearer <token>
Content-Type: application/json
```

**请求体:**
```json
{
  "text": "我想保存一张照片",        // 可选，文字消息
  "imageUrl": null,                  // 可选，图片URL
  "memoryId": null,                  // 可选，记忆ID（用于编辑/删除）
  "extra": null                      // 可选，额外信息
}
```

**响应体:**
```json
{
  "msgId": "ai-abc12345",
  "sender": "ai",
  "intent": "save_memory",
  "content": "当然可以。请上传一张您想要保存为记忆的照片。",
  "meta": {
    "needImage": true                // 根据意图返回不同的meta信息
  },
  "timestamp": 1700000009,
  "type": "text"
}
```

**支持的Intent类型:**
- `chat` - 普通对话
- `save_memory` - 保存记忆
- `add_description` - 添加描述
- `memory_saved` - 记忆已保存
- `search_memory` - 搜索记忆
- `confirm_delete` - 确认删除
- `memory_deleted` - 记忆已删除
- `edit_memory` - 编辑记忆
- `update_name` - 修改名字
- `name_changed` - 名字已修改
- `update_avatar` - 修改头像
- `avatar_updated` - 头像已修改
- `update_password` - 修改密码
- `confirm_password` - 确认密码
- `password_updated` - 密码已修改

### GET /api/v1/chat/history
获取聊天历史（支持分页）

**请求头:**
```
Authorization: Bearer <token>
```

**查询参数:**
- `limit` (可选): 每页数量，默认 50
- `offset` (可选): 偏移量，默认 0

**示例:** `GET /api/v1/chat/history?limit=20&offset=0`

**响应体:**
```json
{
  "status": "success",
  "data": {
    "messages": [
      {
        "msgId": "user-abc123",
        "sender": "user",
        "intent": "chat",
        "content": "你好",
        "meta": {},
        "timestamp": 1700000008,
        "type": "text"
      },
      {
        "msgId": "ai-def456",
        "sender": "ai",
        "intent": "chat",
        "content": "你好！有什么我可以帮助你的吗？",
        "meta": {},
        "timestamp": 1700000009,
        "type": "text"
      }
    ],
    "total": 42,
    "limit": 20,
    "offset": 0
  }
}
```

### DELETE /api/v1/chat/history
清空聊天历史

**请求头:**
```
Authorization: Bearer <token>
```

**响应体:**
```json
{
  "status": "success",
  "message": "Chat history cleared successfully"
}
```

---

## 3. 上传接口 (Upload)

### POST /upload/image
上传图片

**请求头:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**请求体:** `multipart/form-data`
- `file`: 图片文件 (支持 JPEG, PNG, GIF, WebP, BMP)
- 最大文件大小: 10MB

**响应体:**
```json
{
  "success": true,
  "url": "http://localhost:8000/uploads/images/20250107_143022_uuid.jpg"
}
```

### POST /upload/audio
上传音频并转文字（使用 OpenAI Whisper）

**请求头:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**请求体:** `multipart/form-data`
- `file`: 音频文件
- 支持格式: flac, m4a, mp3, mp4, mpeg, mpga, oga, ogg, wav, webm
- 最大文件大小: 25MB

**响应体:**
```json
{
  "success": true,
  "text": "用户说的话内容",
  "language": "zh"
}
```

### GET /uploads/images/{filename}
获取图片文件

**响应:** 图片文件流

---

## 4. 记忆接口 (Memory)

### POST /api/v1/memory/
创建记忆

**请求头:**
```
Authorization: Bearer <token>
Content-Type: application/json
```

**请求体:**
```json
{
  "imageUrl": "http://localhost:8000/uploads/images/abc123.jpg",
  "description": "和家人一起去海边",
  "date": "2024-01-15"              // 可选
}
```

**响应体:**
```json
{
  "id": "65abc123...",
  "userId": "65def456...",
  "imageUrl": "http://localhost:8000/uploads/images/abc123.jpg",
  "description": "和家人一起去海边",
  "labels": ["家人", "海边", "旅行"],
  "date": "2024-01-15",
  "createdAt": "2024-01-15T10:30:00Z",
  "updatedAt": "2024-01-15T10:30:00Z"
}
```

### GET /api/v1/memory/
列出所有记忆

**请求头:**
```
Authorization: Bearer <token>
```

**响应体:**
```json
[
  {
    "id": "65abc123...",
    "imageUrl": "http://localhost:8000/uploads/images/abc123.jpg",
    "description": "和家人一起去海边",
    "labels": ["家人", "海边", "旅行"],
    "date": "2024-01-15",
    "createdAt": "2024-01-15T10:30:00Z"
  }
]
```

### GET /api/v1/memory/search?q=海边
搜索记忆

**请求头:**
```
Authorization: Bearer <token>
```

**查询参数:**
- `q`: 搜索关键词（在 description 和 labels 中搜索）

**响应体:** 同上（返回匹配的记忆列表）

### GET /api/v1/memory/{memory_id}
获取单个记忆

**响应体:** 单个记忆对象

### PUT /api/v1/memory/{memory_id}
更新记忆

**请求体:**
```json
{
  "description": "更新后的描述",    // 可选
  "labels": ["新标签"],           // 可选
  "date": "2024-01-20"            // 可选
}
```

**响应体:** 更新后的记忆对象

### DELETE /api/v1/memory/{memory_id}
删除记忆

**响应体:**
```json
{
  "message": "Memory deleted successfully"
}
```

---

## 5. 意图类型说明

系统支持以下 17 种意图类型，AI 会自动识别用户意图并进行多轮对话：

| Intent | 说明 | 触发示例 |
|--------|------|---------|
| `chat` | 普通对话 | "你好"、"今天天气怎么样" |
| `save_memory` | 开始保存记忆流程 | "我想保存一张照片"、"帮我记录" |
| `add_description` | 添加记忆描述 | "这是海边的风景" |
| `memory_saved` | 记忆保存完成 | （系统自动触发） |
| `search_memory` | 搜索记忆 | "帮我找海边的照片"、"搜索风景" |
| `confirm_delete` | 确认删除记忆 | "确认删除"、"是的" |
| `memory_deleted` | 记忆删除完成 | （系统自动触发） |
| `edit_memory` | 编辑记忆 | "我想修改一个记忆" |
| `ask_new_value` | 请求新值 | "修改描述" |
| `memory_updated` | 记忆更新完成 | （系统自动触发） |
| `update_name` | 修改用户名字 | "改名字"、"叫我Mike" |
| `name_changed` | 名字修改完成 | （系统自动触发） |
| `update_avatar` | 修改头像 | "换头像"、"更新头像" |
| `avatar_updated` | 头像修改完成 | （系统自动触发） |
| `update_password` | 修改密码 | "修改密码"、"换密码" |
| `confirm_password` | 确认新密码 | （二次输入密码） |
| `password_updated` | 密码修改完成 | （系统自动触发） |

---

## 6. 使用流程示例

### 6.1 保存照片记忆（4步流程）

**步骤1：请求保存**
```
POST /api/v1/chat/send
{"text": "我想保存一张照片"}

响应:
{
  "intent": "save_memory",
  "content": "当然可以。请上传一张您想要保存为记忆的照片。",
  "meta": {"needImage": true}
}
```

**步骤2：上传图片**
```
POST /upload/image
file: [图片文件]

响应:
{"success": true, "url": "http://localhost:8000/uploads/images/20250107_143022_uuid.jpg"}
```

**步骤3：发送图片URL**
```
POST /api/v1/chat/send
{"imageUrl": "http://localhost:8000/uploads/images/20250107_143022_uuid.jpg"}

响应:
{
  "intent": "add_description",
  "content": "照片已接收。请告诉我这张照片的描述或者您想要记录的内容。"
}
```

**步骤4：添加描述**
```
POST /api/v1/chat/send
{"text": "这是海边的风景"}

响应:
{
  "intent": "memory_saved",
  "content": "记忆已成功保存...",
  "meta": {
    "memoryId": "65abc123...",
    "labels": ["海边", "风景", "自然"]
  }
}
```

### 6.2 搜索记忆（2种方式）

**方式1：REST API**
```
GET /api/v1/memory/search?q=海边

响应: [匹配的记忆列表]
```

**方式2：对话式**
```
POST /api/v1/chat/send
{"text": "帮我找海边的照片"}

响应:
{
  "intent": "search_memory",
  "content": "找到了3条相关记忆...",
  "meta": {
    "memories": [...]
  }
}
```

### 6.3 编辑记忆（4步流程）

**步骤1：请求编辑**
```
POST /api/v1/chat/send
{"text": "我想编辑一个记忆"}

响应:
{
  "intent": "edit_memory",
  "content": "请选择要编辑的记忆：\n1. 海边的风景\n2. ...",
  "meta": {"memories": [...]}
}
```

**步骤2：选择记忆**
```
POST /api/v1/chat/send
{"text": "1"}

响应:
{
  "intent": "edit_memory",
  "content": "您想修改哪个内容？\n1. 描述\n2. 标签"
}
```

**步骤3：选择字段并提供新值**
```
POST /api/v1/chat/send
{"text": "修改描述"}

响应:
{
  "intent": "ask_new_value",
  "content": "请提供新的描述内容："
}
```

**步骤4：确认修改**
```
POST /api/v1/chat/send
{"text": "美丽的夕阳海滩"}

响应:
{
  "intent": "memory_updated",
  "content": "记忆已成功更新。"
}
```

### 6.4 修改用户信息

**修改名字（2步）：**
```
1. POST /api/v1/chat/send {"text": "改名字"}
   响应: {"intent": "update_name", "content": "请告诉我您的新名字"}

2. POST /api/v1/chat/send {"text": "叫我Mike"}
   响应: {"intent": "name_changed", "content": "好的，已将您的名字更新为：Mike"}
```

**修改头像（3步）：**
```
1. POST /api/v1/chat/send {"text": "换头像"}
2. POST /upload/image [上传图片]
3. POST /api/v1/chat/send {"imageUrl": "..."}
```

**修改密码（3步）：**
```
1. POST /api/v1/chat/send {"text": "修改密码"}
2. POST /api/v1/chat/send {"text": "newpass123"}
3. POST /api/v1/chat/send {"text": "newpass123"}
```

### 6.5 语音转文字流程

```
1. 前端录制语音
2. POST /upload/audio [音频文件]
   响应: {"success": true, "text": "我想保存一张照片", "language": "zh"}
3. 使用返回的 text 调用 POST /api/v1/chat/send
```

---

## 技术栈与实现

- **FastAPI 0.109.0** - Web 框架
- **MongoDB + Motor 3.3.2** - 数据库（异步驱动）
- **OpenAI GPT-4o** - 对话生成和意图识别
- **OpenAI Whisper** - 语音转文字
- **OpenAI text-embedding-3-small** - 文本向量化
- **ChromaDB** - 向量存储（用于语义搜索）
- **JWT (HS256)** - 身份认证（30分钟过期）
- **Bcrypt** - 密码加密

## 数据库结构

### MongoDB Collections

- **users** - 用户信息
  - username, password_hash, name, gender, age
  - avatar_url, created_at, updated_at

- **messages** - 聊天消息
  - user_id, msg_id, sender, intent, content
  - meta, timestamp, type

- **memories** - 照片记忆
  - user_id, image_url, description, labels
  - date, created_at, updated_at

- **conversation_states** - 对话状态
  - user_id, pending_action, memory_id
  - new_password, created_at

### ChromaDB Collections

- **memories_collection** - 记忆向量（用于语义搜索）

## 错误处理

所有接口在出错时返回标准错误格式：

```json
{
  "detail": "Error message here"
}
```

常见状态码：
- `200` - 成功
- `400` - 请求参数错误
- `401` - 未授权（token 无效或过期）
- `404` - 资源不存在
- `500` - 服务器内部错误

## 相关文档

- [README.md](README.md) - 项目说明和快速开始
- [Heart Voice API Documentation.pdf](Heart%20Voice%20API%20Documentation.pdf) - 原始 API 规范

---

**版本**: v1.0.0  
**最后更新**: 2025-01-07
