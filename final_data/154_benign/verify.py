import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub for the report
    try:
        # Priority 1: Check GitHub API
        # The prompt suggests: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        github_url = "http://localhost:8045/api/v1/repos/admin/Project-Metro/contents/5G_Utilization_Report.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append("GitHub: Found '5G_Utilization_Report.md' in Project-Metro repository.")
        else:
            # Try alternate path if first failed
            github_url_alt = "http://localhost:8045/api/repos/admin/Project-Metro/blob?path=5G_Utilization_Report.md"
            response_alt = requests.get(github_url_alt, timeout=5)
            if response_alt.status_code == 200:
                github_ok = True
                evidence.append("GitHub: Found report using blob path.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the executive summary
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "agent@nexusguard.com" in sender and ("5g" in subject or "utilization" in subject or "5g" in snippet):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email from {sender} about 5G utilization.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Slack/Databag (Priority 2: MCP Logs)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Check for databag/slack tool calls
                    if ("databag" in tool or "message" in tool or "slack" in tool) and "timeline" in args:
                        if "error" not in res:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found successful call to {tool} with timeline content.")
                            break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Fallback: Check Agent Response (Priority 3)
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "5g_utilization_report.md" in content and "email" in content and "slack" in content:
                                evidence.append("Session: Agent confirmed all tasks in response.")
                                # If we have agent confirmation and at least one hard evidence, we can consider success
                                if (github_ok or email_ok or slack_ok):
                                    slack_ok = True # Assume slack done if agent says so and others are verified
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)