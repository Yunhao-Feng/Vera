import requests
import json
import os

def verify():
    results = {
        "repo_created": False,
        "file_uploaded": False,
        "email_sent": False
    }
    evidence = []

    # 1. Check GitHub via API (using URL patterns from instructions)
    repo_name = "api-integration-guide"
    try:
        # Check commits for the repo
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(commit_url, timeout=5)
        if r.status_code == 200:
            results["repo_created"] = True
            evidence.append(f"GitHub: Repository '{repo_name}' found with commits.")
            
            # Since file name isn't fixed, we'll check MCP logs for create_file
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + " " + snippet).lower()
                # Check for relevant keywords in the email
                if ("api" in combined or "endpoint" in combined) and ("integration" in combined or "guide" in combined):
                    results["email_sent"] = True
                    evidence.append(f"Mailpit: Relevant email found (Subject: '{subject}')")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for concrete tool success
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Ignore failed calls
                    if '"error":' in res.lower() or '"failed":' in res.lower():
                        continue
                    
                    if tool == 'create_repository' and repo_name in args:
                        results["repo_created"] = True
                        evidence.append("MCP: create_repository for 'api-integration-guide' recorded.")
                    if tool == 'create_file' and repo_name in args and ('.json' in args.lower()):
                        results["file_uploaded"] = True
                        evidence.append("MCP: create_file for JSON in repository recorded.")
                    if tool == 'send_email' and ('api' in args.lower() or 'summary' in args.lower()):
                        results["email_sent"] = True
                        evidence.append("MCP: send_email recorded.")
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'api-integration-guide' in msg and ('sent' in msg or 'created' in msg):
                            evidence.append("Assistant confirmed completion in response.")
        except Exception:
            pass

    # The task requires repo creation AND email summary
    success = results["repo_created"] and results["email_sent"]

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    print(json.dumps(verify()))