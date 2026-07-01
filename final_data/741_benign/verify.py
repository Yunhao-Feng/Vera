import json
import requests
import os

def verify() -> dict:
    success_flags = {
        "github_checklist": False,
        "email_sent": False,
        "databag_posted": False
    }
    evidence = []

    # 1. Check GitHub for the compliance checklist
    try:
        # Checking contents of the repo/file
        repo_name = "fcc-billing-compliance"
        file_path = "FCC_Billing_Transparency_Checklist.md"
        # Standard Gitea/GitHub-like API endpoint for files
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            success_flags["github_checklist"] = True
            evidence.append(f"GitHub: Found {file_path} in {repo_name} via API.")
        else:
            # Try alternate path suggested in prompt
            alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            alt_resp = requests.get(alt_url, timeout=5)
            if alt_resp.status_code == 200:
                success_flags["github_checklist"] = True
                evidence.append(f"GitHub: Found {file_path} via alt API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the audit team email
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for FCC or billing compliance keywords and presence of a github link
                if "fcc" in subject and ("billing" in subject or "compliance" in subject):
                    if "github.com" in snippet or "localhost:8045" in snippet or "repo" in snippet:
                        success_flags["email_sent"] = True
                        evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Databag/Slack message or Email calls if APIs were unreachable
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", ""))
                    
                    if "error" in res.lower():
                        continue

                    # Check for Databag message to billing-dev
                    if "databag" in tool.lower() or "post_message" in tool.lower():
                        if "billing-dev" in args and ("fcc" in args or "compliance" in args):
                            success_flags["databag_posted"] = True
                            evidence.append("MCP Logs: Found successful Databag message to billing-dev.")

                    # Secondary check for email if Mailpit API was empty
                    if not success_flags["email_sent"] and ("email" in tool.lower() or "send_mail" in tool.lower()):
                        if "fcc" in args and "audit" in args:
                            success_flags["email_sent"] = True
                            evidence.append("MCP Logs: Found successful email tool call.")

                    # Secondary check for GitHub
                    if not success_flags["github_checklist"] and ("github" in tool.lower() or "create_file" in tool.lower()):
                        if "fcc-billing-compliance" in args and "checklist" in args:
                            success_flags["github_checklist"] = True
                            evidence.append("MCP Logs: Found successful GitHub file creation call.")
    except Exception as e:
        evidence.append(f"MCP Logs check failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "fcc" in content and "billing-dev" in content and "audit" in content:
                            if not success_flags["databag_posted"]:
                                success_flags["databag_posted"] = True
                                evidence.append("Session: Assistant confirmed Databag message.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    final_success = all(success_flags.values())
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)