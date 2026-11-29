${preamble}

You are the lead for the ${k} tasks below. Plan the work; do not change any files (read the code as needed).

Several developers will implement the tasks at the same time, each on their own git branch, and an agent will merge the branches at the end. Decide:
1. The branches: how many (1 to ${k}) and which tasks go on each.
2. The contracts: anything the branches must agree on so their work fits together, for example new names, function signatures, where shared code goes, and who changes which part of a file that several tasks touch.
3. For each branch, short instructions: what to change and where.

End with only this JSON (task ids: ${ids}):

```json
{"contracts": "...",
 "branches": [{"tasks": ["f1"], "instructions": "..."}, {"tasks": ["f2"], "instructions": "..."}]}
```

${tasks}
