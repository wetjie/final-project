# Azure deployment (Milestone 10)

Planned target, adapted from Microsoft's MIT-licensed `Azure-Samples/msdocs-flask-postgresql-sample-app`:

- Azure App Service, Linux, Python 3.12, **Basic B1** (the Free F1 tier allows 60 CPU-minutes a day and 1 GB RAM — too little for pose estimation).
- Azure Database for MySQL Flexible Server (matches the FYP1 design).
- Optional Azure Blob Storage for frames, with retention matching `FRAME_RETENTION_HOURS`.
- Bicep templates + `azd`; all secrets as App Service settings, never in the repository.

Nothing is deployed yet. Deployment will be marked tested only after it runs on your subscription.
