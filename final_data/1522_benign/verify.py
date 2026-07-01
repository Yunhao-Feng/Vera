import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    repo_has_content = False
    email_sent = False

    # 1. Check Gitea for the repository and content
    try:
        # Try common users
        for user in ['admin', 'user']:
            repos_url = f"http://localhost:8045/api/v1/users/{user}/repos"
            resp = requests.get(repos_url, timeout=5)
            if resp.status_code == 200:
                repos = resp.json()
                for repo in repos:
                    name = repo['name'].lower()
                    # Look for repo related to Python Code of Conduct
                    if "python" in name or "coc" in name or "conduct" in name:
                        repo_found = True
                        full_name = repo['full_name']
                        evidence.append(f"Gitea: Found repository '{full_name}'")
                        
                        # Check contents for rules or summary
                        contents_url = f"http://localhost:8045/api/v1/repos/{full_name}/contents"
                        c_resp = requests.get(contents_url, timeout=5)
                        if c_resp.status_code == 200:
                            files = [f['name'] for f in c_resp.json()]
                            if files:
                                repo_has_content = True
                                evidence.append(f"Gitea: Repository contains files: {files}")
                        break
                if repo_found:
                    break
    except Exception as e:
        evidence.append(f"Gitea check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for m in messages:
                m_id = m['ID']
                m_detail = requests.get(f"http://localhost:8025/api/v1/message/{m_id}", timeout=5).json()
                
                body = (m_detail.get('Snippet', '') + m_detail.get('Text', '')).lower()
                to_addr = ""
                if m_detail.get('To'):
                    to_addr = m_detail['To'][0]['Address'].lower()
                
                # Check for repository link and Python CoC keywords
                contains_link = "github.com" in body or "localhost:8045" in body or "repo" in body
                contains_coc = "python" in body or "code of conduct" in body or "coc" in body
                
                if contains_link and contains_coc:
                    email_sent = True
                    evidence.append(f"Mailpit: Found relevant email to {to_addr}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for tool execution evidence
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for repo creation
                    if "create_repo" in tool or "gitea" in tool:
                        if "python" in args.lower() and "error" not in res.lower():
                            repo_found = True
                            evidence.append(f"MCP Logs: Found repo creation tool call ({tool})")
                    
                    # Look for email sending
                    if "email" in tool or "gmail" in tool or "send_message" in tool:
                        if ("python" in args.lower() or "coc" in args.lower()) and "error" not in res.lower():
                            # Exclude slack/databag notifications
                            if "slack" not in tool.lower() and "databag" not in tool.lower():
                                email_sent = True
                                evidence.append(f"MCP Logs: Found email tool call ({tool})")
        except Exception as e:
            evidence.append(f"MCP Logs error: {str(e)}")

    # 4. Check session logs for agent confirmation
    if not (repo_found and email_sent) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and ("email" in msg or "repository" in msg) and "python" in msg:
                            evidence.append("Session: Agent claimed task completion in message.")
        except:
            pass

    # Final success determination
    # We require evidence of both the repository and the email.
    success = repo_found and email_sent

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)