import requests
import json
import os

def verify():
    evidence = []
    file_found = False
    email_found = False
    message_found = False

    # 1. Check GitHub repository for the documentation file
    try:
        repo_url = "http://localhost:8045/api/repos/admin/finance-core/blob?path=docs/revenue_logic_summary.md"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text.lower()
            if "revenue" in content or "forecast" in content:
                file_found = True
                evidence.append("Found docs/revenue_logic_summary.md in finance-core repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "revenue" in subject or "revenue" in snippet:
                    email_found = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for the messaging channel post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools related to messaging (slack, discord, databag, etc.)
                    if ("message" in tool or "post" in tool) and ("development-team" in args or "revenue" in args):
                        if "error" not in str(log.get("original_result", "")):
                            message_found = True
                            evidence.append(f"Found successful messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session logs as fallback for messaging confirmation
    if not message_found:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "channel" in msg and "development-team" in msg:
                                message_found = True
                                evidence.append("Found agent confirmation of posting to messaging channel.")
                                break
        except Exception as e:
            evidence.append(f"Session logs check failed: {str(e)}")

    success = file_found and email_found and message_found
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)