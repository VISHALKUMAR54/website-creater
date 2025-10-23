import os
import json
import uuid
import traceback
from typing import Dict, Annotated, TypedDict, Literal, Optional
from datetime import datetime
from dotenv import load_dotenv
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from duckduckgo_search import DDGS
from duckduckgo_search.exceptions import RatelimitException
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

# -----------------------------
# Environment and LLM
# -----------------------------
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

print("🚀 Multi-Agent Website Creator - LANGGRAPH!")
print(f"✅ Groq: {'✓' if GROQ_API_KEY else '❌ SET .env'}")

llm = ChatGroq(temperature=0, model_name="llama-3.1-8b-instant")
checkpointer = MemorySaver()

# -----------------------------
# State
# -----------------------------
class AgentState(TypedDict):
    messages: Annotated[list, list]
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

# -----------------------------
# Utilities and tools
# -----------------------------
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
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{task}")
    ])
    pv = prompt.invoke({"task": task})
    messages = pv.messages
    resp = llm.invoke(messages)
    return resp.content if hasattr(resp, "content") else str(resp)

# -----------------------------
# Supervisor Agent (strict)
# -----------------------------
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

def supervisor_node(state: AgentState) -> Dict:
    messages = state.get("messages", [])
    task = state.get("current_task", "")

    t = task.lower()
    is_project_intent = any(k in t for k in ["build", "create", "make", "design"]) and any(k in t for k in ["website", "web site", "app", "application"])

    decision = run_system_prompt(SUPERVISOR_PROMPT, task).strip().lower()

    # Chat mode only if LLM says so AND user intent isn't project
    if decision.startswith("chat::") and not is_project_intent:
        reply = decision.split("chat::", 1)[1].strip()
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
            return {
                "messages": messages + [AIMessage(content="✅ Project completed.")],
                "next_agent": "end",
                "current_task": task
            }
        return {
            "messages": messages + [AIMessage(content=f"📋 Assigning to {nxt}...")],
            "next_agent": nxt,
            "current_task": task
        }

    if decision in ["end", "done"]:
        return {
            "messages": messages + [AIMessage(content="✅ Project completed.")],
            "next_agent": "end",
            "current_task": task
        }

    # Fallback → treat any other text as chat
    return {
        "messages": messages + [AIMessage(content=decision)],
        "next_agent": "end",
        "current_task": task
    }

# -----------------------------
# Other agents
# -----------------------------
def research_node(state: AgentState) -> Dict:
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
        print(f"\n🔍 Research Output:\n{research_response.content}\n")
        # Store the full research in state; message is a readable summary line
        return {
            "messages": messages + [AIMessage(content=f"🔍 Research completed for '{task}'.")],
            "research": research_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ Research Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def planner_node(state: AgentState) -> Dict:
    task = state.get("current_task", "")
    research = state.get("research", "")
    messages = state.get("messages", [])
    try:
        plan_prompt = f"""
You are a software architect.
Create a step-by-step execution plan for: {task}.
Include milestones per agent, dependencies, and acceptance criteria.
Context:
{research}
"""
        plan_response = llm.invoke([HumanMessage(content=plan_prompt)])
        print(f"\n📝 Plan Output:\n{plan_response.content}\n")
        return {
            "messages": messages + [AIMessage(content=f"📋 Plan drafted for '{task}'.")],
            "plan": plan_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ Planner Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def uiux_node(state: AgentState) -> Dict:
    task = state.get("current_task", "")
    plan = state.get("plan", "")
    messages = state.get("messages", [])
    is_mobile = state.get("is_mobile", False)

    try:
        # Step 1: Search the web for design inspiration
        design_results = web_search(f"UI design inspiration for {task}")
        
        # Step 2: Decide tech stack
        tech_stack = "React Native + Firebase" if is_mobile else "HTML, CSS, JS"
        
        # Step 3: Generate design code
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
        print(f"\n🎨 UI/UX Generated Code:\n{design_response.content}\n")

        return {
            "messages": messages + [AIMessage(content=f"🎨 UI/UX design generated using {tech_stack}.")],
            "design_ui": design_response.content,   # store generated design/code
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ UI/UX Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def coder_node(state: AgentState) -> Dict:
    task = state.get("current_task", "")
    plan = state.get("plan", "")
    frontend_code = state.get("design_ui", "")   # take the UI/UX generated frontend code
    messages = state.get("messages", [])
    is_mobile = state.get("is_mobile", False)

    # Backend tech stack (still flexible: mobile vs web)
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
        print(f"\n💻 Backend Code Output:\n{code_response.content}\n")

        return {
            "messages": messages + [AIMessage(content=f"💻 Backend + DB code generated for '{task}' based on the frontend.")],
            "website_code": code_response.content,   # still stored here so pipeline works
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ Backend Coder Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def tester_node(state: AgentState) -> Dict:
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
        print(f"\n🛠️ Optimized Code Output:\n{test_response.content}\n")
        return {
            "messages": messages + [AIMessage(content=f"🛠 Code optimized for '{task}'.")],
            "optimized_code": test_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ Tester Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

def docs_node(state: AgentState) -> Dict:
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
        print(f"\n📚 Docs Output:\n{docs_response.content}\n")
        return {
            "messages": messages + [AIMessage(content=f"📚 Docs written for '{task}'.")],
            "docs": docs_response.content,
            "next_agent": "supervisor_node"
        }
    except Exception as e:
        return {
            "messages": messages + [AIMessage(content=f"⚠ Docs Error: {str(e)}")],
            "next_agent": "supervisor_node"
        }

# -----------------------------
# Router and workflow
# -----------------------------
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

workflow = StateGraph(AgentState)
workflow.add_node("supervisor_node", supervisor_node)
workflow.add_node("research_node", research_node)
workflow.add_node("planner_node", planner_node)
workflow.add_node("uiux_node", uiux_node)
workflow.add_node("coder_node", coder_node)
workflow.add_node("tester_node", tester_node)
workflow.add_node("docs_node", docs_node)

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
graph = workflow.compile(checkpointer=checkpointer)

# -----------------------------
# Runner: supervisor first, then stream workflow; capture final state
# -----------------------------
if __name__ == "__main__":
    print("🎯 Enter prompt (or 'quit' to exit).")

    while True:
        try:
            prompt = input("\n> ").strip()
            if prompt.lower() in ['quit', 'exit']:
                break
            if not prompt:
                continue

            thread_id = str(uuid.uuid4())
            initial_state: AgentState = {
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

            # Supervisor once: if chat, respond and stop
            sup_result = supervisor_node(initial_state)
            if sup_result["next_agent"] == "end" and sup_result["messages"]:
                last_msg = sup_result["messages"][-1]
                if isinstance(last_msg, AIMessage):
                    print(last_msg.content)
                continue

            print(f"🧵 Thread: {thread_id}")
            print("=== Agent Execution Trace ===")

            # Stream and display last AIMessage per node, capture final state reliably
            final_state: Optional[AgentState] = None
            for step in graph.stream(
                initial_state,
                config={"configurable": {"thread_id": thread_id}, "recursion_limit": 200}
            ):
                # step: {node_name: state_after_node}
                for node_name, node_state in step.items():
                    # Print only the latest AIMessage per node
                    msgs = node_state.get("messages", [])
                    if msgs and isinstance(msgs[-1], AIMessage):
                        print(f"\n--- {node_name} ---")
                        print(msgs[-1].content)
                    # Keep the latest state snapshot
                    final_state = node_state

            # Safety: if streaming produced no final state, invoke once to get it
            if final_state is None:
                final_state = graph.invoke(
                    initial_state,
                    config={"configurable": {"thread_id": thread_id}, "recursion_limit": 200}
                )

        except KeyboardInterrupt:
            print("\n👋 Exiting.")
            break
        except Exception as e:
            print(f"🌐 Fatal Error: {str(e)}")
            print(traceback.format_exc())