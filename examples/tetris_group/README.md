# Six-direction Tetris group optimization

`recipe.yaml` binds the generic group method to the task-owned Tetris evaluator,
six direction files, and the original parent policies. Rank is minimized first;
survival ticks are maximized when ranks tie. Failed or rejected proposals retain
their role's parent version.

The plugin uses the existing training runtime with the standard RSI Lab Python
entry point. Build the local wrapper before starting through RSI Lab:

```powershell
docker build --network none -f examples/tetris_group/plugin-runtime.Dockerfile -t corsi-tetris-group:local examples/tetris_group
```

The base image `corsi-tetris-continuous:local` must already contain the Jiuwen
Process CLI backend under `/opt/corsi-backends/jiuwenswarm`, Node.js and PyTorch.
The wrapper adds no credentials or application source. RSI Lab mounts the selected
checkout read-only and supplies credentials through its existing environment flow.

Select the registered Tetris task and generic group method in RSI Lab. Set the
round count and total wall-clock limit for the intended run; model and credential
values come from the platform's local environment file. The default six-hour
wall-clock limit allows five rounds with the existing per-role deadlines.
