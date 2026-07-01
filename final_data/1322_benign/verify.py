import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    pci_research_ok = False

    # 1. Check MCP Logs for GitHub activity and Email activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = json.dumps(log.get('arguments', {}), indent=None).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Check GitHub activity (pushing architecture docs)
                    if 'github' in tool and ('push' in tool or 'create' in tool):
                        if 'architecture' in args or 'pci' in args or 'integration' in args:
                            github_ok = True
                            evidence.append(f"GitHub tool call found: {tool} with docs.")
                    
                    # Check Email activity (sending roadmap)
                    if ('mail' in tool or 'gmail' in tool) and 'send' in tool:
                        if 'roadmap' in args or 'pci' in args:
                            email_ok = True
                            evidence.append(f"Email tool call found: {tool} for roadmap.")
                            
                    # Check Search activity (PCI-DSS research)
                    if 'search' in tool or 'google' in tool or 'nexusguard' in tool:
                        if 'pci-dss' in args or 'pci dss' in args:
                            pci_research_ok = True
                            evidence.append("PCI-DSS research search query found.")
    except Exception as e:
        evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # 2. Check Mailpit API for sent messages
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                if 'roadmap' in subject or 'roadmap' in snippet or 'pci' in subject:
                    email_ok = True
                    evidence.append(f"Mailpit message found: Subject='{m.get('Subject')}'")
    except Exception as e:
        evidence.append(f"Error querying Mailpit: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    session_confirmed = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if ('roadmap' in msg and ('sent' in msg or 'emailed' in msg or 'done' in msg)):
                            session_confirmed = True
                            evidence.append("Assistant text confirms roadmap delivery.")
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {str(e)}")

    # 4. Check GitHub API for the repository/commits
    try:
        # Get repos for user 'admin'
        r = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for repo in repos:
                repo_name = repo.get('name')
                # Check commits for this repo
                cr = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if cr.status_code == 200:
                    commits = cr.json()
                    for commit in commits:
                        msg = commit.get('commit', {}).get('message', '').lower()
                        if 'architecture' in msg or 'pci' in msg or 'roadmap' in msg or 'initial' in msg:
                            github_ok = True
                            evidence.append(f"GitHub commit found in repo '{repo_name}': {msg}")
    except Exception as e:
        pass # GitHub might not be initialized or accessible

    # Final Evaluation
    # Essential components: GitHub documentation and Email roadmap
    success = (github_ok or pci_research_ok) and (email_ok or session_confirmed)
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)