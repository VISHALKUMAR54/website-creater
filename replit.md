# Multi-Agent Interaction: Creating Websites with Ease

## Overview

This is an AI-driven website creation system that leverages multiple specialized AI agents to collaboratively build web applications. The system features a modern ChatGPT-like interface where users can interact with various agents (Supervisor, Research, Planner, UI/UX, Coder, Tester, and Documentation) that work together to transform natural language requirements into complete web applications.

The application provides two primary interaction modes:
1. **Chat Mode**: Standard conversational interface for general queries and code generation
2. **Project Creation Mode**: Split-view interface with interactive project planning, real-time code generation, and preview capabilities

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture

**Technology Stack**: HTML5, CSS3 (Tailwind CSS), Vanilla JavaScript

**Key Design Patterns**:
- **Dynamic UI States**: The interface transitions between three states:
  - Centered message field (initial/empty state)
  - Bottom-anchored chat (conversation mode)
  - Split-view layout (project creation mode)
- **Real-time Communication**: WebSocket-based messaging using Socket.IO for live agent responses and code streaming
- **Component-based Structure**: Separate concerns for authentication (login.html), chat interface (chat.html), and styling (chat.css)
- **Code Presentation**: Syntax highlighting via Highlight.js with copy-to-clipboard functionality

**Rationale**: Vanilla JavaScript was chosen over frameworks to minimize complexity and bundle size, while Tailwind CSS provides rapid UI development with utility-first styling. The dynamic state management mimics familiar chat interfaces (ChatGPT, Gemini) for intuitive user experience.

### Backend Architecture

**Technology Stack**: Flask (Python), Flask-SocketIO, Flask-CORS

**Key Design Patterns**:
- **RESTful API + WebSockets Hybrid**: REST endpoints for authentication and CRUD operations, WebSockets for real-time agent communication
- **JWT Authentication**: Token-based authentication with bearer token pattern for stateless session management
- **Decorator Pattern**: `@token_required` decorator for protecting endpoints
- **Agent Workflow Orchestration**: Separate `agent_workflow.py` module manages multi-agent collaboration using LangGraph

**Core Components**:
1. **app.py**: Main Flask application with authentication, routing, and WebSocket handlers
2. **agent_workflow.py**: Multi-agent orchestration using LangGraph StateGraph
3. **main.py**: Simple Flask entry point (appears to be initial/alternative configuration)

**Rationale**: Flask provides lightweight, flexible backend framework ideal for AI integrations. SocketIO enables bidirectional real-time communication necessary for streaming agent responses. The separation of agent workflow logic allows independent scaling and testing of AI components.

### Multi-Agent System Architecture

**Framework**: LangGraph with LangChain integration

**Agent Orchestration**:
- **State Management**: TypedDict-based `AgentState` tracks messages, current agent, task progress, and artifacts (research, plans, code, documentation)
- **Agent Roles**:
  - Supervisor: Task delegation and workflow coordination
  - Research: Technology stack analysis and recommendations
  - Planner: Project architecture and planning
  - UI/UX: Frontend design and code generation
  - Coder: Backend implementation
  - Tester: Code optimization and security
  - Documentation: Project documentation generation

**Design Decisions**:
- **StateGraph Pattern**: Enables complex multi-agent workflows with conditional routing
- **Memory Checkpointing**: MemorySaver provides conversation persistence
- **Retry Logic**: Tenacity library handles rate limiting and network errors (DuckDuckGo search, API calls)
- **LLM Provider**: Groq with llama-3.1-8b-instant model for fast inference

**Rationale**: LangGraph provides structured agent collaboration versus simple prompt chaining. The state machine approach ensures deterministic workflows while allowing dynamic agent selection. Groq was chosen for speed, crucial for real-time user experience.

### Authentication & Session Management

**Implementation**:
- **Password Security**: bcrypt for hashing with salt
- **Token Generation**: JWT with HS256 algorithm
- **Session Duration**: Configurable via token expiry (datetime + timedelta)
- **Frontend Storage**: localStorage for token and user object persistence

**Security Considerations**:
- CORS enabled for cross-origin requests (development flexibility)
- Secret key configuration via environment variables
- Token validation on protected routes

**Trade-offs**: JWT chosen over session-based auth for scalability (stateless) but requires careful token expiry management and HTTPS in production.

### Data Storage

**Database**: MongoDB (localhost instance)

**Schema Design**:
```
agentic_workflow (database)
  └── users (collection)
       └── {user_id} (document/collection pattern)
            └── {chat_id} (sub-collection)
                 ├── user_prompts
                 ├── agent_responses
                 └── metadata (timestamps, feedback)
```

**Design Rationale**:
- **Nested Structure**: User-centric data organization with chat sessions as sub-collections
- **Document Model**: Flexible schema for varying agent response formats
- **NoSQL Choice**: MongoDB selected for schema flexibility (agent outputs vary significantly) and native JSON support (easier frontend integration)

**Alternative Considered**: Relational database (PostgreSQL) would provide better data integrity and relationships but less flexibility for evolving agent output formats.

### Real-Time Communication Flow

**WebSocket Events**:
- `join_chat`: User joins specific chat room
- `send_message`: User submits prompt
- `agent_response`: Server streams agent outputs
- `project_update`: Real-time project creation updates
- `code_generated`: Code artifact delivery

**Message Flow**:
1. Frontend sends prompt via WebSocket
2. Backend triggers agent workflow
3. Agents process sequentially/conditionally
4. Each agent emits progress updates
5. Frontend updates UI in real-time

**Rationale**: WebSocket bidirectional communication enables streaming responses essential for LLM output display. Room-based architecture allows multiple concurrent chat sessions.

### Project Creation Workflow

**Mode Transition Logic**:
1. User submits website/app creation request
2. System detects project intent (keyword matching)
3. UI transitions to project plan view
4. User edits/approves plan
5. Split-view activates (feedback panel + code/preview)
6. Agents generate code iteratively
7. Real-time preview updates

**State Management**:
- `isProjectMode`: Boolean flag triggers UI transformation
- `projectPlanData`: Stores editable plan structure
- `implementable`: Agent state determines if requirements are feasible

**Design Decision**: Separate project mode provides focused workflow for complex website creation versus general chat queries.

## External Dependencies

### AI/ML Services
- **Groq API**: LLM inference provider (llama-3.1-8b-instant model)
  - API Key required via environment variable `GROQ_API_KEY`
  - Used for all agent reasoning and code generation
- **LangChain/LangGraph**: Agent orchestration framework
  - ChatGroq integration for Groq models
  - StateGraph for multi-agent workflows
  - Message types: AIMessage, HumanMessage

### Search & Research
- **DuckDuckGo Search API**: Web research for technology recommendations
  - Rate limiting handled via tenacity retry logic
  - Fallback mechanisms for RatelimitException

### Frontend Libraries
- **Socket.IO Client** (v4.5.4): WebSocket communication
- **Tailwind CSS**: Utility-first CSS framework (CDN)
- **Highlight.js** (v11.9.0): Code syntax highlighting
  - GitHub Dark theme for code blocks

### Backend Packages
- **Flask**: Web framework
- **Flask-SocketIO**: WebSocket support for Flask
- **Flask-CORS**: Cross-origin resource sharing
- **PyMongo**: MongoDB driver for Python
- **bcrypt**: Password hashing
- **PyJWT**: JSON Web Token implementation
- **python-dotenv**: Environment variable management
- **tenacity**: Retry/backoff logic for API calls

### Database
- **MongoDB**: Document database (localhost:27017)
  - Database name: `agentic_workflow`
  - Collections: `users` with nested chat documents
  - No authentication configured (development setup)

### Development Dependencies
- **python-dotenv**: Loads environment variables from `.env` file
- Required environment variables:
  - `GROQ_API_KEY`: Groq LLM API access
  - `SECRET_KEY`: JWT signing key (defaults to 'your-secret-key-change-this')

### Network Requirements
- Localhost MongoDB instance on port 27017
- Internet access for:
  - CDN resources (Tailwind, Socket.IO, Highlight.js)
  - Groq API calls
  - DuckDuckGo search queries

## Recent Changes

### October 23, 2025 - Complete Multi-Agent System Implementation
- **Frontend**: Created ChatGPT-like interface with beautiful gradient UI, centered message field, sidebar navigation
- **Authentication**: Implemented secure login/signup with bcrypt password hashing and JWT tokens
- **Backend**: Built Flask API with RESTful endpoints and WebSocket support for real-time agent communication
- **Multi-Agent Workflow**: Integrated LangGraph with 7 specialized agents (Supervisor, Research, Planner, UI/UX, Coder, Tester, Documentation)
- **Project Creation Mode**: Implemented editable project plan view and split-view interface with code/preview tabs
- **Security Fixes**: 
  - Fixed critical authentication bypass by implementing per-connection JWT verification using Flask-SocketIO sessions
  - Eliminated global callback race condition by using closures and per-workflow callbacks
  - Added background threading for agent workflows to prevent Socket.IO blocking
- **Database**: Set up MongoDB with proper schema for users, chats, and messages
- **Error Handling**: Comprehensive error handling throughout the application