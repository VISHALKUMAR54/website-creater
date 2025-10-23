import os
import json
import uuid
import traceback
from typing import Dict, Annotated, TypedDict, Literal, Optional, Callable, List
from datetime import datetime
from dotenv import load_dotenv
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from duckduckgo_search import DDGS
from duckduckgo_search.exceptions import RatelimitException
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, HumanMessage, BaseMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END, add_messages
from langgraph.checkpoint.memory import MemorySaver

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    print("⚠️ Warning: GROQ_API_KEY not set. Agent workflow will not function.")
    llm = None
    checkpointer = None
else:
    llm = ChatGroq(temperature=0, model_name="llama-3.1-8b-instant")
    checkpointer = MemorySaver()

class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    next_agent: str
    current_task: str
    implementable: bool
    research: str
    plan: str
    design_ui: str
    website_code: str
    optimized_code: str
    docs: str
    is_mobile: bool
    project_name: str
    loop_counter: int

class NetworkError(Exception):
    pass

@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    retry=retry_if_exception_type(NetworkError)
)
def safe_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict] = None,
    params: Optional[Dict] = None,
    json_body: Optional[Dict] = None,
    timeout: int = 20
) -> Dict:
    try:
        if method.upper() == "GET":
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
        else:
            resp = requests.post(url, headers=headers, json=json_body, timeout=timeout)
        resp.raise_for_status()
        try:
            return resp.json()
        except ValueError:
            return {"ok": True, "text": resp.text}
    except requests.exceptions.RequestException as e:
        raise NetworkError(f"Network/API error: {e}")

def sanitize_query(q: str) -> str:
    return q.replace(";", "").replace("'", "").replace("<", "").strip()

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=3, max=20))
def web_search(query: str) -> str:
    query = sanitize_query(query)
    try:
        with DDGS() as ddgs:
            results = [r for r in ddgs.text(query, max_results=5)]
        return json.dumps(results, indent=2)
    except RatelimitException:
        return json.dumps(
            [{"title": "Rate Limit Hit",
              "body": "Fallback: Next.js, Tailwind CSS, Flask API, PostgreSQL."}],
            indent=2
        )
    except Exception as e:
        return json.dumps(
            [{"title": "Search Error", "body": f"Fallback due to error: {str(e)}"}],
            indent=2
        )

def run_system_prompt(system_prompt: str, task: str) -> str:
    if not llm:
        return "LLM not configured. Please set GROQ_API_KEY."
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{task}")
    ])
    pv = prompt.invoke({"task": task})
    messages = pv.messages
    resp = llm.invoke(messages)
    return resp.content if hasattr(resp, "content") else str(resp)

SUPERVISOR_PROMPT = """
You are the Supervisor Agent.

You have two modes:

1. Chatbot Mode
   - If the user is greeting, joking, thanking, or making small talk, respond conversationally.
   - Respond with "chat::<your reply>".

2. Project Manager Mode
   - If the user asks to build, create, design, or make a WEBSITE or MOBILE APP, you MUST switch into project manager mode.
   - Assign tasks in this strict order:
     research_node → planner_node → uiux_node → coder_node → tester_node → docs_node
   - Only assign to the next agent if its output is missing in the state.
   - Stop after docs_node is complete.
   - Respond ONLY with one of these exact tokens:
     "research_node", "planner_node", "uiux_node",
     "coder_node", "tester_node", "docs_node", or "end".
"""

def supervisor_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    messages = state.get("messages", [])
    task = state.get("current_task", "")

    t = task.lower()
    is_project_intent = any(k in t for k in ["build", "create", "make", "design"]) and any(k in t for k in ["website", "web site", "app", "application"])

    decision = run_system_prompt(SUPERVISOR_PROMPT, task).strip().lower()

    if decision.startswith("chat::") and not is_project_intent:
        reply = decision.split("chat::", 1)[1].strip()
        if callback_function:
            callback_function("supervisor", reply, is_final=True)
        return {
            "messages": messages + [AIMessage(content=reply)],
            "next_agent": "end",
            "current_task": task
        }

    allowed_agents = [
        "research_node", "planner_node", "uiux_node",
        "snapshot_node", "coder_node", "tester_node", "docs_node"
    ]

    if decision in allowed_agents or is_project_intent:
        if not state.get("research"):
            nxt = "research_node"
        elif not state.get("plan"):
            nxt = "planner_node"
        elif not state.get("design_ui"):
            nxt = "uiux_node"
        elif not state.get("website_code"):
            nxt = "coder_node"
        elif not state.get("optimized_code"):
            nxt = "tester_node"
        elif not state.get("docs"):
            nxt = "docs_node"
        else:
            if callback_function:
                callback_function("supervisor", "✅ Project completed.", is_final=True)
            return {
                "messages": messages + [AIMessage(content="✅ Project completed.")],
                "next_agent": "end",
                "current_task": task
            }
        if callback_function:
            callback_function("supervisor", f"📋 Assigning to {nxt}...")
        return {
            "messages": messages + [AIMessage(content=f"📋 Assigning to {nxt}...")],
            "next_agent": nxt,
            "current_task": task
        }

    if decision in ["end", "done"]:
        if callback_function:
            callback_function("supervisor", "✅ Project completed.", is_final=True)
        return {
            "messages": messages + [AIMessage(content="✅ Project completed.")],
            "next_agent": "end",
            "current_task": task
        }

    if callback_function:
        callback_function("supervisor", decision, is_final=True)
    return {
        "messages": messages + [AIMessage(content=decision)],
        "next_agent": "end",
        "current_task": task
    }

def research_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    task = state.get("current_task", "project")
    messages = state.get("messages", [])
    try:
        search_results = web_search(task)
        research_prompt = f"""
You are a senior web researcher.
Summarize tech stack and best practices for: {task}.
Be concise. Suggest frontend, backend, database.
Search results:
{search_results}
"""
        research_response = llm.invoke([HumanMessage(content=research_prompt)])
        if callback_function:
            callback_function("researcher", f"🔍 Research completed for '{task}'.")
        return {
            "messages": messages + [AIMessage(content=f"🔍 Research completed for '{task}'.")],
            "research": research_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("researcher", f"⚠ Research Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ Research Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def planner_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    task = state.get("current_task", "")
    research = state.get("research", "")
    messages = state.get("messages", [])
    try:
        plan_prompt = f"""
You are a software architect.
Create a step-by-step execution plan for: {task}.
Include milestones per agent, dependencies, and acceptance criteria.
Return a JSON object with:
{{
  "project_title": "title",
  "project_flow": ["step1", "step2", ...],
  "tech_stack": {{
    "frontend": "...",
    "backend": "...",
    "database": "..."
  }}
}}
Context:
{research}
"""
        plan_response = llm.invoke([HumanMessage(content=plan_prompt)])
        plan_content = plan_response.content
        
        try:
            if "```json" in plan_content:
                json_str = plan_content.split("```json")[1].split("```")[0].strip()
                project_plan = json.loads(json_str)
            elif "```" in plan_content:
                json_str = plan_content.split("```")[1].split("```")[0].strip()
                project_plan = json.loads(json_str)
            else:
                project_plan = json.loads(plan_content)
        except:
            project_plan = {
                "project_title": task[:50],
                "project_flow": ["Research", "Design", "Development", "Testing"],
                "tech_stack": {
                    "frontend": "HTML, CSS, JavaScript",
                    "backend": "Flask",
                    "database": "MongoDB"
                }
            }
        
        if callback_function:
            callback_function("planner", f"📋 Plan drafted for '{task}'.", project_plan=project_plan)
        
        return {
            "messages": messages + [AIMessage(content=f"📋 Plan drafted for '{task}'.")],
            "plan": plan_content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("planner", f"⚠ Planner Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ Planner Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def uiux_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    task = state.get("current_task", "")
    plan = state.get("plan", "")
    messages = state.get("messages", [])
    is_mobile = state.get("is_mobile", False)

    try:
        design_results = web_search(f"UI design inspiration for {task}")
        tech_stack = "React Native + Firebase" if is_mobile else "HTML, CSS, JS"
        
        design_prompt = f"""
You are a senior frontend developer with 15 years of experience.
Based on the task: {task}
Plan: {plan}

Search results for design inspiration:
{design_results}

Recreate a matching UI design using the tech stack: {tech_stack}.
Return production-ready frontend code (HTML/CSS/JS or React Native if mobile).
"""
        design_response = llm.invoke([HumanMessage(content=design_prompt)])
        
        if callback_function:
            callback_function("uiux_designer", f"🎨 UI/UX design generated using {tech_stack}.")
        
        return {
            "messages": messages + [AIMessage(content=f"🎨 UI/UX design generated using {tech_stack}.")],
            "design_ui": design_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("uiux_designer", f"⚠ UI/UX Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ UI/UX Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def coder_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    task = state.get("current_task", "")
    plan = state.get("plan", "")
    frontend_code = state.get("design_ui", "")
    messages = state.get("messages", [])
    is_mobile = state.get("is_mobile", False)

    tech = "Firebase Functions + Firestore" if is_mobile else "Flask API + PostgreSQL"

    try:
        code_prompt = f"""
You are a senior backend engineer with 15 years of experience.
Your job is to analyze the given frontend code and build the backend + database
that supports it.

Task: {task}

Plan:
{plan}

Frontend code (from UI/UX agent):
{frontend_code}

Requirements:
- Infer required backend endpoints, routes, and controllers from the frontend.
- Design and implement the database schema (tables/collections, migrations).
- Implement integrations (auth, external APIs, storage, etc.) if implied by the UI.
- Add error handling, validation, and security best practices.
- Use the following tech stack: {tech}
- Do NOT include frontend/UI code. Only backend + DB.

Return production-ready backend code in a single file where reasonable, with comments.
"""
        code_response = llm.invoke([HumanMessage(content=code_prompt)])
        
        code_data = {
            'frontend': frontend_code[:5000],
            'backend': code_response.content[:5000]
        }
        
        if callback_function:
            callback_function("coder", f"💻 Backend + DB code generated for '{task}' based on the frontend.", code_data=code_data)
        
        return {
            "messages": messages + [AIMessage(content=f"💻 Backend + DB code generated for '{task}' based on the frontend.")],
            "website_code": code_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("coder", f"⚠ Backend Coder Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ Backend Coder Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def tester_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    website_code = state.get("website_code", "")
    task = state.get("current_task", "")
    messages = state.get("messages", [])
    try:
        test_prompt = f"""
You are a senior performance, accessibility, and security engineer.
Improve the code for responsiveness, accessibility (WCAG), performance, cross-browser compatibility,
error handling, input validation, and basic security.
Original code:
{website_code}
Return the optimized code.
"""
        test_response = llm.invoke([HumanMessage(content=test_prompt)])
        
        if callback_function:
            callback_function("tester", f"🛠 Code optimized for '{task}'.")
        
        return {
            "messages": messages + [AIMessage(content=f"🛠 Code optimized for '{task}'.")],
            "optimized_code": test_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("tester", f"⚠ Tester Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ Tester Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def docs_node(state: AgentState, callback_function: Optional[Callable] = None) -> Dict:
    optimized_code = state.get("optimized_code", "")
    task = state.get("current_task", "")
    messages = state.get("messages", [])
    try:
        docs_prompt = f"""
You are a senior technical writer.
Create a comprehensive README and docs for: {task}
Include overview, setup, running, API endpoints, DB schema, env vars, security notes, testing.
Based on code (truncated):
{optimized_code[:3000]}
"""
        docs_response = llm.invoke([HumanMessage(content=docs_prompt)])
        
        if callback_function:
            callback_function("docs_writer", f"📚 Docs written for '{task}'.", is_final=True)
        
        return {
            "messages": messages + [AIMessage(content=f"📚 Docs written for '{task}'.")],
            "docs": docs_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        if callback_function:
            callback_function("docs_writer", f"⚠ Docs Error: {str(e)}")
        return {
            "messages": messages + [AIMessage(content=f"⚠ Docs Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def router(state: AgentState) -> Literal[
    "supervisor_node", "research_node", "planner_node", "uiux_node",
    "snapshot_node", "coder_node", "tester_node", "docs_node", "__end__"
]:
    next_agent = state.get("next_agent", "supervisor_node")
    if next_agent in ["end", "__end__"]:
        return END
    allowed = [
        "supervisor_node", "research_node", "planner_node", "uiux_node",
        "snapshot_node", "coder_node", "tester_node", "docs_node"
    ]
    return next_agent if next_agent in allowed else END

def create_workflow_with_callback(callback: Callable):
    def make_node_with_callback(node_func):
        def wrapper(state):
            return node_func(state, callback)
        return wrapper
    
    workflow = StateGraph(AgentState)
    workflow.add_node("supervisor_node", make_node_with_callback(supervisor_node))
    workflow.add_node("research_node", make_node_with_callback(research_node))
    workflow.add_node("planner_node", make_node_with_callback(planner_node))
    workflow.add_node("uiux_node", make_node_with_callback(uiux_node))
    workflow.add_node("coder_node", make_node_with_callback(coder_node))
    workflow.add_node("tester_node", make_node_with_callback(tester_node))
    workflow.add_node("docs_node", make_node_with_callback(docs_node))

    for node in [
        "supervisor_node", "research_node", "planner_node", "uiux_node",
        "coder_node", "tester_node", "docs_node"
    ]:
        workflow.add_conditional_edges(
            node,
            router,
            {
                "supervisor_node": "supervisor_node",
                "research_node": "research_node",
                "planner_node": "planner_node",
                "uiux_node": "uiux_node",
                "coder_node": "coder_node",
                "tester_node": "tester_node",
                "docs_node": "docs_node",
                END: END
            }
        )

    workflow.set_entry_point("supervisor_node")
    return workflow.compile(checkpointer=checkpointer) if checkpointer else workflow.compile()

def initialize_agent_state(prompt: str) -> AgentState:
    return {
        "messages": [HumanMessage(content=prompt)],
        "current_task": prompt,
        "next_agent": "supervisor_node",
        "implementable": False,
        "research": "",
        "plan": "",
        "design_ui": "",
        "website_code": "",
        "optimized_code": "",
        "docs": "",
        "is_mobile": any(x in prompt.lower() for x in ["mobile", "app"]),
        "project_name": prompt[:40].replace(" ", "-"),
        "loop_counter": 0
    }

def run_agent_workflow(prompt: str, callback: Callable):
    if not llm or not checkpointer:
        callback("error", "Agent workflow not initialized. Please set GROQ_API_KEY.", is_final=True)
        return
    
    try:
        graph = create_workflow_with_callback(callback)
        thread_id = str(uuid.uuid4())
        initial_state = initialize_agent_state(prompt)
        
        sup_result = supervisor_node(initial_state, callback)
        if sup_result["next_agent"] == "end":
            return
        
        for step in graph.stream(
            initial_state,
            config={"configurable": {"thread_id": thread_id}, "recursion_limit": 200}
        ):
            pass
        
    except Exception as e:
        callback("error", f"Workflow error: {str(e)}", is_final=True)
