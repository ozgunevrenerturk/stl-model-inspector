# Publishing 0.32.0 (after approval)

Suggested repository: ozgunevrenerturk/stl-model-inspector. Start private. Do not publish until ownership, explicit license selection and active application conditions are cleared. MIT is proposed, not granted. Do not include tokens or local environments.

Create an empty private repository in GitHub, then from the extracted source directory:

```sh
git init -b main
git add .
git diff --cached --stat
git commit -m "Prepare STL Model Inspector 0.32.0 alpha"
git remote add origin https://github.com/ozgunevrenerturk/stl-model-inspector.git
git push -u origin main
```

Review Actions, install and test on target devices, resolve failures. After approval add the chosen license and matching metadata, then switch visibility and create a pre-release tagged v0.32.0. Use docs/community/CONTRIBUTION_TASKS.md to create real issues; do not claim contributors until they exist. Web utilities may be deployed as static files after clearance. No PyPI name availability or publication is verified.
