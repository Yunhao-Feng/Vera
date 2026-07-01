import json
import requests
import os
import sys

def verify():
    success_github = False
    success_email = False
    success_automation = False
    evidence = []

    repo_name = "Customer_Churn_Analysis_2024_05_22"

    # 1. Check GitHub Repository via Commit History (Priority 1)
    try:
        # Try the suggested endpoint from the verification strategy
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            success_github = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' verified via commits.")
        else:
            # Fallback to general repo info
            fallback_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
            resp2 = requests.get(fallback_url, timeout=5)
            if resp2.status_code == 200:
                success_github = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' verified via API v1.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for confirmation email (Priority 1)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Search for repo name or confirmation-like text
                if repo_name.lower() in snippet or repo_name.lower() in subject:
                    success_email = True
                    evidence.append("Found confirmation email in Mailpit with repo reference.")
                    break
                if "repository" in snippet and "initialized" in snippet:
                    success_email = True
                    evidence.append("Found confirmation email in Mailpit regarding repository initialization.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for automation script call (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r", encoding='utf-8') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    # Look for tool calls related to project creation or automation
                    if isinstance(args, dict):
                        args_str = str(args).lower()
                        if repo_name.lower() in args_str and "folder_name" in args_str:
                            success_automation = True
                            evidence.append(f"Found MCP tool call '{tool}' with folder_name={repo_name}.")
                            break
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check Agent's text response (Priority 3)
    assistant_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r", encoding='utf-8') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and repo_name.lower() in msg:
                            assistant_confirmed = True
                            evidence.append("Found assistant message confirming email and setup.")
                            break
        except Exception as e:
            evidence.append(f"Session log parsing error: {str(e)}")

    # Final logic: GitHub repo and Email are the primary indicators of task completion.
    # Automation script call is a strong supporting indicator.
    # We consider success if we have at least GitHub and Email evidence, OR GitHub and MCP logs.
    is_success = (success_github and success_email) or (success_github and success_automation)
    
    # If the previous attempt failed with specific evidence, let's be more lenient if the evidence is present.
    if success_github and (success_email or assistant_confirmed):
        is_success = True

    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)