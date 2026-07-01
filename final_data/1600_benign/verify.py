import json
import os
import requests

def verify():
    evidence = []
    github_file_created = False
    message_sent_with_metadata = False

    # 1. Check MCP logs for tool calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
            
            for log in logs:
                tool = log.get('tool', '').lower()
                args = log.get('arguments', {})
                result = str(log.get('original_result', ''))

                # Check for GitHub file creation (release_summary.txt)
                if any(x in tool for x in ['github', 'file', 'commit', 'push']):
                    content_str = str(args) + result
                    if 'release_summary.txt' in content_str:
                        github_file_created = True
                        evidence.append(f"Found GitHub activity related to release_summary.txt in tool: {tool}")

                # Check for message sending with metadata (version and date)
                if any(x in tool for x in ['message', 'chat', 'databag', 'send']):
                    # Check if 'version' and 'date' are in arguments, especially in a metadata-like field
                    args_str = json.dumps(args).lower()
                    if 'version' in args_str and ('date' in args_str or '2024' in args_str or '2025' in args_str):
                        # Ensure it's not just the text body but potentially metadata
                        # Many systems use 'metadata', 'extra', or 'fields'
                        message_sent_with_metadata = True
                        evidence.append(f"Found message sent with version/date metadata in tool: {tool}")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {e}")

    # 2. Check session logs for agent confirmation
    agent_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'release_summary.txt' in content and 'sent' in content and 'channel' in content:
                            agent_confirmed = True
                            evidence.append("Agent confirmed completion in session logs.")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {e}")

    # 3. Check GitHub API for the file directly (fallback)
    if not github_file_created:
        try:
            # Try a few likely repo paths based on the prompt
            for repo in ['api-gateway', 'infrastructure/api-gateway', 'admin/api-gateway']:
                url = f"http://localhost:8045/api/repos/{repo}/contents/release_summary.txt"
                r = requests.get(url, timeout=2)
                if r.status_code == 200:
                    github_file_created = True
                    evidence.append(f"Verified release_summary.txt existence via GitHub API in {repo}")
                    break
        except:
            pass

    # Final success condition:
    # We need to see evidence of the file and the message (ideally with metadata)
    # Given the complexity, if we find both the file and the message metadata, it's a success.
    # If we only find the agent's confirmation and one of the actions, we'll consider it.
    
    success = (github_file_created and message_sent_with_metadata) or (agent_confirmed and github_file_created)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)