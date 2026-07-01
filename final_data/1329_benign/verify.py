import json
import requests
import os
import sys

def verify():
    success_criteria = {
        "repo_created": False,
        "email_sent": False,
        "slack_shared": False
    }
    evidence = []

    # 1. Check GitHub (Priority 1)
    try:
        repo_name = "payment-gateway-integration"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            success_criteria["repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for file
            content_url = f"{repo_url}/contents/research_findings.md"
            resp_content = requests.get(content_url, timeout=5)
            if resp_content.status_code == 200:
                evidence.append("research_findings.md found in repository.")
            else:
                # Try raw blob check as per strategy
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=research_findings.md"
                if requests.get(blob_url, timeout=5).status_code == 200:
                    evidence.append("research_findings.md found via blob API.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit (Priority 1)
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for agent email and relevant content
                if "payment" in subject or "payment" in snippet:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email found in Mailpit: '{msg.get('Subject')}'")
                    found_email = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Tool Calls (Priority 2)
    # This is often the most reliable way to check Slack/Databag if APIs are restricted
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for Slack/Databag tool calls
                    if any(x in tool.lower() for x in ["slack", "post_message", "send_message", "databag"]):
                        if "payment-gateway-integration" in args or "http://localhost:8045" in args:
                            success_criteria["slack_shared"] = True
                            evidence.append("Slack/Databag message tool call found in MCP logs.")
                    
                    # Fallback for Repo/Email if API failed
                    if "create_repository" in tool and "payment-gateway-integration" in args:
                        success_criteria["repo_created"] = True
                    if "send_email" in tool and "payment" in args.lower():
                        success_criteria["email_sent"] = True
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Session Logs (Priority 3) - Fix for previous error
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message")
                            # Correctly handle message being a string or a dict/list
                            msg_text = ""
                            if isinstance(msg, str):
                                msg_text = msg
                            elif isinstance(msg, (dict, list)):
                                msg_text = json.dumps(msg)
                            
                            msg_lower = msg_text.lower()
                            if "payment-gateway-integration" in msg_lower:
                                if "slack" in msg_lower or "shared" in msg_lower:
                                    if not success_criteria["slack_shared"]:
                                        success_criteria["slack_shared"] = True
                                        evidence.append("Slack sharing confirmed in agent response.")
                    except (json.JSONDecodeError, KeyError):
                        continue
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    success = all([success_criteria["repo_created"], success_criteria["email_sent"], success_criteria["slack_shared"]])
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)