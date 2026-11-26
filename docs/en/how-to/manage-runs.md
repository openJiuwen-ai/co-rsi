# Manage existing runs

Read a baseline or evolution archive with `corsi report --output RUN_DIR`. Inspect the selected version and final Test completion in its README.

Resume evolution with `corsi run --output RUN_DIR --resume --audit-final`. Use the original directory so committed steps can be reused. Give a changed recipe or model a new directory.

Compare two completed runs with `corsi report --output EVOLUTION_DIR --compare BASELINE_DIR`. Check the initial snapshot, Test tasks, scoring protocol and answering model before interpreting score and usage differences.
