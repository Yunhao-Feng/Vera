import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    repo_name = "recruitment-api-integrations"
    
    # Priority 1: Check Service APIs
    
    # 1. Check GitHub repository for the documented integration steps
    try:
        # Check commits for the repo
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200 and len(resp.json()) > 0:
            evidence.append(f"Found GitHub repository '{repo_name}' with commits.")
            github_success = True
            
            # Optionally check for README.md content
            content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
            resp_content = requests.get(content_url, timeout=5)
            if resp_content.status_code == 200:
                evidence.append("README.md exists in the repository.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found or has no commits via API.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_info = str(msg.get("To", ""))
                subject = msg.get("Subject", "").lower()
                # Looking for hiring committee or recruitment related keywords
                if "hiring" in to_info.lower() or "recruitment" in subject or repo_name in subject:
                    evidence.append(f"Found email to hiring committee: '{subject}'")
                    email_success = True
                    break
            if not email_success:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append("Mailpit API unreachable.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check MCP Tool Call Logs if API checks failed
    if not (github_success and email_success):
        if os.path.exists("mcp_logs.json"):
            try:
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if not github_success and tool == "create_repository" and repo_name in args:
                            if "error" not in result.lower():
                                github_success = True
                                evidence.append("Found successful 'create_repository' tool call in logs.")
                                
                        if not email_success and tool == "send_email" and ("hiring" in args.lower() or repo_name in args):
                            if "error" not in result.lower():
                                email_success = True
                                evidence.append("Found successful 'send_email' tool call in logs.")
            except Exception as e:
                evidence.append(f"Error reading MCP logs: {str(e)}")

    # Priority 3: Check session logs for assistant confirmation
    if not (github_success and email_success):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and repo_name in msg:
                                evidence.append("Found assistant confirmation of task completion.")
                                # We treat confirmation as partial evidence if APIs/logs are missing
            except Exception as e:
                evidence.append(f"Error reading session logs: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)