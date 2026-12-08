# Optional WorkSwarm integration

The standalone [browser interface](run-in-browser.md) is the default entry. Existing WorkSwarm users can install the adapter from the repository root:

```sh
uv run python plugins/rsi-lab/deploy.py
```

The deployment command assembles shared sources into a complete plugin. It defaults to `~/.jiuwenswarm/application_plugins/rsi-lab`; use `--destination` for another instance and `--upgrade` to update an existing installation. Do not install by copying the source directory.

Restart WorkSwarm, open **CO-RSI** in the sidebar and connect the absolute platform checkout path, or configure `platform_root` in the installed plugin. See [plugin installation](../../../plugins/rsi-lab/README.md#安装和连接).

Only one service should manage a workspace. Stop a standalone Web service before connecting the plugin to that directory; stop the old Gateway before switching back.

Template selection, model configuration, experiment control and reports use the [same interface](run-in-browser.md#launch-a-baseline-and-evolution). The plugin assistant uses WorkSwarm native sessions; the standalone assistant uses an independent service. Session histories are not converted between the two providers.

## Read the result

Open both records from the runs page. Check that final Test completed, inspect the selected version, then read Hard and F1 alongside completed task count. Open the attempt to see the candidate change and Validation decision.

![Experiment results](../images/workswarm/workswarm-result.png)

## Resume an interrupted run

Open the original entry under **Experiment records**. If you stopped the run yourself, wait for its status to change from **Stopping** to **Stopped**. When **Resume** appears on the details page, select it to continue with the saved configuration. Co-RSI reuses committed stage results. If recovery is unavailable, check the reason on the details page. To change the template, method, task counts, or budget, start a new experiment under a different name. [Execution and recovery](../explanation/execution-and-recovery.md)
