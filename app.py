import os
import json
import uuid
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from pymongo import MongoClient
import bcrypt
import jwt
from dotenv import load_dotenv
from agent_workflow import run_agent_workflow, initialize_agent_state

load_dotenv()

app = Flask(__name__, static_folder='static', static_url_path='')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-this')
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

client = MongoClient('mongodb://localhost:27017/')
db = client['agentic_workflow']
users_collection = db['users']

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        try:
            if token.startswith('Bearer '):
                token = token.split(' ')[1]
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = data['user_id']
        except:
            return jsonify({'message': 'Token is invalid'}), 401
        return f(current_user, *args, **kwargs)
    return decorated

@app.route('/')
def index():
    return send_from_directory('static', 'login.html')

@app.route('/chat')
def chat_page():
    return send_from_directory('static', 'chat.html')

@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if not username or not email or not password:
        return jsonify({'message': 'Missing required fields'}), 400
    
    if users_collection.find_one({'email': email}):
        return jsonify({'message': 'Email already exists'}), 409
    
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    user_id = str(uuid.uuid4())
    
    user_doc = {
        'user_id': user_id,
        'username': username,
        'email': email,
        'password': hashed_password,
        'created_at': datetime.utcnow(),
        'chats': {}
    }
    
    users_collection.insert_one(user_doc)
    
    token = jwt.encode({
        'user_id': user_id,
        'exp': datetime.utcnow() + timedelta(days=7)
    }, app.config['SECRET_KEY'], algorithm='HS256')
    
    return jsonify({
        'message': 'User created successfully',
        'token': token,
        'user': {'user_id': user_id, 'username': username, 'email': email}
    }), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({'message': 'Missing credentials'}), 400
    
    user = users_collection.find_one({'email': email})
    if not user or not bcrypt.checkpw(password.encode('utf-8'), user['password']):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    token = jwt.encode({
        'user_id': user['user_id'],
        'exp': datetime.utcnow() + timedelta(days=7)
    }, app.config['SECRET_KEY'], algorithm='HS256')
    
    return jsonify({
        'message': 'Login successful',
        'token': token,
        'user': {'user_id': user['user_id'], 'username': user['username'], 'email': user['email']}
    }), 200

@app.route('/api/chats', methods=['GET'])
@token_required
def get_chats(current_user):
    user = users_collection.find_one({'user_id': current_user})
    if not user:
        return jsonify({'message': 'User not found'}), 404
    
    chats = user.get('chats', {})
    chat_list = []
    for chat_id, chat_data in chats.items():
        chat_list.append({
            'chat_id': chat_id,
            'title': chat_data.get('title', 'New Chat'),
            'created_at': chat_data.get('created_at'),
            'last_message': chat_data.get('messages', [])[-1] if chat_data.get('messages') else None
        })
    
    chat_list.sort(key=lambda x: x['created_at'], reverse=True)
    return jsonify({'chats': chat_list}), 200

@app.route('/api/chat/<chat_id>', methods=['GET'])
@token_required
def get_chat(current_user, chat_id):
    user = users_collection.find_one({'user_id': current_user})
    if not user:
        return jsonify({'message': 'User not found'}), 404
    
    chat = user.get('chats', {}).get(chat_id)
    if not chat:
        return jsonify({'message': 'Chat not found'}), 404
    
    return jsonify({'chat': chat}), 200

@app.route('/api/chat', methods=['POST'])
@token_required
def create_chat(current_user):
    chat_id = str(uuid.uuid4())
    chat_data = {
        'title': 'New Chat',
        'created_at': datetime.utcnow().isoformat(),
        'messages': [],
        'project_data': None
    }
    
    users_collection.update_one(
        {'user_id': current_user},
        {'$set': {f'chats.{chat_id}': chat_data}}
    )
    
    return jsonify({'chat_id': chat_id, 'chat': chat_data}), 201

@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

@socketio.on('join_chat')
def handle_join_chat(data):
    chat_id = data.get('chat_id')
    if chat_id:
        join_room(chat_id)
        print(f'Client joined chat: {chat_id}')

@socketio.on('send_message')
def handle_message(data):
    try:
        user_id = data.get('user_id')
        chat_id = data.get('chat_id')
        message = data.get('message')
        
        if not all([user_id, chat_id, message]):
            emit('error', {'message': 'Missing required fields'})
            return
        
        user_message = {
            'id': str(uuid.uuid4()),
            'type': 'user',
            'content': message,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        users_collection.update_one(
            {'user_id': user_id},
            {
                '$push': {f'chats.{chat_id}.messages': user_message},
                '$set': {f'chats.{chat_id}.title': message[:50]}
            }
        )
        
        emit('message_received', user_message, room=chat_id)
        
        def agent_callback(agent_name, content, is_final=False, project_plan=None, code_data=None):
            agent_message = {
                'id': str(uuid.uuid4()),
                'type': 'agent',
                'agent': agent_name,
                'content': content,
                'timestamp': datetime.utcnow().isoformat(),
                'is_final': is_final,
                'project_plan': project_plan,
                'code_data': code_data
            }
            
            users_collection.update_one(
                {'user_id': user_id},
                {'$push': {f'chats.{chat_id}.messages': agent_message}}
            )
            
            socketio.emit('agent_response', agent_message, room=chat_id)
        
        run_agent_workflow(message, agent_callback)
        
    except Exception as e:
        print(f'Error in handle_message: {str(e)}')
        emit('error', {'message': str(e)})

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
