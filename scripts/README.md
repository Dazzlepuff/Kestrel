# Scripts

Place repeatable setup, dataset preparation, training, and demo helpers here.
Document each script's inputs, outputs, prerequisites, and invocation.

## Deployment helpers

See [deployment](../docs/deployment.md) and the [lab validation record](../docs/deployment-validation.md).

- `configure_deployment.py`: create random local `.env` credentials without overwriting an existing file.
- `deploy.sh`: validate Compose, build the shared image once, start services, and wait for web health.
- `maintain.py`: consistent SQLite backup and explicit event/classification/metadata pruning.
- `test_runtime.py`: run runtime/data and dashboard API regressions without ML training packages.
- `proxmox_create_vm.sh`: create a collision-checked new Ubuntu VM using a verified cloud image.
- `restrict_collector.sh`: restrict the deployed Docker collector port to pfSense using DOCKER-USER.
- `setup_vm_operations.sh`: install the retention timer, collector firewall, and optional dashboard relay.
- `setup_dashboard_relay.sh`: provision only the dedicated Proxmox relay account from the VM's public key.
- `restrict_relay_ssh.sh`: validate and apply dedicated-account forwarding limits while checking that administrator SSH settings stay identical.
- `configure_lab_startup.sh`: set startup ordering for verified lab VMs 200 and 201; no guest restart.
- `proxmox_portable.py`: stage private management, apply a cutover with timed rollback, and confirm from the demo-side console.
- `check_portable_host.py` / `check_portable_guest.py`: verify local DNS ingestion and dashboard readiness separately from venue Internet availability.
- `Open-KestrelDemo.ps1`: open the private-side dashboard tunnel from a Windows demo laptop with the server public key pinned.
- `check_classifier_assets.py`: verify the real model, abstention, exact lookup priority, and DB-miss inference without creating DNS events.
- `build_ml_package.py`: package curated source, verified classifier assets, and Linux CPU wheels for offline deployment.
- `Deploy-KestrelML.ps1`: upload and run that package from the Windows laptop on Omada Wi-Fi.
- `deploy_ml_host.py` / `deploy_ml_guest.py`: install through the Proxmox guest agent with backups, candidate tests, event preservation, and application rollback. See [ML deployment](../docs/ml-deployment.md).
- `build_dashboard_package.py` / `deploy_dashboard_guest.py`: build and install a small app update using the CPU runtime and classifier assets already on the portable VM. See [dashboard update](../docs/dashboard-update.md).
- `check_dashboard_filter.py`: verify the installed Settings removal and known-category API filter with the existing dashboard credentials.

## Domain dataset

See [dataset documentation](../data/domains/README.md) and the
[compilation report](../docs/research/domain-dataset-v1.md).

- `fetch_domain_sources.py`: downloads/caches public Curlie, UT1, Tranco,
  language mapping, suffix list, and provenance files. Requires network access.
- `build_domain_dataset.py`: compiles the local sources into CSV/gzip with
  explicit unknown/conflict states. Requires `requirements-data.txt`; no network.
- `validate_domain_dataset.py`: validates every generated row and gzip integrity.
