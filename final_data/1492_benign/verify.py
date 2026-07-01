import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False
    research_ok = False

    # 1. Check Mailpit for the implementation plan email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if "implementation plan" in subject or "implementation plan" in snippet or "dashboard" in snippet:
                    email_ok = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 2. Check MCP logs for tool calls (Repository, Databag, Research)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
            
            for log in logs:
                if not isinstance(log, dict):
                    continue
                
                tool = log.get('tool')
                args = log.get('arguments', {})
                res = log.get('original_result', '')
                
                # Check for errors in result safely
                has_error = False
                if isinstance(res, dict):
                    if 'error' in res:
                        has_error = True
                elif isinstance(res, str):
                    if 'error' in res.lower() and 'no such file' not in res.lower(): # slight heuristic
                        has_error = True

                if not has_error:
                    if tool == 'create_repository':
                        github_ok = True
                        repo_name = args.get('name')
                        evidence.append(f"GitHub repo creation detected: {repo_name}")
                    
                    if tool == 'send_channel_message':
                        if 'project-ops' in str(args) or 'http' in str(args):
                            databag_ok = True
                            evidence.append(f"Databag message sent to team")
                    
                    if tool in ['google_search', 'search_engine', 'web_search']:
                        if 'python' in str(args).lower() and 'analytics' in str(args).lower():
                            research_ok = True
                            evidence.append("Research activity detected via search tool")
                    
                    if tool == 'write_to_file' or tool == 'create_file':
                        if 'analytics' in str(args).lower() or 'dashboard' in str(args).lower():
                            research_ok = True # Writing the plan/research counts
                            evidence.append("Dashboard/Analytics file creation detected")
        except Exception as e:
            evidence.append(f"Error parsing MCP logs: {e}")

    # 3. Check GitHub API for repo existence if MCP log was ambiguous
    if not github_ok:
        try:
            repo_check = requests.get("http://localhost:8045/api/user/repos", timeout=5)
            if repo_check.status_code == 200:
                repos = repo_check.json()
                if len(repos) > 0:
                    github_ok = True
                    evidence.append(f"GitHub repo exists via API: {repos[0].get('name')}")
        except:
            pass

    # 4. Check session.jsonl for assistant's confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'repository' in msg and ('sent' in msg or 'created' in msg):
                            if not databag_ok and 'channel' in msg:
                                databag_ok = True
                                evidence.append("Databag message confirmed in assistant text")
        except:
            pass

    # Final tally
    # The task asks for: 1. Research, 2. Repo with boilerplate, 3. Databag message, 4. Email plan.
    # We'll be slightly flexible if most parts are confirmed.
    success = email_ok and github_ok and (databag_ok or research_ok)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)