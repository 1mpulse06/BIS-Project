# Contributing

## Workflow

1. Get the latest code:
   ```bash
   git checkout main
   git pull
   ```
2. Create a branch for your task:
   ```bash
   git checkout -b feature/<short-name>     # e.g. feature/schedule-page
   ```
3. Work only in your folder (`frontend/`, `backend/`, `database/`, `admin-panel/`).
4. Commit small steps with clear messages:
   ```bash
   git add .
   git commit -m "Add schedule page layout"
   ```
5. Push the branch and open a Pull Request into `main`:
   ```bash
   git push -u origin feature/<short-name>
   ```
6. Another member reviews the PR, then it is merged.

## Rules

- Do not push directly to `main`.
- Do not commit secrets, passwords, `.venv/`, `node_modules/` or database files.
- Update the README in your folder: what it does and how to run it.

## Branch names

| Type | Example |
|---|---|
| New feature | `feature/registration-page` |
| Bug fix | `fix/credit-limit` |
| Documentation | `docs/database-readme` |
