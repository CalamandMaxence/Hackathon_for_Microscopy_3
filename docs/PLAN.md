# Hackathon3: choose a subject, set up the repo, run 2 coders with several Claude sessions

## Context
Two coders, two laptops, one shared GitHub repo, and several Claude Code sessions per person. We need:
(1) enough knowledge of both candidate subjects to pick one,
(2) a repo layout and set of CLAUDE.md rules that prevent merge conflicts and mix-ups,
(3) one exploration notebook per subject.
Max downloads the datasets himself. The notebooks are written now and run once the data is in `data/`.

## What the data actually contains (read remotely from the Zenodo zip indexes)
**Subject 1.8, segmentation QA without ground truth (about 14 GB in total)**
- CryoET vesicles (3.4 GB): `image/CryoET###.tiff` ×47 (26–140 MB each), `segmentations/CryoET###_pred_#.tif` ×376, `sample_groundtruth/*_gt.tiff` ×5.
- Placenta sCT (9.4 GB): `image/WL###.tif` ×20 (537 MB each), `segmentations/WL###_pred_###.tif` ×200, 2 GT files. Each volume fits in 15 GB of RAM if loaded one at a time.
- FIB-SEM 2D (1.1 GB): 169 images, 1536×1024 px, each with 4 labels in slots A–D. `key.csv` marks which slot is `proofread` and which are `model_1..3`. **This is the only part with an objective score** (pick the proofread label; the hidden test set has 169 more images).

**Subject 1.26, SARS-CoV-2 trajectory fingerprinting (1.25 GB, tabular parquet only, no raw movies)**
- `tables/tracks_all.parquet` (98,838 tracks) and `segments_all.parquet` (231,288 DC-MSS segments with `class_final`, `D`, `conf_radius`, MSS slope and more). Per-movie `spots/*.parquet` hold x,y,t for each localisation (26.7 M points).
- It includes `code/hackathon_utils.py`, `starter_notebook.ipynb` and a full DATA_DICTIONARY.
- Conditions: Calu-3 {Wuhan, Omicron BA.1, NL63 active/inactive}, and LLC {Wuhan, NL63}. **The data has LLC cells, not Vero E6, and has no Omicron on LLC.** Ask the organisers about this.
- Traps: frame intervals differ (20/24/33/50 ms), so descriptors must be expressed in physical units and checked for robustness. Use `qc_pass`, compare replicates D1 and D2, and use NL63 active vs inactive as the built-in control.
- There is no ground truth, so the evaluation is about robustness and biological interpretation.

**Recommendation.** Subject 2 suits 2 people on laptops without a GPU: the data is clean and small, and the work splits naturally into (A) the descriptor module and (B) comparison, statistics and story. Pick subject 1 if you want a measurable ML result (FIB-SEM accuracy on the test set). Its natural split is FIB-SEM (scored) for one person and 3D cryoET/placenta (heavy, I/O-bound) for the other. Decide after the notebooks.

## Repo layout (same skeleton for either subject)
```
CLAUDE.md               # global rules, short (see below)
ROADMAP.md              # phases + milestones, edited only by "lead" at sync points
CONTRACTS.md            # data schemas / function signatures shared between the two halves
tasks/                  # ONE FILE PER TASK -> no merge conflicts on a shared board
  T001-load-tracks.md   #   frontmatter: owner, status(todo|doing|done), branch, depends
notes/
  max.md  sam.md   # append-only handoff log per person (and per Claude session)
src/hack/
  common/  CLAUDE.md    # shared utils (io, paths, plotting). Changes = tiny PR, announce
  <areaA>/ CLAUDE.md    # owned by person A (e.g. features/ or fibsem/)
  <areaB>/ CLAUDE.md    # owned by person B (e.g. analysis/ or volume3d/)
notebooks/
  00_subject1_overview.ipynb  00_subject2_overview.ipynb
  max/  sam/       # personal scratch notebooks, never edited by the other
scripts/                # reproducible CLI entry points producing results/
data/  results/         # gitignored; DATA_DIR env var overrides location
pyproject.toml uv.lock .gitignore .gitattributes .pre-commit-config.yaml
```

## Rules for avoiding conflicts (they go into the root CLAUDE.md)
1. **Ownership by directory.** Each person, and each of their Claude sessions, writes only in their own area, in `notebooks/<me>/`, in `notes/<me>.md` and in their own `tasks/*.md`. Changes to `common/`, `CONTRACTS.md` or `pyproject.toml` go in a small separate commit that is announced to the other person.
2. **One Claude session, one git worktree, one branch.** Branches are named `<me>/<task-id>-slug`. Create one with `git worktree add ../hack-<task> -b max/T004-msd`. Two Claude sessions never share a working tree.
3. **Short-lived branches.** Run `git pull --rebase origin main` before starting and before pushing. Merge to main within about 1–2 h, as a fast-forward or a small PR.
4. **Contracts first.** In the first hour, agree on the interfaces in CONTRACTS.md, for example "`features.parquet`: one row per track_id, columns …" or "`score(image, label) -> float`". After that, each side can build against stubs or fake data.
5. **Notebooks don't merge.** Shared notebooks are paired with jupytext `.py` files, outputs are stripped by `nbstripout` (pre-commit), and only the owner edits them. Results come from `scripts/`, not from notebooks.
6. **Task claim protocol.** To claim a task, create or edit its file in `tasks/` with `owner: me, status: doing`, commit it, and push straight away. Before starting a task, Claude checks that nobody else has claimed it.
7. **Handoff memory.** At the end of every Claude session, append 3–5 lines to `notes/<me>.md`: what was done, what's next, any gotchas. A new session reads these first. This file is the "sub-context memory".
8. **Dependencies.** Only `uv add` changes the dependencies. If `uv.lock` conflicts, take main's version and rerun `uv lock` rather than hand-merging.
9. Never commit data, large outputs or secrets. Paths go through `hack.common.paths` (`DATA_DIR` env, default `./data`).

Scoped memory: each `src/hack/<area>/CLAUDE.md` holds only what concerns that area: its purpose, owner, contract it implements, conventions and open questions. Claude loads these automatically when it works in that folder. Personal preferences go in `CLAUDE.local.md`, which is gitignored.

## Roadmap template (ROADMAP.md, relative hours)
- **H0–1, setup:** repo, uv env, contracts, task files T001–T010 split by area.
- **H1–3, explore and baselines:** the overview notebook, then a naive baseline end-to-end. Subject 1: consensus or inter-prediction agreement score. Subject 2: per-track descriptors from the segments table.
- **H3–mid, iterate:** each person on their own area, with a sync every ~2 h (merge main, update ROADMAP and tasks).
- **Mid-to-end −4h, robustness:** replicates, thresholds, held-out data, figures.
- **Last 4h, freeze:** no new features. Figures, slides and README. Only bug-fixes go to main.

## Environment: a short note on uv versus conda
`uv` reads `pyproject.toml`, writes `uv.lock`, and `uv sync` rebuilds the exact same env on both laptops in seconds; `uv run jupyter lab` runs without activating anything. Install it with `curl -LsSf https://astral.sh/uv/install.sh | sh`. Use conda instead only if napari or CUDA give trouble. Base deps: numpy, pandas, pyarrow, scipy, scikit-image, scikit-learn, tifffile, matplotlib, seaborn, imageio[ffmpeg], jupyterlab, jupytext, nbstripout, pre-commit. Optional: napari.

## Download commands (Max runs these himself)
```
mkdir -p data/s1_cryoet data/s1_placenta data/s1_fibsem data/s2_sars2
wget -P data/s1_fibsem https://zenodo.org/records/24786597/files/{data.zip,data.csv,labels.csv,key.csv,data_preview.png}
wget -P data/s1_cryoet  https://zenodo.org/records/24830753/files/CryoET_Synaptic_Vesicle.zip
wget -P data/s1_placenta https://zenodo.org/records/24831145/files/dataset.zip
wget -P data/s2_sars2   https://zenodo.org/records/24957323/files/SARS2_surface_dynamics_hackathon.zip
```
(If the brace expansion fails, use the `?download=1` URLs one by one.)

## Files I will create once the plan is approved
- `CLAUDE.md`, `ROADMAP.md`, `CONTRACTS.md` (with placeholders for each subject), `tasks/_TEMPLATE.md`, `notes/max.md`, `notes/README.md`
- `src/hack/common/paths.py`, `io.py` (lazy tiff loading with `tifffile.memmap` where possible), and `src/hack/common/CLAUDE.md`
- `pyproject.toml`, `.gitignore` (data/, results/, *.zip, .env, CLAUDE.local.md), `.pre-commit-config.yaml` (nbstripout), `.gitattributes`
- `notebooks/00_subject1_overview.ipynb`:
  - FIB-SEM: an image with the 4 label overlays, class histograms per slot, and the distribution of `key.csv`. A quick baseline is to score each slot by its agreement with the other 3 and report the accuracy of picking the proofread label.
  - CryoET: orthoslices, prediction overlays, the pairwise Dice matrix between predictions, and Dice against GT for the 5 GT tomograms.
  - Placenta: a single volume, slices with predictions overlaid, and agreement between the predictions.
  - "Movie": an mp4 or gif sweeping through the z-slices with the overlays.
- `notebooks/00_subject2_overview.ipynb`: load the tables with their `hackathon_utils`, the condition summary, frame intervals and the QC count. Example tracks coloured by `class_final`, an **animated mp4 of the trajectories in one movie** (there are no raw images, so the spots get animated), D and conf_radius per state and condition, dwell-time histograms, a 4×4 transition matrix per condition, and a check that replicates D1 and D2 agree.
- `git init`, first commit. Max creates the GitHub repo and adds the sam; the gh CLI isn't installed, so I'll give the commands.

## Verification
- `uv sync && uv run python -c "import hack"` works on a fresh clone.
- After the download, both notebooks run top to bottom with `uv run jupyter nbconvert --execute`, without running out of memory (one 3D volume at a time).
- Merge drill: two worktrees edit their own areas plus their own task files, both rebase and push, with no conflicts. A notebook commit contains no outputs.
