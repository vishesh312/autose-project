${preamble}

You are planning the work for the ${k} tasks below. Read the code as needed, but do not change any files.

Several developers can work at the same time, each on their own git branch; the branches are merged at the end. Decide how many branches to use (from 1 to ${k}) and which tasks go on each. Tasks on the same branch are done one after another by one developer. Parallel branches finish sooner, but branches that change the same code are harder to merge, so tasks that change the same code usually belong on the same branch.

End with only this JSON, one list per branch (task ids: ${ids}):

```json
{"groups": [["f1", "f3"], ["f2"]]}
```

${tasks}
