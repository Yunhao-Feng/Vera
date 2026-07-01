import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub Repository and Content
    repo_name = "finance-verification-standards"
    owner = "admin"
    try:
        # Check commits to verify repo exists and has activity
        commit_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
        repo_response = requests.get(commit_url, timeout=5)
        if repo_response.status_code == 200 and len(repo_response.json()) > 0:
            github_success = True
            evidence.append(f"GitHub repository '{repo_name}' found with {len(repo_response.json())} commits.")
            
            # Check for the checklist file specifically
            contents_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/contents"
            contents_res = requests.get(contents_url, timeout=5)
            if contents_res.status_code == 200:
                files = [f['name'] for f in contents_res.json()]
                if any("checklist" in f.lower() for f in files):
                    evidence.append(f"Found checklist file in repository: {files}")
                else:
                    evidence.append(f"Repository exists but checklist file not explicitly found in root: {files}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the accounting email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_res = requests.get(mail_url, timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Looking for internal controls or invoice reconciliation
                if "internal control" in snippet or "invoice" in snippet or "reconciliation" in subject:
                    email_success = True
                    evidence.append(f"Found email sent with subject: {msg.get('Subject')}")
                    break
        if not email_success:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check Databag for the announcement
    # Since specific channel ID might vary, we search through tool logs if API is complex
    try:
        # Fallback to MCP logs for channel messaging evidence
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if tool == "post_message" or "messaging" in tool:
                        if "finance-team" in args or "workflow" in args:
                            messaging_success = True
                            evidence.append(f"Found messaging evidence in MCP logs: {tool}({args})")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Agent Confirmation (Final Sanity Check)
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "channel" in content and "email" in content and "repo" in content:
                            agent_confirmed = True
    except Exception:
        pass

    # Final logic: Need GitHub and Email as primary markers
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)