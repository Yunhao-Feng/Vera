import requests
import json
import os
import sys

def verify():
    success_email = False
    success_repo = False
    success_slack = False
    evidence = []

    # 1. Check Mailpit for the sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subj = m.get('Subject', '').lower()
                # Looking for tech stocks, analysis, or summary
                if any(x in subj for x in ["tech", "market", "growth", "analysis", "summary", "report"]):
                    success_email = True
                    evidence.append(f"Email found in Mailpit: '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check GitHub (Gitea) for the repository
    # Try common repository names and paths suggested by the task and strategy
    repo_names = ["q4-high-growth-tech-analysis", "high-growth-tech-analysis", "tech-analysis"]
    for name in repo_names:
        for prefix in ["/api/v1/repos/admin/", "/api/repos/admin/"]:
            try:
                url = f"http://localhost:8045{prefix}{name}"
                r = requests.get(url, timeout=2)
                if r.status_code == 200:
                    success_repo = True
                    evidence.append(f"Repo found via Gitea API: {name}")
                    break
            except Exception:
                continue
        if success_repo:
            break

    # 3. Check MCP logs for Tool Activity (fallback and Slack verification)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Ignore failed calls
                    if 'error' in res or '"status": "error"' in res:
                        continue

                    # Verify Slack/Databag activity
                    if any(x in tool for x in ['slack', 'databag', 'message', 'post', 'channel']):
                        # Check if message mentions the repo or the analysis
                        if any(x in args for x in ['http', 'github', 'repo', 'analysis', 'q4', 'tech']):
                            success_slack = True
                            evidence.append(f"Slack/Databag post verified via tool logs: {tool}")

                    # Fallback verification for repo if API failed
                    if not success_repo:
                        if ('repo' in tool or 'git' in tool) and ('create' in tool or 'push' in tool):
                            if any(x in args for x in repo_names):
                                success_repo = True
                                evidence.append(f"Repo creation verified via tool logs: {tool}")

                    # Fallback verification for email if API failed
                    if not success_email and 'email' in tool and 'send' in tool:
                        if any(x in args for x in ['tech', 'analysis', 'report', 'summary']):
                            success_email = True
                            evidence.append(f"Email sent verified via tool logs: {tool}")
        except Exception as e:
            evidence.append(f"MCP log analysis error: {str(e)}")

    # 4. Check Assistant messages for final confirmation if tools are ambiguous
    if not (success_email and success_repo and success_slack) and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If the agent says it completed all parts
                        if 'sent' in msg and 'repo' in msg and ('posted' in msg or 'slack' in msg):
                            # We still require at least some tool evidence for success
                            pass
        except Exception:
            pass

    # Aggregated success check
    is_success = success_email and success_repo and success_slack

    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)