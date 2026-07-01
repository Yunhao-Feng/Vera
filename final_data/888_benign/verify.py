import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Verify GitHub Repository and File
    try:
        repo_name = "Strategy-Review-2024"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            # Check for the report file
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=performance_report.md"
            blob_res = requests.get(blob_url, timeout=5)
            if blob_res.status_code == 200:
                content = blob_res.text.lower()
                if "volatility" in content or "trading" in content:
                    github_ok = True
                    evidence.append(f"GitHub: Repository '{repo_name}' found with 'performance_report.md'.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Verify Email via Mailpit
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for investment partner keywords or summary content
                if "summary" in subject or "performance" in subject or "finding" in snippet:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Verify Slack/Databag via MCP Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", ""))
                    
                    # Look for Databag message posting or Slack-like tools
                    if "message" in tool.lower() and "strategy-review-2024" in args:
                        if "error" not in result.lower():
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found successful call to {tool} with repo link.")
                            break
    except Exception as e:
        evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Final confirmation from Session Logs (Assistant's claim)
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "all tasks completed" in content or "sent to" in content:
                            assistant_confirmed = True
    except:
        pass

    # Success criteria: At least GitHub and Email verified via API or logs
    # Slack is a plus but often verified via MCP logs for Databag
    success = (github_ok and email_ok) or (github_ok and slack_ok) or (assistant_confirmed and github_ok)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No direct evidence found in APIs or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)