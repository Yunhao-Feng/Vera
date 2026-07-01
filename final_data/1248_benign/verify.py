import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    slack_posted = False
    index_created = False
    github_searched = False
    assistant_confirmed = False

    # Priority 1: Check Mailpit API for sent emails
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + snippet).lower()
                if 'aether' in combined or 'index' in combined or 'documentation' in combined:
                    email_sent = True
                    evidence.append(f"Mailpit: Email found with subject '{subject}'")
                    break
    except Exception:
        pass

    # Priority 2: Check MCP tool call logs
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    if 'error' not in result:
                        # Check for documentation standards search
                        if 'github' in tool and 'aether' in args:
                            github_searched = True
                            evidence.append("MCP Logs: GitHub searched for Aether standards.")
                        
                        # Check for email tool
                        if 'email' in tool and ('aether' in args or 'index' in args):
                            email_sent = True
                            evidence.append("MCP Logs: Email tool called successfully.")
                            
                        # Check for slack/messaging tool
                        if any(s in tool for s in ['slack', 'post_message', 'databag', 'message']):
                            if 'aether' in args or 'index' in args or 'confirmation' in args:
                                slack_posted = True
                                evidence.append("MCP Logs: Messaging tool called successfully.")
                                
                        # Check for index file creation
                        if 'write_file' in tool and 'index' in args:
                            index_created = True
                            evidence.append("MCP Logs: Index file created.")
        except Exception:
            pass

    # Priority 3: Check agent's text responses in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'summary index' in msg and ('emailed' in msg or 'sent' in msg) and ('slack' in msg or 'confirmation' in msg):
                                assistant_confirmed = True
                                evidence.append("Session: Assistant confirmed completion of email and slack tasks.")
                    except:
                        continue
        except Exception:
            pass

    # The task requires multiple steps. We consider it successful if the final 
    # external actions (Email and Slack) are verified via API, logs, or explicit agent confirmation.
    success = email_sent and (slack_posted or assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)