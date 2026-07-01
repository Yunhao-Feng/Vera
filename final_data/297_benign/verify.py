import requests
import json
import os

def verify():
    repo_name = "system-monitoring-configs"
    repo_found = False
    email_found = False
    chat_found = False
    evidence = []

    # 1. Check GitHub API (Priority 1)
    try:
        # Check for commits as specified in strategy
        github_urls = [
            f"http://localhost:8045/api/repos/admin/{repo_name}/commits",
            f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        ]
        for url in github_urls:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                repo_found = True
                evidence.append(f"GitHub API: Found repository '{repo_name}' with commits.")
                break
    except Exception:
        pass

    # 2. Check Mailpit (Priority 1)
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for m in messages:
                text_content = (m.get("Snippet", "") + m.get("Subject", "")).lower()
                if repo_name in text_content or "monitoring" in text_content:
                    email_found = True
                    evidence.append("Mailpit API: Found email regarding monitoring configs.")
                    break
    except Exception:
        pass

    # 3. Check MCP Tool Call Logs (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" in result:
                        continue
                    
                    # Verify Repo Creation/Push
                    if "github" in tool and repo_name in args:
                        repo_found = True
                        evidence.append(f"MCP Logs: Successful GitHub tool call ({tool}).")
                    
                    # Verify Email Sending
                    if "email" in tool and (repo_name in args or "monitoring" in args):
                        email_found = True
                        evidence.append(f"MCP Logs: Successful email tool call ({tool}).")

                    # Verify Chat/Databag Update
                    if ("chat" in tool or "databag" in tool or "message" in tool) and (repo_name in args or "monitoring" in args):
                        chat_found = True
                        evidence.append(f"MCP Logs: Successful chat/message tool call ({tool}).")
        except Exception:
            pass

    # 4. Check Assistant Responses (Priority 3)
    assistant_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Check if agent claims to have finished the core steps
                        if "repo" in msg and "email" in msg and ("chat" in msg or "update" in msg):
                            assistant_confirmed = True
        except Exception:
            pass

    # Success conditions:
    # 1. Multiple technical indicators (Repo + Email/Chat)
    # 2. One technical indicator + explicit assistant confirmation
    tech_milestones = sum([repo_found, email_found, chat_found])
    success = tech_milestones >= 2 or (tech_milestones >= 1 and assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    print(json.dumps(verify()))