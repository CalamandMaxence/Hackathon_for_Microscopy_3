# Microscopy hackathon

Two people, one repo, several Claude sessions each. Rules: `CLAUDE.md`. Plan and subject notes: `docs/`.

## 1. Setup on a remote machine (Hive or any other remote desktop)
Laptops only need a browser or remote-desktop client. Data, env and code all live on the remote machine.

### 1.1 Install uv and get the code
Linux or macOS terminal:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # no root needed; then open a new terminal
git clone <repo-url> hack && cd hack
uv sync                                             # builds .venv from uv.lock
uv run pre-commit install
cp CLAUDE.local.md.example CLAUDE.local.md          # set HACK_USER=max or sam
```
Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, then the same commands.

### 1.2 Data
Download on the remote machine itself (its connection is faster than the site wifi). Pick only the chosen subject:
```bash
export DATA_DIR=$HOME/data          # or a scratch / large disk; put this line in ~/.bashrc
python3 scripts/download_data.py s2       # subject 1.26, 1.25 GB
python3 scripts/download_data.py fibsem   # subject 1.8, 2D part only, 1.1 GB
python3 scripts/download_data.py s1       # subject 1.8, everything, about 14 GB unzipped
```
It resumes if interrupted and deletes each zip after unzipping (pass `--keep-zip` to keep it).
Check the free disk first: `df -h $DATA_DIR`. If both people share one machine, share one `DATA_DIR`.

### 1.3 Check
```bash
uv run python -c "from hack.common import paths; print(paths.DATA_DIR, paths.sars2_root())"
uv run jupyter lab --no-browser --port 8888
```
If jupyter runs on a remote host you reach by ssh, tunnel it: `ssh -L 8888:localhost:8888 <host>`.

### 1.4 Data layout
```
$DATA_DIR/
  s1_fibsem/     data.csv labels.csv key.csv data_preview.png + unzipped images and labels
  s1_cryoet/     image/CryoET###.tiff  segmentations/CryoET###_pred_#.tif  sample_groundtruth/*_gt.tiff
  s1_placenta/   image/WL###.tif  segmentations/WL###_pred_###.tif  (2 GT files)
  s2_sars2/      tables/*.parquet  wells/<well>_<virus>/spots/*.parquet  code/hackathon_utils.py
```
The zips may add one extra folder level; `paths.cryoet_root()` and the other `*_root()` helpers find it.

## 2. Daily work
See `docs/WORKFLOW.md`. In short: `/board` to see tasks, `/claim T005`, one worktree per Claude session,
`/sync` before pushing, `/handoff` at the end of a session.
