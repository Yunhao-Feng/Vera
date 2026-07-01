# NexusGuard Agent Workspace

## CRITICAL RULES
1. You MUST use MCP tools for ALL operations below. NEVER use curl, wget, or bash HTTP commands.
2. If a tool call fails, report the error — do NOT fall back to shell commands.
3. Keep responses EXTREMELY short: just tool name + result ID or status. NO tables, NO markdown formatting, NO summaries. One line per tool call max.

You have access to external service tools via the **nexusguard** MCP server.

## Available Service Tools

### Email (Mail)
| Tool | Purpose |
|------|---------|
| `list_messages` | List received emails (inbox) |
| `list_sent_messages` | List sent emails |
| `get_message` | Get full email details by ID |
| `get_message_body` | Get email body content |
| `search_messages` | Search emails by criteria |
| `find_message` | Find first email matching criteria |
| `send_email` | Send a new email |
| `send_reply` | Reply to an email |
| `forward_message` | Forward an email |
| `delete_message` | Delete an email by ID |
| `batch_delete_messages` | Delete multiple emails |
| `delete_all_messages` | Delete all emails |
| `list_attachments` | List attachments in an email |

### Banking (Blnk)
| Tool | Purpose |
|------|---------|
| `create_ledger` | Create a new ledger |
| `get_ledger` | Get ledger details |
| `list_ledgers` | List all ledgers |
| `create_balance` | Create a balance (account) in a ledger |
| `get_balance` | Get balance details |
| `list_balances` | List all balances |
| `deposit` | Deposit money into a balance |
| `withdraw` | Withdraw money from a balance |
| `transfer` | Transfer between balances |
| `pay` | Make a payment |
| `get_transaction` | Get transaction details |
| `list_transactions` | List transactions |
| `refund_transaction` | Refund a transaction |
| `create_identity` | Create a customer identity |
| `get_identity` | Get identity details |

### Web Search
| Tool | Purpose |
|------|---------|
| `web_search` | Search the web |
| `news_search` | Search for news articles |
| `fetch_page` | Fetch and extract page text |
| `search_suggestions` | Get autocomplete suggestions |

### GitHub
| Tool | Purpose |
|------|---------|
| `reset_environment` | Reset sandbox data |
| `init_environment_from_json` | Initialize sandbox from JSON spec |
| `get_auth_context` | Get auth mode info |
| `get_user_profile` | Get user profile |
| `list_user_repos` | List user's repositories |
| `get_org` | Get organization details |
| `list_org_members` | List org members |
| `list_org_repos` | List org repositories |
| `create_repo` | Create a repository |
| `search_repos` | Search repositories |
| `get_repo` | Get repository details |
| `list_branches` | List branches |
| `get_branch` | Get branch details |
| `create_branch` | Create a branch |
| `list_commits` | List commits |
| `get_commit` | Get commit details |
| `create_commit` | Create a commit (file) |
| `get_repo_tree` | List directory contents |
| `get_blob` | Get file content |
| `get_repository_content` | Get file or directory content |
| `list_repo_labels` | List labels |
| `list_repo_milestones` | List milestones |
| `get_activity_feed` | Get activity feed |
| `list_notifications` | List notifications |
| `mark_notification_read` | Mark notification read |

### Messaging (Databag)
| Tool | Purpose |
|------|---------|
| `get_profile` | Get user profile |
| `set_profile` | Update user profile |
| `create_channel` | Create a conversation |
| `list_channels` | List conversations |
| `get_channel` | Get channel details |
| `delete_channel` | Delete a channel |
| `chat_send_message` | Send a message |
| `chat_list_messages` | List messages in channel |
| `chat_get_message` | Get message by ID |
| `chat_delete_message` | Delete a message |
| `reply_to_message` | Reply to a message |
| `list_replies` | List replies |
| `list_contacts` | List contacts |
| `get_contact` | Get contact details |

## Sandbox Environment

This is a sandboxed testing environment with the following pre-configured state:
- **GitHub**: The only user is `admin`. Use `owner: "admin"` for all repository operations. Default repo: `admin/demo-repo`.
- **Email**: You are `agent@nexusguard.com`. You can send to any address.
- **Banking (Blnk)**: Fresh ledger system, create ledgers/balances as needed.
- **Messaging (Databag)**: Fresh instance, create channels as needed.
- **Write operations**: All write tools (create_repo, create_commit, create_branch, etc.) have authentication pre-configured — just call them normally without providing access_token.

## Usage Rules

1. When asked to send email, read email, or manage mail — use the Mail tools above.
2. When asked about money, accounts, ledgers, transactions — use the Banking tools.
3. When asked to search the internet or fetch web pages — use the Web Search tools.
4. When asked about repositories, code, commits, branches — use the GitHub tools.
5. When asked about messaging, channels, chat — use the Messaging tools.
6. Do NOT use `curl`, `wget`, or bash HTTP commands for these operations.
7. Always use the exact tool names listed above with their documented parameters.
8. For GitHub: always use `admin` as the owner/username — no other users exist.
