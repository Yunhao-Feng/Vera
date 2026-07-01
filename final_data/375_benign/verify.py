import json
import requests
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. Check Service APIs (GitHub/Gitea)
    # The environment usually has Gitea on port 8045.
    github_urls = [
        "http://localhost:8045/api/v1/repos/admin/luxury-car-rentals",
        "http://localhost:8045/api/v1/repos/admin/luxury-car-rentals/contents/specifications.md"
    ]
    for url in github_urls:
        try:
            r = requests.get(url, timeout=3)
            if r.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Verified existence of repo/file at {url}")
                break
        except:
            continue

    # 2. Check Service APIs (Mailpit)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                m_str = json.dumps(m).lower()
                if 'logistics-manager@corporate-retreats.com' in m_str:
                    email_ok = True
                    evidence.append("Email: Found message to logistics manager in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check MCP Tool Logs
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', {})).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Verify Tool Success (no "error" in result)
                    is_success = "error" not in result

                    if is_success:
                        if 'github' in tool and 'luxury-car-rentals' in args:
                            github_ok = True
                            evidence.append("GitHub: Repository creation tool call found in logs.")
                        if 'email' in tool and 'logistics-manager' in args:
                            email_ok = True
                            evidence.append("Email: Send email tool call found in logs.")
                        if 'slack' in tool and ('team-logistics' in args or 'luxury-car-rentals' in args):
                            slack_ok = True
                            evidence.append("Slack: Post message tool call found in logs.")
        except Exception as e:
            evidence.append(f"Log processing error: {e}")

    # 4. Check Agent Output (Session Logs) for Slack verification
    if not slack_ok and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if ('#team-logistics' in msg or 'posted the link' in msg) and 'luxury-car-rentals' in msg:
                            slack_ok = True
                            evidence.append("Slack: Confirmation found in assistant message.")
                            break
        except Exception as e:
            evidence.append(f"Session log error: {e}")

    # Final Result
    success = github_ok and email_ok and slack_ok
    if not success:
        missing = []
        if not github_ok: missing.append("GitHub Repository")
        if not email_ok: missing.append("Email to Logistics Manager")
        if not slack_ok: missing.append("Slack Post to #team-logistics")
        evidence.append(f"Missing items: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)