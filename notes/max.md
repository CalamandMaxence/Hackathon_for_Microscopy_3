# max

## 2026-12-15 13:38 T001 main
- done: own clone at H:/PROJECTS-03/Maxence/Hackathon_for_Microscopy_3 on shared data (user env DATA_DIR, HACK_USER=max); Python 3.12 pin + uv.lock; nbstripout as git filter (+ extrakeys for kernel metadata); paths.fibsem_path(); T001 first-look notebooks notebooks/max/01-03 pushed (7747eb0); findings in docs/SUBJECTS.md "First-look notebooks".
- next (setup left): ROADMAP lead + area owners (A fibsem / B volume3d, rename area_a/area_b), create the next tasks (max odd ids, sam even ids), send organiser questions (3D voxel sizes, how GT/preds were made, may we link slots across repeat exposures of a lamella).
- next (design): turn findings into tasks, e.g. FIB-SEM picker with group-wise CV (36 look-alike groups), 3D score = agreement + low-threshold-vote reference + texture/fragment features behind the score() contract (CONTRACTS.md).
- gotchas: pre-commit stash wipes local notebook outputs if a notebook has unstaged edits during a commit, so stage notebooks fully or commit them first; no pushing straight to main from now on: every change, notes included, goes on a max/Txxx-slug branch in its own worktree (CLAUDE.md), then a PR; Git login is via Credential Manager.
