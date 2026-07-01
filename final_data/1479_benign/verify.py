import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    chat_ok = False

    # 1. Check GitHub Repository and README
    try:
        repo_url = "http://localhost:8045/api/repos/admin/Chat-History-Parser"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            content_url = "http://localhost:8045/api/repos/admin/Chat-History-Parser/blob?path=README.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                readme_text = content_resp.text.lower()
                # Check for schema-related keywords
                if "database" in readme_text or "schema" in readme_text or "table" in readme_text:
                    github_ok = True
                    evidence.append("GitHub repository 'Chat-History-Parser' exists with database structure in README.")
                else:
                    evidence.append("GitHub repo exists, but README lacks database structure keywords.")
            else:
                evidence.append("GitHub repo exists, but README.md could not be retrieved.")
        else:
            evidence.append(f"GitHub repository 'Chat-History-Parser' not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Search for keywords in summary or export procedure
                if "export" in snippet or "procedure" in snippet or "chat-history-parser" in snippet or "export" in subject:
                    email_ok = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
            if not email_ok:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Chat Message (Posting repo link to general)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    # Look for successful messaging tool calls
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", "")).lower()
                    
                    if ("message" in tool or "post" in tool) and "error" not in result:
                        if "chat-history-parser" in args or "http" in args:
                            chat_ok = True
                            evidence.append(f"Found successful chat tool call: {tool}")
                            break
            if not chat_ok:
                evidence.append("No successful chat message tool call found in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final Verification Logic
    # Task requires Repo + README, Email, and Chat post.
    success = github_ok and email_ok and chat_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)