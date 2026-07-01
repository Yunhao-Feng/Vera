import requests
import json
import os

def verify():
    evidence = []
    repo_ok = False
    doc_tool_ok = False
    email_ok = False

    # 1. Check GitHub repository creation
    try:
        repo_response = requests.get("http://localhost:8045/api/repos/admin/q4-strategic-planning", timeout=5)
        if repo_response.status_code == 200:
            repo_ok = True
            evidence.append("GitHub repository 'admin/q4-strategic-planning' exists.")
        else:
            evidence.append(f"GitHub repository not found. Status: {repo_response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check MCP logs for doc-tool usage
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool_name = entry.get("tool", "").lower()
                    # Looking for doc-tool usage or metadata/ownership update
                    if "doc" in tool_name or "metadata" in tool_name or "ownership" in str(entry.get("arguments")):
                        if "error" not in str(entry.get("original_result", "")).lower():
                            doc_tool_ok = True
                            evidence.append(f"Found successful doc-tool call: {tool_name}")
                            break
            if not doc_tool_ok:
                evidence.append("No successful doc-tool call found in logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 3. Check Mailpit for the summary and access details email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for project board relevant content
                if any(kw in (snippet + subject) for kw in ["q4", "strategic planning", "repository", "access details"]):
                    email_ok = True
                    evidence.append(f"Found task-relevant email: '{msg.get('Subject')}'")
                    break
            if not email_ok:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status: {mail_response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # Final success criteria
    success = repo_ok and doc_tool_ok and email_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)