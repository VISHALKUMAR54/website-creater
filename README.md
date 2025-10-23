# Multi-Agent Interaction: Creating Websites with Ease

A powerful AI-driven website creation system that uses multiple specialized agents to collaboratively build web applications. Features a modern ChatGPT-like interface with real-time agent collaboration visualization.

## Features

### 🤖 Multi-Agent System
- **Supervisor Agent**: Orchestrates the workflow and delegates tasks
- **Research Agent**: Analyzes requirements and suggests tech stacks
- **Planner Agent**: Creates detailed project plans and architecture
- **UI/UX Agent**: Designs and generates frontend code
- **Coder Agent**: Develops backend and database implementations
- **Tester Agent**: Optimizes code for performance and security
- **Documentation Agent**: Creates comprehensive project documentation

### 💬 Modern Chat Interface
- ChatGPT-like user experience with centered message field
- Smooth animations and transitions
- Real-time agent responses via WebSocket
- Code blocks with syntax highlighting and copy functionality
- Sidebar with chat history and search

### 🎨 Project Creation Mode
- Interactive project plan view with editable fields
- Visual project flow with step-by-step breakdown
- Tech stack customization (Frontend, Backend, Database)
- Split-view development interface

### 🔄 Real-Time Collaboration
- Live code generation display
- Project updates stream
- Code and Preview tabs for immediate feedback
- Multiple file support with syntax highlighting

## Tech Stack

### Frontend
- HTML5, CSS3, JavaScript
- Tailwind CSS for styling
- Socket.IO for real-time communication
- Highlight.js for code syntax highlighting

### Backend
- Flask (Python web framework)
- Flask-SocketIO for WebSocket support
- Flask-CORS for cross-origin requests
- JWT authentication
- bcrypt for password hashing

### AI/ML
- LangChain & LangGraph for agent orchestration
- Groq API for LLM inference (Llama 3.1)
- DuckDuckGo Search for web research
- Tenacity for retry logic

### Database
- MongoDB (localhost) with PyMongo
- Schema: `agentic_workflow` → `users` → `{user_id}` → `chats` → `{chat_id}`

## Project Structure

```
.
├── app.py                      # Flask application with API routes
├── agent_workflow.py           # Multi-agent system implementation
├── static/
│   ├── login.html             # Login/Signup page
│   ├── chat.html              # Main chat interface
│   ├── css/
│   │   └── chat.css           # Custom styles
│   └── js/
│       ├── auth.js            # Authentication logic
│       └── chat.js            # Chat interface logic
├── .env                       # Environment variables
├── .env.example               # Environment template
└── README.md                  # This file
```

## Installation

### Prerequisites
- Python 3.11+
- MongoDB
- Groq API Key

### Setup Steps

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd <project-directory>
   ```

2. **Install Python dependencies**
   ```bash
   poetry install
   # or
   pip install flask flask-cors flask-socketio pymongo bcrypt pyjwt python-dotenv langchain-groq langchain-core langgraph duckduckgo-search tenacity
   ```

3. **Start MongoDB**
   ```bash
   mkdir -p ~/mongodb/data
   mongod --dbpath ~/mongodb/data --port 27017
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your credentials:
   # GROQ_API_KEY=your_groq_api_key_here
   # SECRET_KEY=your_secret_key_here
   ```

5. **Run the application**
   ```bash
   python app.py
   ```

6. **Access the application**
   Open your browser and navigate to: `http://localhost:5000`

## Usage

### Getting Started

1. **Sign Up / Login**
   - Create a new account or login with existing credentials
   - Credentials are securely stored in MongoDB with bcrypt hashing

2. **Start a New Chat**
   - Click "New Chat" to start a fresh conversation
   - Chat history is automatically saved

3. **Normal Chat Mode**
   - Ask general questions or have conversations with the AI
   - Code blocks are automatically formatted with syntax highlighting
   - Use the copy button to copy code snippets

4. **Website Creation Mode**
   - Describe the website you want to create
   - Example: "Create a modern e-commerce website for selling shoes"
   - The system will:
     1. Research best practices and tech stacks
     2. Generate a detailed project plan
     3. Show an editable plan with project flow
     4. Allow you to proceed with development
   - After proceeding, watch agents collaborate in real-time
   - View generated code in the Code tab
   - Preview the result in the Preview tab

### Features in Detail

#### Project Plan View
- **Project Title**: Editable project name
- **Project Flow**: Step-by-step development plan
- **Tech Stack**: Customize Frontend, Backend, and Database choices
- **Proceed Button**: Start the multi-agent development process

#### Split View
- **Left Panel**: Real-time project updates from agents
- **Right Panel**: 
  - Code tab: View generated files with syntax highlighting
  - Preview tab: See the rendered output

## API Endpoints

### Authentication
- `POST /api/signup` - Create new user account
- `POST /api/login` - Login with credentials

### Chat Management
- `GET /api/chats` - Get all user chats (requires auth)
- `GET /api/chat/<chat_id>` - Get specific chat (requires auth)
- `POST /api/chat` - Create new chat (requires auth)

### WebSocket Events
- `connect` - Client connection
- `disconnect` - Client disconnection
- `join_chat` - Join a chat room
- `send_message` - Send a message to agents
- `message_received` - Receive user messages
- `agent_response` - Receive agent responses
- `error` - Error messages

## Database Schema

```
agentic_workflow (database)
  └── users (collection)
       └── {user_id} (document)
            ├── user_id: string
            ├── username: string
            ├── email: string
            ├── password: hashed_string
            ├── created_at: datetime
            └── chats: object
                 └── {chat_id}: object
                      ├── title: string
                      ├── created_at: string
                      ├── messages: array
                      │    └── {
                      │         id: string,
                      │         type: 'user' | 'agent',
                      │         content: string,
                      │         timestamp: string,
                      │         agent?: string,
                      │         project_plan?: object,
                      │         code_data?: object
                      │        }
                      └── project_data: object | null
```

## Environment Variables

Create a `.env` file with the following variables:

```env
# Required
GROQ_API_KEY=your_groq_api_key_here
SECRET_KEY=your_secret_key_for_jwt_here  # IMPORTANT: Use a strong, random key in production

# Optional (defaults shown)
MONGODB_URI=mongodb://localhost:27017/
```

**IMPORTANT**: The `SECRET_KEY` is critical for JWT and session security. Generate a strong random key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Security Features

- **Password Hashing**: bcrypt with salt rounds
- **JWT Authentication**: Secure token-based auth with 7-day expiry
- **Input Sanitization**: Query sanitization for web searches
- **CORS Configuration**: Controlled cross-origin requests
- **Environment Variables**: Sensitive data in .env (not committed)

## Troubleshooting

### MongoDB Connection Issues
```bash
# Check if MongoDB is running
ps aux | grep mongod

# Start MongoDB if not running
mongod --dbpath ~/mongodb/data --port 27017
```

### GROQ API Key Issues
- Ensure `GROQ_API_KEY` is set in `.env`
- Get your API key from: https://console.groq.com

### Port Already in Use
```bash
# Find process using port 5000
lsof -i :5000

# Kill the process
kill -9 <PID>
```

## Development

### Running in Debug Mode
The application runs in debug mode by default. For production, use:
```bash
gunicorn --worker-class eventlet -w 1 --bind 0.0.0.0:5000 app:app
```

### Adding New Agents
1. Create agent node function in `agent_workflow.py`
2. Add node to workflow graph
3. Update supervisor logic to route to new agent
4. Update router function with new agent name

## Future Enhancements

- [ ] User profile management
- [ ] Project export functionality
- [ ] Multiple LLM provider support
- [ ] Advanced code preview with live reload
- [ ] Project templates library
- [ ] Collaboration features (share projects)
- [ ] Deploy generated projects directly
- [ ] Voice input support

## License

This project is licensed under the MIT License.

## Acknowledgments

- Built with LangChain and LangGraph
- Powered by Groq and Llama 3.1
- UI inspired by ChatGPT and modern chat interfaces
