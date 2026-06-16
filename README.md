# 聊天系统 - DyChat

一个基于Python WebSocket的实时聊天系统，支持群聊、端到端加密、本地消息存储和RESTful API管理。

## 功能特性

### 用户端
- 用户登录/登出
- 群聊功能
- 文字和图片消息支持
- 本地消息存储（最多500条）
- 登录凭证本地存储
- 实时消息推送

### 管理端
- 用户管理（增删改查）
- 群组管理（创建、修改、删除）
- 群成员管理
- 群发消息功能
- 消息转发URL配置
- 完整的RESTful API

### 服务端
- WebSocket实时通信
- 用户身份验证
- 消息转发功能
- 群组和用户数据存储
- HTTP API接口
- 端到端加密支持

## 安装和运行

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 运行服务端
```bash
python server.py
```

### 3. 访问系统

- **用户端**: http://localhost:8080/
- **管理端**: http://localhost:8080/admin.html

默认管理员账号:
- 用户名: `admin`
- 密码: `admin123`

## API文档

### 用户管理

#### 获取所有用户
```
GET /api/users
```

#### 添加用户
```
POST /api/users/add
Content-Type: application/json

{
  "username": "user1",
  "password": "password123"
}
```

#### 修改用户密码
```
POST /api/users/update
Content-Type: application/json

{
  "username": "user1",
  "new_password": "newpassword123"
}
```

#### 删除用户
```
POST /api/users/delete
Content-Type: application/json

{
  "username": "user1"
}
```

### 群组管理

#### 获取所有群组
```
GET /api/groups
```

#### 创建群组
```
POST /api/groups/add
Content-Type: application/json

{
  "group_name": "My Group"
}
```

#### 修改群组名称
```
POST /api/groups/update
Content-Type: application/json

{
  "old_name": "Old Group",
  "new_name": "New Group"
}
```

#### 删除群组
```
POST /api/groups/delete
Content-Type: application/json

{
  "group_name": "My Group"
}
```

#### 添加用户到群组
```
POST /api/groups/add_user
Content-Type: application/json

{
  "username": "user1",
  "group_name": "My Group"
}
```

#### 发送群组消息
```
POST /api/groups/send_message
Content-Type: application/json

{
  "group_name": "My Group",
  "message": "Hello everyone!",
  "type": "text"  // or "image"
}
```

### 其他接口

#### 设置转发URL
```
POST /api/set_forward_url
Content-Type: application/json

{
  "forward_url": "http://example.com/forward"
}
```

#### 接收并转发消息
```
POST /api/receive_message
Content-Type: application/json

{
  "username": "external",
  "group_name": "My Group",
  "message": "Hello!",
  "type": "text"
}
```

## WebSocket消息格式

### 连接和登录
```json
{
  "action": "login",
  "username": "user1",
  "password": "password123"
}
```

### 获取群组列表
```json
{
  "action": "get_groups"
}
```

### 加入群组
```json
{
  "action": "join_group",
  "group_name": "My Group"
}
```

### 发送消息
```json
{
  "action": "send_message",
  "group_name": "My Group",
  "message": "Hello!",
  "type": "text"
}
```

## 数据存储

所有数据存储在 `data/` 目录下的 `config.json` 文件中，包括：
- 用户账号（密码已加密）
- 群组列表
- 群组成员
- 转发URL配置

## 项目结构

```
dychat/
├── server.py              # 服务端主程序
├── requirements.txt       # Python依赖
├── README.md             # 项目文档
├── data/                 # 数据目录
│   └── config.json       # 配置和数据文件
└── static/               # 静态文件
    ├── index.html        # 用户端
    └── admin.html        # 管理端
```
