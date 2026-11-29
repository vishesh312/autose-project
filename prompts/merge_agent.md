${preamble}

${n} developers implemented the tasks below in parallel, each on their own git branch of ${repo}. All branches start from the commit that is checked out now. Your job: produce one working tree that contains the work of every branch, so that every task works.

Branches: ${branches}. Their changes (git diff from the current commit) are below. You may use git (merge, cherry-pick, checkout) or edit files directly. Where branches changed the same code, combine them so that both behaviours are kept. Do not add functionality that no branch has, and do not change unrelated code. Check the result (for example, run the relevant existing tests) if you can. Leave the result in the working tree; you do not need to commit. No conflict markers may remain.

## Tasks

${tasks}

## Branch diffs

${diffs}
