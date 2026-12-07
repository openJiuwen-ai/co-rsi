# Run in workswarm

Start a SearchQA experiment using the [README quick start](../../../README.md#quick-start). This guide covers evaluation, evolution and result comparison.

Open Co-RSI in WorkSwarm and connect the source checkout. Save the answering model settings. Select SearchQA, Harness and LiteAgent. Run a baseline with zero attempts, then an evolution with one attempt and the same task splits. Compare the completed Test scores and inspect the selected version.

## Prepare the runtime

From the connected checkout, build the SearchQA framework image before launching the template.

```sh
docker buildx build --platform linux/amd64 --target framework --build-arg CORSI_EXTRA=qa -f containers/agents/Dockerfile -t corsi-corsi:latest --load .
```

## Launch the pair

Use the same SearchQA split sizes and answering model for both runs. Give the baseline and evolution separate names. Select the task template, keep its method settings, and change the attempt count from zero to one for the second run. A zero-attempt run evaluates the initial harness on Test.

![SearchQA template selection](../images/workswarm/workswarm-template.png)

## Read the result

Open both records from the runs page. Check that final Test completed, inspect the selected version, then read Hard and F1 alongside completed task count. Open the attempt to see the candidate change and Validation decision.

![Experiment results](../images/workswarm/workswarm-result.png)
