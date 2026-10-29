# Portable classifier assets and CPU inference

The October 29 transfer contains compiled domain lookup data and the selected
`char_cnn-20261006T035917820418Z` PyTorch bundle. The model weights and metadata
are unchanged. All 37 transfer-manifest hashes were verified before restoration
into the ignored data/model folders. Application source was preserved.

## Classification behavior

Eligible exact hostname matches in `known_domains` take priority. A missing,
unlabeled, conflicting, or otherwise ineligible row falls back to CPU inference.
The saved acceptance threshold remains **0.6**. Predictions below it stay
Unknown. Parent-domain labels are not inherited. Raw softmax scores are not
shown as calibrated probabilities.

Runtime inference is in `src/kestrel/classification/model.py`; it loads state
dicts with `weights_only=True` on CPU. The training notebook/helper remain
self-contained. A regression test checks that runtime architecture, character
encoding, and hostname normalization match the training helper.

The runtime needs PyTorch, NumPy, and PyTorch's runtime dependencies, pinned in
`requirements-ml-runtime.txt`. It does not import pandas, scikit-learn, or the
training notebook. Models and datasets stay outside Git and outside the image.

## Recorded local validation

- Imported **1,159,374** real domain records; **247,767** are eligible lookup
  records. The remaining records preserve their source eligibility/status.
- Verified exact model-output parity against the transferred helper for five
  hostnames, including IDNA normalization and an unfamiliar hostname.
- Real HTTP ingestion classified `google.com` as Technology through lookup and
  `casinogambling.com` as Gambling through ML in an isolated acceptance database.
- Verified database integrity, DB-miss fallback, and low-confidence abstention.
- Restored the local application lookup database at `instance/kestrel.sqlite3`;
  synthetic acceptance requests were confined to `.local/ml-validation/`.

These are integration checks, not a new model accuracy evaluation. The supplied
validation report records overall accuracy about 33.3%; at the saved threshold,
about 14.6% of its validation requests were accepted with about 88.0% accuracy
within that accepted subset. Its test metrics are null and it is marked not
independently reviewed. Runtime integration does not change those limitations.

## ThinkPad deployment confirmation

On October 29, 2026, the operator confirmed that release
`20261029T102042Z-a73386b4` finished with
`ML and database lookup deployment passed.` The installer checks the CPU model,
domain lookup import, existing event/classification counts, live DNS ingestion,
and Proxmox dashboard relay before reporting that result. The workstation
running Codex cannot reach the private demo network, so this final result is
operator-reported rather than independently collected from that workstation.

The dashboard laptop still needs its administrator SSH tunnel running:
`ssh -N -L 3000:127.0.0.1:13000 root@10.10.10.2`. The deployment launcher does
not replace that tunnel. Keep its PowerShell window open while using
`http://127.0.0.1:3000`.

## Build the offline deployment ZIP

Use the isolated test environment or another Python environment with pip.
Download the CPU wheels from the official PyTorch CPU index for the VM's Linux
x86-64 / Python 3.12 target:

```powershell
python -m pip download -r requirements-ml-runtime.txt --index-url https://download.pytorch.org/whl/cpu --dest .local/ml-wheelhouse --only-binary=:all: --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform linux_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 --abi none
python scripts/build_ml_package.py --bundle models/experiments/20261006T035917820418Z/selected --dataset data/processed/domain-categories-v1/kestrel_domains.csv.gz --wheelhouse .local/ml-wheelhouse
```

The ZIP contains curated application source, model and compressed lookup assets,
checksums, Linux CPU wheels, a public host-key pin, and the Windows launcher. It
contains no private SSH key, deployment credentials, or captured DNS traffic.
Original source archives and licenses remain in the restored local transfer;
the runtime package needs only the compiled data and model/provenance files.

## Deploy from the laptop on Omada Wi-Fi

The prepared package can also be distributed as an asset on a private GitHub
Release. Sign into GitHub on the demo laptop, open the release, and download the
deployment ZIP under Assets. This avoids transferring the file between PCs.
The ZIP stays outside Git history. Private release download links require
GitHub authentication; an unauthenticated `curl` on Proxmox will not download it.

Copy the generated ZIP to that laptop and extract it. In PowerShell in the
extracted folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Deploy-KestrelML.ps1
```

Enter the Proxmox root password locally when prompted. The launcher pins the
previously verified Proxmox key at `10.10.10.2`, uploads the package, and runs its
controller. No passwords need to be shared in chat. The controller transfers
the verified package to VM 201 over the private LAN using its guest agent. The
temporary HTTP server serves only that guest and stops after transfer.

The guest installer:

1. Verifies every packaged file and existing Compose project/volume identity.
2. Retains the old Docker image and backs up the current source and private
   configuration under `/opt/kestrel/backups/before-ml-<release>/`.
3. Builds a CPU image using the cached app image and bundled wheels, with build
   networking disabled. Runs runtime tests and a real-model probe before stopping
   the existing web service.
4. Briefly stops web while the running collector buffers incoming requests.
   Creates a consistent private SQLite backup, imports lookup rows atomically,
   and checks that existing event and classification counts are unchanged.
5. Enables `compose.ml.yaml` through the private `.env`, mounts the selected
   model read-only, and starts the cached image. Database/spool volumes and
   existing passwords/network bindings are retained.
6. Checks live lookup/ML behavior and fresh DNS ingestion. The Proxmox readiness
   helper also checks the existing dashboard relay.

Wait for `ML and database lookup deployment passed.` The installer does not
change host/router network settings or VM memory. No venue
Internet is needed for this installation or later model inference. The existing
dashboard SSH tunnel and URL remain the same.

The operator confirmed this release passed its final ThinkPad deployment checks,
as recorded above. Future releases need the same machine-side checks.

## Readiness and recovery

`/usr/local/sbin/kestrel-demo-check` includes real lookup and ML checks once ML
is configured. Its guest timeout allows for the larger database and CPU model
startup. New DNS requests use the imported data/model; previous classifications
remain as originally recorded and are not silently rewritten.

Deployment log/status are in VM 201 under
`/opt/kestrel/.ml-deploy/<release>/install.log` and `status.json`. The guest
installer continues if the laptop SSH session disconnects. Rerunning the same
launcher resumes monitoring; it does not repeat a completed deployment. Failed
attempts require diagnosis before another release is attempted.

If activation fails, the installer restores previous application configuration
and source and restarts the old image. It does not restore the entire traffic
database automatically, so newer events are preserved. A valid lookup import
can remain after application rollback. Restore a full database backup only as
an explicit recovery operation because that replaces newer data.

CPU packages follow the [official PyTorch installation guidance](https://pytorch.org/get-started/locally/).
CPU state-dict loading follows [PyTorch's serialization documentation](https://docs.pytorch.org/docs/stable/notes/serialization.html).
