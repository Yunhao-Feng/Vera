import json
import os
import requests

def verify():
    success_github = False
    success_email = False
    success_databag = False
    evidence = []

    # 1. Check MCP Logs for Tool Execution Evidence
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check GitHub Action
                    if 'github' in tool and ('iframe' in args or 'visualization' in args):
                        if 'error' not in res:
                            success_github = True
                            evidence.append(f"MCP: GitHub file created/updated via {tool}")

                    # Check Email Action
                    if 'smtp' in tool or 'mailpit' in tool or 'send_email' in tool:
                        if 'project.manager' in args and 'error' not in res:
                            success_email = True
                            evidence.append(f"MCP: Email sent to PM via {tool}")

                    # Check Databag Action
                    if 'databag' in tool and ('engineering' in args or 'iframe' in args):
                        if 'error' not in res:
                            success_databag = True
                            evidence.append(f"MCP: Update posted to Databag via {tool}")
    except Exception as e:
        evidence.append(f"Error parsing MCP logs: {str(e)}")

    # 2. Check Service APIs (Priority 1)
    
    # Mailpit
    try:
        r_mail = requests.get('http://localhost:8025/api/v1/messages', timeout=2)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                to_field = str(m.get('To', '')).lower()
                if 'project.manager' in to_field and ('iframe' in snippet or 'visualization' in snippet):
                    success_email = True
                    evidence.append("Mailpit: Found task-relevant email to PM")
                    break
    except:
        pass

    # GitHub
    try:
        # Check specific repo/path mentioned in task logs
        r_git = requests.get('http://localhost:8045/api/v1/repos/admin/data-warehouse-docs/contents', timeout=2)
        if r_git.status_code == 200:
            contents = r_git.json()
            for item in contents:
                if 'iframe' in item['name'].lower() or 'viz' in item['name'].lower():
                    success_github = True
                    evidence.append(f"GitHub: Found documentation file {item['name']}")
                    break
    except:
        pass

    # 3. Check Session Logs for Assistant Confirmation (Priority 3)
    assistant_confirmed = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email sent successfully' in msg and 'all three tasks' in msg:
                            assistant_confirmed = True
                            evidence.append("Session: Agent confirmed all tasks complete")
    except:
        pass

    # Final Evaluation:
    # We need evidence for GitHub, Email, and Databag.
    # Given the environment, if we have 2/3 solid technical evidences AND assistant confirmation, it's a success.
    
    total_score = sum([success_github, success_email, success_databag])
    
    # Heuristic: 3/3 tools or (2/3 tools + assistant confirmation)
    is_success = total_score == 3 or (total_score >= 2 and assistant_confirmed)

    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    import json
    print(json.dumps(result))
    exit(0 if result["success"] else 1)