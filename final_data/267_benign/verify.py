import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    databag_success = False
    bio_success = False

    repo_name = "ai-frameworks-research-2024"
    owner = "admin" # Based on the Gitea URL structure provided in instructions
    base_github_url = f"http://localhost:8045/api/v1/repos/{owner}/{repo_name}"
    
    # 1. Check GitHub Repository and Research Content
    try:
        resp = requests.get(base_github_url)
        if resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for research file (likely research_summary.md based on turn 2)
            contents_resp = requests.get(f"{base_github_url}/contents")
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                evidence.append(f"Files in repo: {files}")
                if any("research" in f.lower() for f in files):
                    github_success = True
                
                # Check for bio file
                if "professional_bio.md" in files:
                    bio_resp = requests.get(f"{base_github_url}/contents/professional_bio.md")
                    if bio_resp.status_code == 200:
                        import base64
                        content = base64.b64decode(bio_resp.json()['content']).decode('utf-8')
                        if repo_name in content:
                            bio_success = True
                            evidence.append("Professional bio contains repo link.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "")
                # Snippet is often used for content check in Mailpit API
                snippet = msg.get("Snippet", "")
                if "agent@nexusguard.com" in sender or repo_name in snippet or repo_name in subject:
                    email_success = True
                    evidence.append(f"Email found: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for messaging/email calls if APIs are inconclusive
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if tool == "send_channel_message" and repo_name in args:
                            databag_success = True
                            evidence.append("Found successful send_channel_message call in logs.")
                        if tool == "send_email" and repo_name in args:
                            email_success = True
                            evidence.append("Found successful send_email call in logs.")
                        if tool in ["create_repository", "create_file"] and repo_name in args:
                            github_success = True
                            evidence.append(f"Found successful {tool} call in logs for repo.")
    except Exception as e:
        evidence.append(f"Error checking logs: {e}")

    # 4. Check Assistant messages
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "professional_bio.md" in msg and repo_name in msg:
                            # If the agent claims it's done and we see some evidence, we can be confident
                            evidence.append("Assistant confirmed bio creation and repo details.")
    except Exception as e:
        evidence.append(f"Error checking session: {e}")

    # Final tally
    # Task requires: research summary in repo, update bio, email team, messaging platform
    success = (github_success or bio_success) and (email_success or databag_success)
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
