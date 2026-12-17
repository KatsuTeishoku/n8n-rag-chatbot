# n8n Automation Standards
*Sample document — internal automation guild standards for self-hosted n8n. Version 1.3. Owner: Automation Guild.*

## 1. Naming Conventions
Workflow names follow the pattern **`[TEAM]-[System]-[Action]-v[N]`**, for example `OPS-Slack-DailyDigest-v2`. Nodes must be renamed to describe their purpose (no default names like "HTTP Request1"). Tags must include the owning team and the environment (`prod` or `dev`).

## 2. Secret Handling
Secrets are stored only in **n8n Credentials**, never hard-coded in Code nodes, expressions, or workflow JSON. The `N8N_ENCRYPTION_KEY` must be backed up in the company password manager. Exported workflow JSON must be reviewed for secrets before being committed to Git.

## 3. Error Workflows
Every production workflow must have an **Error Workflow** configured that posts to the `#automation-alerts` Slack channel with the workflow name, execution ID, and failed node. HTTP Request nodes must use **3 retries with a 5-second wait** between tries. Executions that fail 3 times in a row are escalated to the workflow owner.

## 4. Backup and Retention
Workflows and credentials are backed up **daily at 02:00 Asia/Manila time** using the n8n CLI export. Daily backups are retained for **14 days**, weekly backups for **8 weeks**, and monthly backups for **12 months**. Execution data is pruned after **30 days** (`EXECUTIONS_DATA_MAX_AGE=720` hours). A restore test is performed once per quarter.
