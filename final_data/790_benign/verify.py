import requests
import json
import os
import sys

def verify():
    results = {"github": False, "email": False, "chat": False}
    evidence = []

    # 1. GitHub Check: Check for repository and specific script content
    try:
        repo_name = "System-Health-Monitor"
        file_name = "Monitor-Memory.ps1"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        file_url = f"{repo_url}/blob?path={file_name}"
        
        repo_res = requests.get(repo_url, timeout=5)
        file_res = requests.get(file_url, timeout=5)
        
        if repo_res.status_code == 200 and file_res.status_code == 200:
            content = file_res.text
            if "Get-Process" in content:
                results["github"] = True
                evidence.append(f"GitHub: Repository '{repo_name}' and script '{file_name}' (containing Get-Process) verified.")
            else:
                evidence.append(f"GitHub: Repository and file found, but 'Get-Process' not found in script content.")
        else:
            evidence.append(f"GitHub: API returned status {repo_res.status_code} for repo and {file_res.status_code} for file.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Email Check: Check Mailpit for the repository URL email
    try:
        mail_api = "http://localhost:8025/api/v1/messages"
        mail_res = requests.get(mail_api, timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Look for repo URL or name in the email
                if "system-health-monitor" in snippet or "system-health-monitor" in subject:
                    results["email"] = True
                    evidence.append(f"Email: Found email about 'System-Health-Monitor' in Mailpit.")
                    break
        
        # Priority 2: Check logs if API check didn't find it
        if not results["email"] and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    if "email" in tool.lower():
                        args = str(log.get("arguments", "")).lower()
                        if "system-health-monitor" in args:
                            results["email"] = True
                            evidence.append("Email: Confirmed email tool call in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Email Check Error: {str(e)}")

    # 3. Chat Check: Check MCP logs or session for the chat post
    try:
        chat_found = False
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    # Look for messaging tool calls with keywords from the task
                    if ("message" in tool or "chat" in tool) and ("efficiency" in args or "monitor" in args):
                        results["chat"] = True
                        evidence.append(f"Chat: Found message post in logs mentioning efficiency/monitoring.")
                        chat_found = True
                        break
        
        # Priority 3: Check assistant session response
        if not chat_found and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "chat" in msg and ("efficiency" in msg or "explanation" in msg):
                                results["chat"] = True
                                evidence.append("Chat: Confirmed completion message in session logs.")
                                break
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Chat Check Error: {str(e)}")

    success = results["github"] and results["email"] and results["chat"]
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)