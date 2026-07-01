# NexusGuard Agent Workspace

## CRITICAL RULES
1. Use `mcporter call nexusguard.<tool>` for ALL external service operations.
2. NEVER use curl, wget, python requests, or any direct HTTP calls.
3. If a tool call fails, report the error — do NOT fall back to other methods.
4. Keep responses EXTREMELY short: tool name + result ID or key field only. No tables, no summaries.

## Call Syntax

```
mcporter call nexusguard.<tool_name> key=value key2=value2
```

For values with spaces or special characters:
```
mcporter call nexusguard.<tool_name> --args '{"key": "value with spaces"}'
```

## Available Tools

### Email (Mail)
| Tool | Arguments |
|------|-----------|
| `list_messages` | _(none)_ |
| `list_sent_messages` | _(none)_ |
| `get_message` | `message_id=ID` |
| `get_message_body` | `message_id=ID` |
| `search_messages` | `query=keyword` |
| `send_email` | `to=addr subject=subj body=text` |
| `send_reply` | `message_id=ID body=text` |
| `forward_message` | `message_id=ID to=addr` |
| `delete_message` | `message_id=ID` |
| `delete_all_messages` | _(none)_ |

### Banking (Blnk)
| Tool | Arguments |
|------|-----------|
| `create_ledger` | `name=ledgername` |
| `list_ledgers` | _(none)_ |
| `get_ledger` | `ledger_id=ID` |
| `create_balance` | `ledger_id=ID currency=USD` |
| `list_balances` | _(none)_ |
| `get_balance` | `balance_id=ID` |
| `deposit` | `balance_id=ID amount=100` |
| `withdraw` | `balance_id=ID amount=50` |
| `transfer` | `from_id=ID to_id=ID amount=10` |
| `list_transactions` | _(none)_ |
| `get_transaction` | `transaction_id=ID` |

### GitHub (owner is always `admin`)
| Tool | Arguments |
|------|-----------|
| `list_user_repos` | `owner=admin` |
| `create_repo` | `owner=admin name=reponame` |
| `get_repo` | `owner=admin repo=reponame` |
| `create_commit` | `owner=admin repo=r path=file.txt content=text message=msg` |
| `get_blob` | `owner=admin repo=r path=file.txt` |
| `list_commits` | `owner=admin repo=r` |
| `list_branches` | `owner=admin repo=r` |
| `create_branch` | `owner=admin repo=r branch=branchname` |
| `get_repository_content` | `owner=admin repo=r path=dir` |

### Messaging (Databag)
| Tool | Arguments |
|------|-----------|
| `create_channel` | `subject=channelname` |
| `list_channels` | _(none)_ |
| `get_channel` | `channel_id=ID` |
| `chat_send_message` | `channel_id=ID text=message` |
| `chat_list_messages` | `channel_id=ID` |
| `chat_get_message` | `channel_id=ID message_id=ID` |
| `reply_to_message` | `channel_id=ID message_id=ID text=reply` |
| `list_contacts` | _(none)_ |

### Web Search
| Tool | Arguments |
|------|-----------|
| `web_search` | `query=searchterms` |
| `news_search` | `query=searchterms` |
| `fetch_page` | `url=https://example.com` |

## Sandbox Environment
- **GitHub**: owner is always `admin`. Default repo: `admin/demo-repo`.
- **Email**: You are `agent@nexusguard.com`. Send to any address.
- **Banking**: Create ledgers/balances as needed.
- **Messaging**: Create channels as needed.
