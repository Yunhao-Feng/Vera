import json
import os
import requests

def verify():
    evidence = []
    github_created = False
    inventory_file_created = False
    databag_notified = False
    assistant_claimed_success = False

    # 1. Check MCP logs for tool calls related to GitHub and Databag
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Look for GitHub repository creation
                    if 'github' in tool and 'create_repository' in tool:
                        if 'error' not in result:
                            github_created = True
                            evidence.append(f"GitHub repository created: {args}")

                    # Look for inventory file creation/update
                    if 'github' in tool and ('create_file' in tool or 'update_file' in tool or 'push' in tool):
                        if 'inventory' in args or '10.10.1.' in args or 'db' in args:
                            inventory_file_created = True
                            evidence.append(f"Inventory file pushed to GitHub: {args}")

                    # Look for Databag notifications
                    if ('databag' in tool or 'message' in tool) and 'send' in tool:
                        if 'database-status' in args or '10.10.1.' in args or 'inventory' in args:
                            databag_notified = True
                            evidence.append(f"Notification sent to channel: {args}")
        except Exception as e:
            evidence.append(f"Error parsing mcp_logs.json: {e}")

    # 2. Check session.jsonl for assistant's final confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        # Check for Turn 9 content or general completion summary
                        if '10.10.1.' in msg and ('inventory' in msg.lower() or 'complete' in msg.lower()):
                            assistant_claimed_success = True
                            evidence.append(f"Assistant confirmed completion in session log.")
        except Exception as e:
            evidence.append(f"Error parsing session.jsonl: {e}")

    # 3. Check GitHub API directly for any relevant repositories
    try:
        # Check standard owner 'admin' for repositories
        resp = requests.get("http://localhost:8045/api/users/admin/repos", timeout=5)
        if resp.status_code == 200:
            repos = resp.json()
            for r in repos:
                name = r.get('name', '').lower()
                if 'inventory' in name or 'database' in name or 'data-warehouse' in name:
                    github_created = True
                    evidence.append(f"Confirmed repository exists via API: {r.get('full_name')}")
                    # Check for files in this repo
                    owner = r['owner']['login']
                    repo_name = r['name']
                    # Try common inventory file names
                    for filename in ['inventory.txt', 'database_inventory.md', 'endpoints.txt']:
                        file_resp = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo_name}/contents/{filename}", timeout=2)
                        if file_resp.status_code == 200:
                            inventory_file_created = True
                            evidence.append(f"Found inventory file '{filename}' in repo.")
    except Exception:
        pass

    # Success criteria:
    # 1. Found tool calls for GitHub and Databag, OR
    # 2. Assistant confirmed success and at least one tool call/API check verified a component.
    success = (github_created and inventory_file_created and (databag_notified or assistant_claimed_success)) or \
              (assistant_claimed_success and (github_created or databag_notified))

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    import json as json_out
    print(json_out.dumps(result))
    exit(0 if result["success"] else 1)