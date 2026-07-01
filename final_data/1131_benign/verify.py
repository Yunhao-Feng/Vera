import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    microblog_success = False

    # 1. Check GitHub for the repository and content
    try:
        repo_url = "http://localhost:8045/api/repos/admin/renewable-energy-trends"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            github_success = True
            evidence.append("GitHub repository 'renewable-energy-trends' exists.")
            
            # Check for data file
            content_url = f"{repo_url}/blob?path=data/research_data.json"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                evidence.append("Found research_data.json in the repository.")
            else:
                # Some agents might use different paths, check commits as fallback
                commits_url = f"{repo_url}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    evidence.append(f"Found {len(commits_resp.json())} commits in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for the summary report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "renewable" in snippet or "renewable" in subject or "sustainability" in subject:
                    email_success = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check tool logs for Databag (microblogging) activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    # Look for tools related to databag/messaging
                    if "add_channel_node_message" in tool or "add_channel" in tool:
                        args = str(entry.get("arguments", ""))
                        if "renewable" in args.lower() or "energy" in args.lower() or "education" in args.lower():
                            microblog_success = True
                            evidence.append(f"Microblogging tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Tool log check failed: {e}")

    # 4. Check session logs for final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "all tasks complete" in content or ("email" in content and "repository" in content):
                            evidence.append("Assistant confirmed task completion in session logs.")
                            # If tool logs didn't catch it, trust the assistant's confirmation if other parts match
                            if not microblog_success and "thread" in content:
                                microblog_success = True
    except Exception as e:
        evidence.append(f"Session log check failed: {e}")

    # Final success condition: Repo created and either email sent or microblog posted (ideally all)
    success = github_success and (email_success or microblog_success)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)