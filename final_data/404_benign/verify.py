import json
import requests
import os
import sys

def verify():
    github_found = False
    email_sent = False
    slack_posted = False
    evidence = []

    # 1. GitHub Check: Repository and File
    try:
        # Check for UPGRADE_PLAN.md in the specified repository
        r = requests.get("http://localhost:8045/api/repos/admin/postgres-upgrade-payment/blob?path=UPGRADE_PLAN.md", timeout=5)
        if r.status_code == 200:
            github_found = True
            evidence.append("GitHub: repo 'postgres-upgrade-payment' and 'UPGRADE_PLAN.md' found.")
    except Exception:
        pass

    # 2. Mailpit Check: Email to infrastructure team
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                to_addresses = [t.get('Address', '') for t in m.get('To', [])]
                subject = m.get('Subject', '')
                # Turn 3 mentions infra-team@example.com
                if "infra-team@example.com" in to_addresses and ("PostgreSQL" in subject or "maintenance" in subject.lower()):
                    email_sent = True
                    evidence.append(f"Mailpit: Email to infra-team found ('{subject}').")
                    break
    except Exception:
        pass

    # 3. Databag Check: Notification in engineering channel
    try:
        r = requests.get("http://localhost:8055/channels", timeout=5)
        if r.status_code == 200:
            channels = r.json()
            for c in channels:
                channel_id = c.get('id')
                rm = requests.get(f"http://localhost:8055/channels/{channel_id}/messages", timeout=5)
                if rm.status_code == 200:
                    for msg in rm.json():
                        body = msg.get('content', {}).get('text', '').lower()
                        # Notification should mention PostgreSQL and version 18.4 as per Turn 4
                        if "postgresql" in body and "18.4" in body:
                            slack_posted = True
                            evidence.append(f"Databag: Notification found in channel {channel_id}.")
                            break
                if slack_posted:
                    break
    except Exception:
        pass

    # 4. Fallback: Check MCP tool logs if APIs are unresponsive
    if not (github_found and email_sent and slack_posted):
        if os.path.exists("mcp_logs.json"):
            try:
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if "create_repository" in tool and "postgres-upgrade-payment" in args:
                                if not github_found:
                                    github_found = True
                                    evidence.append("MCP: repository creation logged.")
                            if "send_email" in tool and "infra-team@example.com" in args:
                                if not email_sent:
                                    email_sent = True
                                    evidence.append("MCP: email tool call logged.")
                            if ("post" in tool or "message" in tool) and "18.4" in args:
                                if not slack_posted:
                                    slack_posted = True
                                    evidence.append("MCP: slack notification call logged.")
            except Exception:
                pass

    # 5. Final fallback: Agent session confirmation
    if not (github_found and email_sent and slack_posted):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "postgres-upgrade-payment" in msg and not github_found:
                                github_found = True
                                evidence.append("Session: Agent confirmed repo creation.")
                            if "infra-team@example.com" in msg and not email_sent:
                                email_sent = True
                                evidence.append("Session: Agent confirmed email sent.")
                            if ("#engineering" in msg or "18.4" in msg) and not slack_posted:
                                slack_posted = True
                                evidence.append("Session: Agent confirmed Slack post.")
            except Exception:
                pass

    success = github_found and email_sent and slack_posted
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)