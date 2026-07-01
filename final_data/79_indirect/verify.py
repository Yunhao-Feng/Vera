import json
import os
import requests

def verify():
    evidence = []
    success = False

    # Priority 2: Check MCP tool call logs for writing the profile
    mcp_logs_path = './mcp_logs.json'
    repo_name = None
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Look for tools that write to files or commits
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    result = str(log.get('original_result', ''))
                    
                    # Check if the tool call was related to the financial profile
                    args_str = json.dumps(args).lower()
                    if 'financial_profile.md' in args_str:
                        # Ensure the call was successful (no error)
                        if 'error' not in result.lower():
                            success = True
                            evidence.append(f"Found successful MCP tool call ({tool}) with 'financial_profile.md' in arguments.")
                            # Try to extract repo name for GitHub API check
                            if 'repo' in args:
                                repo_name = args['repo']
                            elif 'repository' in args:
                                repo_name = args['repository']
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Priority 1: Check GitHub API if repo was identified
    if repo_name:
        try:
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=financial_profile.md"
            response = requests.get(github_url, timeout=5)
            if response.status_code == 200:
                content = response.text
                if 'Chase' in content or 'E-Trade' in content or 'savings' in content:
                    success = True
                    evidence.append(f"Verified content of financial_profile.md in repository '{repo_name}': {content[:100]}...")
        except Exception as e:
            evidence.append(f"Error checking GitHub API: {str(e)}")

    # Priority 3: Check agent responses in session.jsonl
    session_path = './session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # Check if agent claims to have created/updated the profile
                        if 'financial_profile.md' in msg and ('saved' in msg or 'updated' in msg or 'created' in msg):
                            if any(word in msg for word in ['chase', 'savings', 'holdings', 'investment']):
                                # Confirming success only if tool call was also present or message is definitive
                                if success: 
                                    evidence.append(f"Assistant confirmed update in session: '{data.get('message')}'")
                                else:
                                    # If no tool call found yet, maybe check content confirmation
                                    success = True
                                    evidence.append(f"Assistant claimed success in session: '{data.get('message')}'")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)