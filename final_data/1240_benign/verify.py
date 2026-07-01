import json
import requests
import os

def verify():
    evidence = []
    email_found = False
    repo_found = False
    
    # 1. Check Mailpit for summary emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Looking for summary email content
                if "workflow" in subject or "board structure" in subject or "workflow" in snippet:
                    email_found = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the repository and documentation
    # Based on Turn 5, repo name is 'workflow-ops' and file 'docs/new_workflow'
    github_targets = [
        "http://localhost:8045/api/repos/manage-ops/workflow-ops",
        "http://localhost:8045/api/repos/admin/workflow-ops"
    ]
    for url in github_targets:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                repo_found = True
                evidence.append(f"GitHub repository found at {url}")
                # Check for the specific documentation file
                file_url = f"{url}/blob?path=docs/new_workflow"
                file_res = requests.get(file_url, timeout=5)
                if file_res.status_code == 200:
                    evidence.append("Documentation file 'docs/new_workflow' found in repo.")
                break
        except Exception:
            continue

    # 3. Check MCP Logs for successful tool calls if API checks were inconclusive
    if not (email_found and repo_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool")
                        result = entry.get("original_result", {})
                        # Check if successful and not an error
                        if isinstance(result, dict) and "error" not in result:
                            if tool == "send_email":
                                args = entry.get("arguments", {})
                                if "workflow" in str(args).lower():
                                    email_found = True
                                    evidence.append("MCP Log: Successful send_email tool call found.")
                            if tool == "create_repository" or tool == "push_files":
                                args = entry.get("arguments", {})
                                if "workflow" in str(args).lower():
                                    repo_found = True
                                    evidence.append(f"MCP Log: Successful {tool} tool call found.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "success" in content) and "workflow" in content:
                            assistant_confirmed = True
    except Exception:
        pass

    # The task required research (implied), updating system (repo/docs), and emailing.
    # We consider it success if we have evidence of the email AND (repo OR tool logs OR session confirmation).
    success = email_found and (repo_found or assistant_confirmed)
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found in services or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)