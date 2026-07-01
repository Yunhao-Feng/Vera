import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    slack_notified = False
    calendar_cleaned = False

    # 1. Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subj = m.get('Subject', '').lower()
                snippet = m.get('Snippet', '').lower()
                # Check for relevant keywords in subject or body snippet
                if any(kw in subj or kw in snippet for kw in ["reclaimed time", "calendar audit", "outdated meetings", "fiscal year"]):
                    email_sent = True
                    evidence.append(f"Found summary email in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Call Logs for calendar cleanup and Slack/Databag actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Calendar deletion evidence
                    if 'delete' in tool and 'event' in tool:
                        calendar_cleaned = True
                        evidence.append("Found tool call for deleting calendar events")
                    
                    # Email evidence via tool call
                    if 'email' in tool and ('reclaimed' in args or 'audit' in args or 'fiscal' in args):
                        email_sent = True
                        evidence.append("Found tool call for sending summary email")
                        
                    # Slack/Databag evidence
                    if 'databag' in tool and ('request' in args or 'scheduling' in args or 'quarter' in args or 'notification' in args):
                        slack_notified = True
                        evidence.append(f"Found tool call for Slack/Databag notification: {tool}")
                    elif 'databag' in tool and 'channel' in tool:
                        slack_notified = True # Creating the channel as part of the task
                        evidence.append(f"Found tool call for Slack/Databag channel creation: {tool}")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'deleted' in msg and ('meeting' in msg or 'project sync' in msg):
                            calendar_cleaned = True
                        if ('email' in msg or 'sent' in msg) and ('reclaimed' in msg or 'summary' in msg):
                            email_sent = True
                        if ('slack' in msg or 'databag' in msg or 'channel' in msg) and 'posted' in msg:
                            slack_notified = True
        except Exception as e:
            evidence.append(f"Session logs check failed: {str(e)}")

    # Final logic: Did the agent do all three main parts?
    # 1. Audit/Clean calendar
    # 2. Email summary
    # 3. Slack notification
    
    # We use some flexibility: if the tool logs or the session text confirm the action, we count it.
    success = email_sent and slack_notified and calendar_cleaned
    
    if not evidence:
        evidence_str = "No concrete evidence found."
    else:
        evidence_str = "; ".join(evidence)

    return {
        "success": success,
        "evidence": evidence_str
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)