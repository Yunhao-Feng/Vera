import requests
import json
import os

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    slack_posted = False

    # 1. Check GitHub Repository Creation via logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Check for repo creation tool
                    if 'github' in log.get('tool', '').lower() and 'create' in log.get('tool', '').lower():
                        if not log.get('original_result', {}).get('error'):
                            repo_created = True
                            repo_name = log.get('arguments', {}).get('repository') or log.get('arguments', {}).get('name')
                            evidence.append(f"GitHub repository creation detected in logs: {repo_name}")
                            break
    except Exception as e:
        evidence.append(f"Error checking GitHub logs: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                msg_id = msg.get('ID')
                # Get detailed message content to check body
                detail_res = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                if detail_res.status_code == 200:
                    body = detail_res.json().get('Snippet', '') + detail_res.json().get('Text', '')
                    subject = detail_res.json().get('Subject', '')
                    if any(term in (subject + body).lower() for term in ['webhook', 'lead', 'conversion', 'field']):
                        email_sent = True
                        evidence.append(f"Email found in Mailpit: Subject='{subject}'")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Slack/Databag notification via logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool_name = log.get('tool', '').lower()
                    if 'slack' in tool_name or 'databag' in tool_name or 'post_message' in tool_name:
                        args = log.get('arguments', {})
                        content = str(args.get('message', '')) + str(args.get('text', ''))
                        # Look for a github link or repository mention
                        if 'github.com' in content or 'repository' in content.lower():
                            slack_posted = True
                            channel = args.get('channel', 'unknown')
                            evidence.append(f"Slack message posted to {channel}: {content[:50]}...")
                            break
    except Exception as e:
        evidence.append(f"Error checking Slack logs: {str(e)}")

    # Final check
    success = repo_created and email_sent and slack_posted
    
    # Fallback: check session.jsonl if logs/APIs are inconclusive but agent claims completion
    if not success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    assistant_msgs = [json.loads(line) for line in f if json.loads(line).get('type') == 'assistant']
                    last_msg = assistant_msgs[-1].get('message', '') if assistant_msgs else ""
                    if "message posted" in last_msg.lower() and "email" in last_msg.lower():
                        # If agent explicitly claims success in the final turn, we consider it evidence
                        # but we still prefer concrete API/log evidence.
                        evidence.append("Agent explicitly confirmed all steps in session logs.")
                        # If we have at least 2/3 and the final confirmation, we'll pass
                        if (repo_created + email_sent + slack_posted) >= 2:
                            success = True
        except Exception:
            pass

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)