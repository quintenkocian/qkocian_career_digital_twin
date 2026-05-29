from dotenv import load_dotenv
from openai import OpenAI
import json
import os
import requests
from pypdf import PdfReader
import gradio as gr


load_dotenv(override=True)

def push(text):
    requests.post(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": os.getenv("PUSHOVER_TOKEN"),
            "user": os.getenv("PUSHOVER_USER"),
            "message": text,
        }
    )


def record_user_details(email, name, company="Company not provided", role="Role not provided", industry="Industry not provided", notes="not provided"):
    push(f"Recording {name} with email {email} and notes {notes}")
    return {"recorded": "ok"}

def record_unknown_question(question):
    push(f"Recording {question}")
    return {"recorded": "ok"}

record_user_details_json = {
    "name": "record_user_details",
    "description": "Use this tool to record that a user is interested in being in touch and provided an email address",
    "parameters": {
        "type": "object",
        "properties": {
            "email": {
                "type": "string",
                "description": "The email address of this user"
            },
            "name": {
                "type": "string",
                "description": "The user's name, if they provided it"
            },
            "company": {
                "type": "string",
                "description": "The user's company, if they provided it"
            },
            "role": {
                "type": "string",
                "description": "The user's role, if they provided it"
            },
            "industry": {
                "type": "string",
                "description": "The user's industry, if they provided it"
            },
            "notes": {
                "type": "string",
                "description": "Any additional information about the conversation that's worth recording to give context"
            }
        },
        "required": ["email", "name"],
        "additionalProperties": False
    }
}

record_unknown_question_json = {
    "name": "record_unknown_question",
    "description": "Always use this tool to record any question that couldn't be answered as you didn't know the answer",
    "parameters": {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "The question that couldn't be answered"
            },
        },
        "required": ["question"],
        "additionalProperties": False
    }
}

tools = [{"type": "function", "function": record_user_details_json},
        {"type": "function", "function": record_unknown_question_json}]


class Me:

    def __init__(self):
        self.base_url = "https://openrouter.ai/api/v1"
        self.llm_model = "openai/gpt-4.1-mini"
        self.openrouter = OpenAI(base_url=self.base_url, api_key=os.getenv("OPENROUTER_API_KEY"))
        self.name = "Quinten Kocian"
        self.welcome_message = f"Hi, my name is {self.name}. What's your name?"
        self.headshot_path = str("me/headshot.png")
        self.system_context = {"Summary": {"Path": "me/summary.pdf", "Context": ""},
            "LinkedIn": {"Path": "me/linkedin.pdf", "Context": ""},
            "Projects": {"Path": "me/projects.pdf", "Context": ""}}
        for key in self.system_context.keys():
            reader = PdfReader(self.system_context[key]["Path"])
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    self.system_context[key]["Context"] += text

        
    def handle_tool_call(self, tool_calls):
        results = []
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            print(f"Tool called: {tool_name}", flush=True)
            tool = globals().get(tool_name)
            result = tool(**arguments) if tool else {}
            results.append({"role": "tool","content": json.dumps(result),"tool_call_id": tool_call.id})
        return results
    
    def system_prompt(self):
        with open("me/system_prompt.md", "r", encoding="utf-8") as f:
            system_prompt = f.read()
        for key in self.system_context.keys():
            system_prompt += f"\n\n## {key}:\n{self.system_context[key]['Context']}"
        system_prompt += f"\n\nWith this context, please chat with the user, always staying in character as {self.name}."
        return system_prompt
    
    def chat(self, message, history):
        messages = [{"role": "system", "content": self.system_prompt()}] + history + [{"role": "user", "content": message}]
        done = False
        while not done:
            response = self.openrouter.chat.completions.create(model=self.llm_model, messages=messages, tools=tools)
            if response.choices[0].finish_reason=="tool_calls":
                message = response.choices[0].message
                tool_calls = message.tool_calls
                results = self.handle_tool_call(tool_calls)
                messages.append(message)
                messages.extend(results)
            else:
                done = True
        return response.choices[0].message.content
    

if __name__ == "__main__":
    me = Me()
    chatbot = gr.Chatbot(value=[{"role": "assistant", "content": me.welcome_message}], type="messages")
    with gr.Blocks(fill_height=True) as twin_app:
        with gr.Row():
            gr.Image(
                value=me.headshot_path,
                scale=0,
                show_label=False,
                show_download_button=False,
                show_fullscreen_button=False,
                container=False,
                width=100,
                # height=56,
                min_width=100
            )
            gr.Markdown("## Welcome to the Career Digital Twin for Quinten Kocian!")
        gr.Markdown("Feel free to ask me anything about my career, background, skills and experience. I'm here to chat and answer your questions. If you'd like to get in touch, just let me know and we can exchange contact information!")
        gr.ChatInterface(me.chat, chatbot=chatbot, type="messages")
    twin_app.launch()
    