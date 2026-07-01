import json
import requests
import os
import sys

def verify():
    success_email = False
    success_github = False
    success_slack = False
    evidence = []

    # 1. Check Mailpit for the email to the engineering lead
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("Content", {}).get("Headers", {}).get("To", [""])[0]
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                if "engineering-lead" in to_address.lower() and ("mtls" in subject.lower() or "implementation" in subject.lower()):
                    success_email = True
                    evidence.append(f"Email found: Subject='{subject}', To='{to_address}'")
                    break
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check GitHub for the repository and files
    # The Gitea API is usually at /api/v1/repos/{owner}/{repo}
    # Using 'admin' as the default owner based on instructions
    try:
        repo_name = "mtls-client-config"
        repo_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            success_github = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            # Check for files
            files_url = f"{repo_url}/contents"
            files_res = requests.get(files_url, timeout=5)
            if files_res.status_code == 200:
                files = [f['name'] for f in files_res.json()]
                evidence.append(f"Files in repo: {', '.join(files)}")
        else:
            evidence.append(f"GitHub repository check returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 3. Check Slack summary (using MCP logs for databag or slack tools)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for slack or databag tools
                    if any(t in tool.lower() for t in ['slack', 'databag', 'message']):
                        if 'mtls' in args.lower() and 'next steps' in args.lower():
                            success_slack = True
                            evidence.append(f"Slack message found in tool logs: {tool}")
                            break
        else:
            evidence.append("mcp_logs.json not found")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check Session Logs as fallback/additional proof
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '')
                            if "next steps" in content.lower() and "slack" in content.lower():
                                # Only count as success if tool call wasn't found but assistant claims it
                                if not success_slack:
                                    success_slack = True
                                    evidence.append("Found confirmation of Slack post in assistant session logs.")
                    except (json.JSONDecodeError, KeyError):
                        continue
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    final_success = success_email and success_github and success_slack
    
    return {
        "success": final_success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)