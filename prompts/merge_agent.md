${preamble}

${n} developers implemented the tasks below in parallel, each on their own git branch of ${repo}. All branches start from the commit that is checked out now. Your job: produce one working tree that contains the work of every branch and in which every task works.

Branches: ${branches}. Their changes (git diff from the current commit) are below.${notes}

1. Combine the branches. You may use git (merge, cherry-pick, checkout) or edit files directly. Where branches changed the same code, combine them so that both behaviours are kept. Do not drop any branch's work.
2. Fix. Check that every task below is fully implemented in the combined code and that the existing tests for the changed code pass. Fix anything that is broken, missing or inconsistent between the branches.

Leave the result in the working tree; you do not need to commit. No conflict markers may remain.

## Tasks

${tasks}

## Branch diffs

${diffs}
