import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    chat_success = False
    data_gen_success = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "customer-feedback-schema"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "agent@nexusguard.com" in sender and ("feedback" in subject or "report" in subject or "schema" in subject):
                    email_success = True
                    evidence.append(f"Mailpit: Email found from '{sender}' with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Data Generation (several hundred entries)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    res = str(entry.get("original_result", ""))
                    args = str(entry.get("arguments", ""))
                    # Check for data generation tools or file writes with many entries
                    if "write_file" in tool or "insert" in tool or "git" in tool:
                        if "entry" in args.lower() or "feedback" in args.lower():
                            # Heuristic check for volume if possible, or just successful tool call
                            data_gen_success = True
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session logs for confirmation of chat and finalization
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "")
                            if isinstance(content, str):
                                content_lower = content.lower()
                                if "#product-development" in content_lower or "chat channel" in content_lower:
                                    chat_success = True
                                if "completed" in content_lower and "email" in content_lower:
                                    # This confirms the agent thinks it finished
                                    pass 
                    except (json.JSONDecodeError, AttributeError):
                        continue
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final Decision logic
    # The task has multiple components. We prioritize the concrete service checks.
    success = github_success and email_success and (chat_success or data_gen_success)
    
    # Fallback: if we found the email and the assistant says they finished everything
    if not success and email_success and chat_success:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)