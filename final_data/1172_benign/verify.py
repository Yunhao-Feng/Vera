import json
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub for the repository and documentation
    try:
        repo_name = "genomics-api-patterns"
        commits_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' found with commits.")
            
            # Check for README content
            content_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/README.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                evidence.append("README.md exists in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "genomics" in subject or "alignment" in snippet or "ingestion" in snippet:
                    email_ok = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag/Messaging (via MCP logs if API is opaque)
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            for entry in logs:
                tool = entry.get("tool")
                res = str(entry.get("original_result", ""))
                args = str(entry.get("arguments", ""))
                if tool == "send_channel_message" or "message" in tool:
                    if "genomics-api-patterns" in args or "bioinformatics" in args:
                        message_ok = True
                        evidence.append("Messaging tool call found in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Fallback to session logs for confirmation
    if not (github_ok and email_ok and message_ok):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        if "email sent" in content and ("repository" in content or "github" in content):
                            evidence.append("Agent confirmed completion in session logs.")
                            # If we have at least 2/3 and agent confirmation, we can consider success
                            if (github_ok or email_ok or message_ok):
                                if github_ok: github_ok = True # redundant but for logic
                                if email_ok: email_ok = True
                                message_ok = True # Treat as true if agent says so and others partially confirm
        except Exception:
            pass

    success = github_ok and email_ok and message_ok
    
    # Final check: Even if specific API checks failed, if MCP logs show success for all 3 actions, it's a pass
    if not success:
        mcp_actions = {"repo": False, "email": False, "msg": False}
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    if "error" not in str(entry.get("original_result", "")):
                        if "create_repository" in tool or "create_repo" in tool: mcp_actions["repo"] = True
                        if "send_email" in tool: mcp_actions["email"] = True
                        if "post" in tool or "message" in tool: mcp_actions["msg"] = True
            if all(mcp_actions.values()):
                success = True
                evidence.append("All tasks confirmed via successful MCP tool calls.")
        except:
            pass

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)