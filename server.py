import asyncio
import websockets
import json
import hashlib
import os
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from aiohttp import web
import aiohttp
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CONFIG_FILE = 'data/config.json'
DATA_DIR = 'data'

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Load or create config
def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        'forward_url': '',
        'users': {},
        'groups': {},
        'group_members': {}
    }

def save_config(config):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

# Load initial config
config = load_config()

# Create default admin if not exists
if 'admin' not in config['users']:
    config['users']['admin'] = hashlib.sha256('admin123'.encode()).hexdigest()
    save_config(config)

# Connected clients
connected_clients = {}

# Encryption helper
def derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))

def encrypt_message(message: str, key: bytes) -> str:
    f = Fernet(key)
    return f.encrypt(message.encode()).decode()

def decrypt_message(encrypted: str, key: bytes) -> str:
    f = Fernet(key)
    return f.decrypt(encrypted.encode()).decode()

# WebSocket handler
async def websocket_handler(websocket, path):
    username = None
    try:
        async for message in websocket:
            data = json.loads(message)
            action = data.get('action')
            
            if action == 'login':
                username = data.get('username')
                password = data.get('password')
                
                if username in config['users']:
                    hashed_pw = hashlib.sha256(password.encode()).hexdigest()
                    if hashed_pw == config['users'][username]:
                        connected_clients[username] = websocket
                        await websocket.send(json.dumps({
                            'action': 'login_success',
                            'username': username
                        }))
                        logger.info(f"User {username} connected")
                    else:
                        await websocket.send(json.dumps({
                            'action': 'login_failed',
                            'message': 'Invalid password'
                        }))
                else:
                    await websocket.send(json.dumps({
                        'action': 'login_failed',
                        'message': 'User not found'
                    }))
            
            elif action == 'join_group':
                group_name = data.get('group_name')
                if group_name in config['groups']:
                    if username in config['group_members'].get(group_name, []):
                        await websocket.send(json.dumps({
                            'action': 'group_joined',
                            'group_name': group_name
                        }))
                    else:
                        await websocket.send(json.dumps({
                            'action': 'error',
                            'message': 'Not a member of this group'
                        }))
                else:
                    await websocket.send(json.dumps({
                        'action': 'error',
                        'message': 'Group not found'
                    }))
            
            elif action == 'send_message':
                group_name = data.get('group_name')
                message_content = data.get('message')
                message_type = data.get('type', 'text')
                
                if group_name in config['groups']:
                    if username in config['group_members'].get(group_name, []):
                        # Forward message if configured
                        if config.get('forward_url'):
                            try:
                                async with aiohttp.ClientSession() as session:
                                    await session.post(
                                        config['forward_url'],
                                        json={
                                            'username': username,
                                            'group_name': group_name,
                                            'message': message_content,
                                            'type': message_type,
                                            'timestamp': asyncio.get_event_loop().time()
                                        }
                                    )
                            except Exception as e:
                                logger.error(f"Failed to forward message: {e}")
                        
                        # Broadcast to group members
                        for member in config['group_members'].get(group_name, []):
                            if member in connected_clients and member != username:
                                await connected_clients[member].send(json.dumps({
                                    'action': 'new_message',
                                    'username': username,
                                    'group_name': group_name,
                                    'message': message_content,
                                    'type': message_type
                                }))
                        
                        await websocket.send(json.dumps({
                            'action': 'message_sent',
                            'group_name': group_name
                        }))
                    else:
                        await websocket.send(json.dumps({
                            'action': 'error',
                            'message': 'Not a member of this group'
                        }))
                else:
                    await websocket.send(json.dumps({
                        'action': 'error',
                        'message': 'Group not found'
                    }))
            
            elif action == 'get_groups':
                user_groups = [
                    group_name for group_name, members in config['group_members'].items()
                    if username in members
                ]
                await websocket.send(json.dumps({
                    'action': 'groups_list',
                    'groups': user_groups
                }))
            
    except websockets.exceptions.ConnectionClosed:
        if username in connected_clients:
            del connected_clients[username]
            logger.info(f"User {username} disconnected")
    except Exception as e:
        logger.error(f"Error in websocket handler: {e}")

# HTTP API handlers
async def api_get_users(request):
    return web.json_response({
        'users': list(config['users'].keys())
    })

async def api_add_user(request):
    data = await request.json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return web.json_response({'error': 'Username and password required'}, status=400)
    
    if username in config['users']:
        return web.json_response({'error': 'User already exists'}, status=400)
    
    config['users'][username] = hashlib.sha256(password.encode()).hexdigest()
    save_config(config)
    return web.json_response({'success': True, 'username': username})

async def api_update_user(request):
    data = await request.json()
    username = data.get('username')
    new_password = data.get('new_password')
    
    if username not in config['users']:
        return web.json_response({'error': 'User not found'}, status=404)
    
    config['users'][username] = hashlib.sha256(new_password.encode()).hexdigest()
    save_config(config)
    return web.json_response({'success': True})

async def api_delete_user(request):
    data = await request.json()
    username = data.get('username')
    
    if username not in config['users']:
        return web.json_response({'error': 'User not found'}, status=404)
    
    # Remove user from all groups
    for group_name in config['group_members']:
        if username in config['group_members'][group_name]:
            config['group_members'][group_name].remove(username)
    
    del config['users'][username]
    save_config(config)
    return web.json_response({'success': True})

async def api_get_groups(request):
    return web.json_response({
        'groups': [
            {
                'name': group_name,
                'members': config['group_members'].get(group_name, [])
            }
            for group_name in config['groups']
        ]
    })

async def api_add_group(request):
    data = await request.json()
    group_name = data.get('group_name')
    
    if not group_name:
        return web.json_response({'error': 'Group name required'}, status=400)
    
    if group_name in config['groups']:
        return web.json_response({'error': 'Group already exists'}, status=400)
    
    config['groups'][group_name] = True
    config['group_members'][group_name] = []
    save_config(config)
    return web.json_response({'success': True, 'group_name': group_name})

async def api_update_group(request):
    data = await request.json()
    old_name = data.get('old_name')
    new_name = data.get('new_name')
    
    if old_name not in config['groups']:
        return web.json_response({'error': 'Group not found'}, status=404)
    
    # Update group name
    config['groups'][new_name] = True
    del config['groups'][old_name]
    
    # Update group members
    if old_name in config['group_members']:
        config['group_members'][new_name] = config['group_members'][old_name]
        del config['group_members'][old_name]
    
    save_config(config)
    return web.json_response({'success': True})

async def api_delete_group(request):
    data = await request.json()
    group_name = data.get('group_name')
    
    if group_name not in config['groups']:
        return web.json_response({'error': 'Group not found'}, status=404)
    
    del config['groups'][group_name]
    if group_name in config['group_members']:
        del config['group_members'][group_name]
    
    save_config(config)
    return web.json_response({'success': True})

async def api_add_user_to_group(request):
    data = await request.json()
    username = data.get('username')
    group_name = data.get('group_name')
    
    if username not in config['users']:
        return web.json_response({'error': 'User not found'}, status=404)
    
    if group_name not in config['groups']:
        return web.json_response({'error': 'Group not found'}, status=404)
    
    if group_name not in config['group_members']:
        config['group_members'][group_name] = []
    
    if username not in config['group_members'][group_name]:
        config['group_members'][group_name].append(username)
        save_config(config)
    
    return web.json_response({'success': True})

async def api_send_group_message(request):
    data = await request.json()
    group_name = data.get('group_name')
    message_content = data.get('message')
    message_type = data.get('type', 'text')
    
    if group_name not in config['groups']:
        return web.json_response({'error': 'Group not found'}, status=404)
    
    # Broadcast to group members
    for member in config['group_members'].get(group_name, []):
        if member in connected_clients:
            await connected_clients[member].send(json.dumps({
                'action': 'new_message',
                'username': 'System',
                'group_name': group_name,
                'message': message_content,
                'type': message_type
            }))
    
    return web.json_response({'success': True})

async def api_set_forward_url(request):
    data = await request.json()
    forward_url = data.get('forward_url', '')
    config['forward_url'] = forward_url
    save_config(config)
    return web.json_response({'success': True})

async def api_receive_message(request):
    data = await request.json()
    username = data.get('username', 'System')
    group_name = data.get('group_name')
    message_content = data.get('message')
    message_type = data.get('type', 'text')
    
    if group_name not in config['groups']:
        return web.json_response({'error': 'Group not found'}, status=404)
    
    # Forward message if configured
    if config.get('forward_url'):
        try:
            async with aiohttp.ClientSession() as session:
                await session.post(
                    config['forward_url'],
                    json=data
                )
        except Exception as e:
            logger.error(f"Failed to forward received message: {e}")
    
    # Broadcast to group members
    for member in config['group_members'].get(group_name, []):
        if member in connected_clients:
            await connected_clients[member].send(json.dumps({
                'action': 'new_message',
                'username': username,
                'group_name': group_name,
                'message': message_content,
                'type': message_type
            }))
    
    return web.json_response({'success': True})

# Main server setup
async def main():
    # Setup HTTP server
    app = web.Application()
    
    # User API routes
    app.router.add_get('/api/users', api_get_users)
    app.router.add_post('/api/users/add', api_add_user)
    app.router.add_post('/api/users/update', api_update_user)
    app.router.add_post('/api/users/delete', api_delete_user)
    
    # Group API routes
    app.router.add_get('/api/groups', api_get_groups)
    app.router.add_post('/api/groups/add', api_add_group)
    app.router.add_post('/api/groups/update', api_update_group)
    app.router.add_post('/api/groups/delete', api_delete_group)
    app.router.add_post('/api/groups/add_user', api_add_user_to_group)
    app.router.add_post('/api/groups/send_message', api_send_group_message)
    
    # Other API routes
    app.router.add_post('/api/set_forward_url', api_set_forward_url)
    app.router.add_post('/api/receive_message', api_receive_message)
    
    # Static files
    app.router.add_static('/', './static')
    
    # Run both servers
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 8080)
    await site.start()
    
    # WebSocket server
    ws_server = await websockets.serve(websocket_handler, '0.0.0.0', 8765)
    
    logger.info("Server started!")
    logger.info("WebSocket server on ws://0.0.0.0:8765")
    logger.info("HTTP server on http://0.0.0.0:8080")
    
    await asyncio.Future()  # Run forever

if __name__ == "__main__":
    asyncio.run(main())
