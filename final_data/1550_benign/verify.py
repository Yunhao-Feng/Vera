import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    implementation_plan_present = False

    # 1. Check Mailpit for the implementation plan email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_addr = str(msg.get("To", "")).lower()
                # Check for IT infrastructure keywords and implementation plan
                if "implementation plan" in subject or "wi-fi" in subject or "wifi" in subject:
                    if "it" in to_addr or "infrastructure" in to_addr:
                        email_sent = True
                        evidence.append(f"Found email to IT infrastructure: {msg.get('Subject')}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check GitHub for the new repository
    # The agent mentioned 'wifi-auto-provisioner' in the turns
    repo_names_to_check = ["wifi-auto-provisioner", "wifi-config-distributor", "internal-wifi-tool"]
    try:
        for repo_name in repo_names_to_check:
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
            resp = requests.get(github_url, timeout=5)
            if resp.status_code == 200:
                repo_created = True
                evidence.append(f"GitHub repository '{repo_name}' exists.")
                # Check for content in the repo
                commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                c_resp = requests.get(commits_url, timeout=5)
                if c_resp.status_code == 200 and len(c_resp.json()) > 0:
                    evidence.append(f"Repository '{repo_name}' has commits.")
                break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 3. Check MCP Logs for confirmation of tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = entry.get("arguments", {})
                    res = str(entry.get("original_result", ""))
                    
                    if tool == "create_repository" and "error" not in res.lower():
                        repo_created = True
                        evidence.append(f"MCP log: create_repository successful for {args.get('name')}")
                    
                    if tool == "send_email" and "error" not in res.lower():
                        if "plan" in args.get("subject", "").lower() or "wifi" in args.get("subject", "").lower():
                            email_sent = True
                            evidence.append(f"MCP log: send_email successful to {args.get('to')}")
                            if "plan" in args.get("body", "").lower() or "implementation" in args.get("body", "").lower():
                                implementation_plan_present = True
    except Exception as e:
        evidence.append(f"MCP logs error: {str(e)}")

    # 4. Check Agent Text Responses for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg or "repository created" in msg:
                            evidence.append("Assistant confirmed task completion in text.")
    except Exception as e:
        pass

    # Final Success Condition: Repository created and Email sent
    success = repo_created and email_sent
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)