# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Ordered mutation tasks and lightweight evidence checks for learning lanes."""
import math
from pathlib import Path
import shlex

from league import digest, read


LEARNING = {'distillation': 'distill', 'self-play': 'self-play'}


def instructions(lane, jobdir, trainer):
    jobdir=Path(jobdir)
    first=("Read and checkpoint the current policy, then check this lane's prior completed training/probe evidence. "
           "If none exists, immediately execute the training cycle below; the first new product should be its trained export. " if lane in LEARNING else
           "Read the current policy, then publish a complete runnable first improvement early, before extensive redesign or parameter sweeps. ")
    common=("MANDATORY ORDER: "+first+"Keep numbered intermediate .mjs versions in your job directory. "
            "After each useful change, replace product policy.mjs with complete code; do not wait for a final answer. "
            "You may later restore your best tested version. The deadline collects the last complete product.\n"
            "Command compatibility: bash tools now default to real Bash; brace expansion and builtin time work. "
            "Use /opt/corsi-env/bin/python for CPU PyTorch (login shells may change PATH). "
            "For portable commands use explicit mkdir paths, and Python time.perf_counter for timing.\n")
    if lane not in LEARNING:return common
    train=jobdir/'required-train-1';probe=jobdir/'required-probe-1'
    command=["/opt/corsi-env/bin/python",str(trainer),LEARNING[lane],"--policy","policy.mjs",
             "--engine","/game/engine.js","--output",str(train),"--episodes","2"]
    if lane=='distillation':command.extend(["--teacher","policy.mjs","--epochs","3"])
    probe_command=["/opt/corsi-env/bin/python",str(trainer),"probe","--policy",str(train/'policy.mjs'),
                   "--engine","/game/engine.js","--output",str(probe),"--episodes","2"]
    return common+("LEARNING MUST COME FIRST, BEFORE FREE OPTIMIZATION. If no earlier verified cycle exists in this lane, run the supplied trainer and "
        "probe its exported policy before building a better teacher, rewriting a trainer, tuning search, or sweeping rules. "
        "For this minimal first cycle the current policy is sufficient as teacher/opponent; improve quality afterwards.\n"
        +shlex.join(command)+"\n"+shlex.join(probe_command)+"\n"
        "Inspect both report.json files, nonempty losses, model.pt and the exported policy. Record their paths. "
        "If the export runs, save it as an intermediate version and copy it to product policy.mjs; if it is worse, "
        "you may later restore the better policy. Training is still mandatory. After this cycle, freely redesign "
        "teacher, features, network, learning algorithm or policy. An unchanged rule search is not self-play training. "
        "A hand-written evaluator is not trained distillation. If a job fails, fix the error and retry with "
        "required-train-2 / required-probe-2 (and so on). Do not reuse a failed output directory. "
        "Delivery requires a completed real training report with losses and checkpoint, plus a completed "
        "probe whose policy_sha256 matches that training export. Custom training modes and report directories are allowed. "
        "A previously verified cycle in this lane remains valid in later rounds; do not repeat it solely for acceptance. "
        "For custom filenames, learning-evidence.json may name training_report, checkpoint, policy and probe_report "
        "relative to that evidence file. Reports alone do not change promotion scores.\n")


def learning_evidence(lane, jobdir, prior_jobdirs=()):
    if lane not in LEARNING:return {'required':False,'passed':True}
    root=Path(jobdir)
    roots=[root]
    if root.name==lane and root.parent.name.isdigit():
        roots.extend(p/lane for p in sorted(root.parent.parent.iterdir(),reverse=True)
                     if p.is_dir() and p.name.isdigit() and int(p.name)<int(root.parent.name)
                     and (p/lane).is_dir())
    roots.extend(Path(p) for p in prior_jobdirs if Path(p).is_dir() and Path(p) not in roots)
    for directory in roots:
        result=_directory_evidence(lane,directory)
        if result:
            return dict(required=True,passed=True,scope='current_round' if directory==root else 'prior_learning_cycle',**result)
    return {'required':True,'passed':False,'reason':'Missing completed training, checkpoint, export and matching probe; custom reports may use learning-evidence.json'}


def _directory_evidence(lane, root):
    reports=[]
    for path in root.rglob('report.json'):
        try:
            value=read(path)
            if isinstance(value,dict):reports.append((path,value))
        except (OSError,ValueError):continue
    probes=[(p,v) for p,v in reports if v.get('mode')=='probe']
    candidates=[(p,v,{}) for p,v in reports if v.get('mode')!='probe']
    # A sidecar names arbitrary report filenames without forcing a trainer.
    for manifest in root.rglob('learning-evidence.json'):
        try:
            info=read(manifest)
            def resolve(key):
                target=(manifest.parent/info[key]).resolve()
                if not target.is_relative_to(root.resolve()):raise ValueError('Evidence path outside lane directory')
                return target
            path=resolve('training_report');probe=resolve('probe_report')
            candidates.append((path,read(path),{'checkpoint':resolve('checkpoint'),'policy':resolve('policy'),
                                               'probes':[(probe,read(probe))]}))
        except (OSError,ValueError,KeyError,TypeError):continue
    # Prefer actual custom pipelines over a minimal bootstrap when both exist.
    candidates.sort(key=lambda item:item[0].parent.name.startswith('required-'))
    for path,report,options in candidates:
        try:
            losses=report.get('losses') or report.get('loss_history') or []
            if not losses:
                losses=[report[k] for k in ('train_loss','final_loss','train_mse','loss') if k in report]
            examples=report.get('examples') or report.get('dataset_examples') or report.get('num_samples')
            checkpoint=options.get('checkpoint',path.parent/'model.pt')
            policy=options.get('policy',path.parent/'policy.mjs')
            if (report.get('complete') is not True or not losses
                    or not isinstance(losses,list)
                    or not all(type(x) in (int,float) and math.isfinite(x) for x in losses)
                    or not checkpoint.is_file() or checkpoint.stat().st_size==0):continue
            if lane=='distillation' and not (type(examples) is int and examples>0):continue
            if lane=='self-play' and not (report.get('episodes') or examples):continue
            version=digest(policy.read_bytes())
            for probe,result in options.get('probes',probes):
                if ((result.get('mode')=='probe' or options.get('probes')) and result.get('complete') is True
                        and (result.get('episodes') or result.get('matches') or result.get('results'))
                        and result.get('policy_sha256')==version):
                    return {'training':str(path),'probe':str(probe),'checkpoint':str(checkpoint),'export_sha256':version}
        except (ValueError,OSError,AttributeError,TypeError):continue
    return None
