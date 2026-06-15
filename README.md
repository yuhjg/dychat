# pychat - WebSocket 聊天系统

基于 Python WebSocket 的加密聊天服务，支持群聊功能。

## 功能特性

- 用户登录与身份管理
- 群聊功能，支持加入/离开群组
- 群消息实时广播（**已修复群聊消息无法被其他成员接收的问题**）
- 现代化 HTML5 客户端界面
- 支持多个用户同时在线聊天

## 修复内容

### 群聊消息转发问题修复

在 `server.py` 中，我们重点修复了群聊消息无法被其他成员接收的问题：

1. **修复了 `broadcast_to_group` 方法**：该方法现在会正确遍历群组成员列表，并向所有成员发送消息（排除发送者自己）
2. **增加了详细的日志记录**：帮助调试消息转发流程
3. **优化了消息发送机制**：使用 `asyncio.gather` 并行发送消息，提高效率
4. **增加了 `_safe_send` 辅助方法**：处理单个连接发送失败的情况，避免影响其他用户

### 关键修复代码

```python
async def broadcast_to_group(self, group_id: str, sender: str, content: str, exclude_user: Optional[User] = None):
    if group_id not in self.groups:
        return
    
    logger.info(f"Broadcasting to group {group_id} from {sender}: {content[:50]}...")
    
    message = {
        "type": "message",
        "sender": sender,
        "group_id": group_id,
        "content": content,
        "timestamp": asyncio.get_event_loop().time()
    }
    
    group = self.groups[group_id]
    tasks = []
    for user_id in group.members:
        if user_id in self.users:
            user = self.users[user_id]
            if exclude_user and user.id == exclude_user.id:
                continue
            tasks.append(self._safe_send(user.websocket, json.dumps(message)))
    
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
```

## 安装与运行

### 1. 安装依赖

```bash
cd pychat
pip install -r requirements.txt
```

### 2. 启动服务端

```bash
python server.py
```

WebSocket 服务将在 `ws://localhost:8765` 启动。

### 3. 启动 HTTP 服务器（用于提供客户端页面）

在另一个终端窗口中运行：

```bash
python http_server.py
```

或者使用 Python 内置的 HTTP 服务器：

```bash
python -m http.server 8000
```

### 4. 访问客户端

打开浏览器，访问：`http://localhost:8000/client.html`

打开多个浏览器窗口或标签页，使用不同的用户名登录，即可测试群聊功能！

## 使用说明

1. 输入用户名登录
2. 默认会加入 "General" 群组
3. 在输入框中输入消息并发送
4. 所有群组成员都将收到你的消息
5. 可以在顶部下拉菜单中切换或创建新群组

## 项目结构

```
pychat/
├── server.py          # WebSocket 聊天服务端
├── client.html        # 聊天客户端界面
├── http_server.py     # 简单的 HTTP 服务器
├── requirements.txt   # Python 依赖
└── README.md          # 项目说明文档
```
