"""Tests for qqchem: settings, mem_total in the input, the kind of parallel run, the written job scripts, and those
scripts run by bash with a stub Q-Chem that keeps its scratch as Q-Chem does, as Slurm and PBS run them."""
import importlib.machinery
import importlib.util
import os
import pathlib
import re
import stat
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("qqchem", os.path.join(HERE, "..", "qqchem"))
spec = importlib.util.spec_from_loader("qqchem", loader)
qqchem = importlib.util.module_from_spec(spec)
loader.exec_module(qqchem)

# a qchem that takes Q-Chem's command line and keeps its scratch as Q-Chem does: temporary files in
# $QCSCRATCH/<savename, else qchem<pid>>, deleted at the end without a save name, the key file kept with one, every
# file with -save; the output file written by itself, its own lines printed
STUB_QCHEM = """#!/bin/bash
save=key; np=1; nt=1
while [ $# -gt 0 ]; do
    case "$1" in
        -save) save=all; shift;;
        -mpi) shift;;
        -np) np=$2; shift 2;;
        -nt) nt=$2; shift 2;;
        *) break;;
    esac
done
infile=$1; outfile=$2; savename=$3
[ -d "$QCSCRATCH" ] || { echo "QCSCRATCH '$QCSCRATCH' is no directory" >&2; exit 5; }
[ -f "$infile" ] || { echo "input $infile missing" >&2; exit 3; }
scr=$QCSCRATCH/${savename:-qchem$$}
mkdir -p "$scr"
echo orbitals > "$scr/53.0"
echo integrals > "$scr/131.0"
echo "stub Q-Chem on $infile in $PWD: $np process(es), $nt thread(s), OMP_NUM_THREADS=$OMP_NUM_THREADS" > "$outfile"
echo "scratch $scr, STUB_ENV=$STUB_ENV, STUB_SETUP=$STUB_SETUP" >> "$outfile"
echo "qchem driver: started"
grep -q FAIL "$infile" && { echo "Q-Chem fatal error occurred" >> "$outfile"; exit 1; }
echo "Thank you very much for using Q-Chem." >> "$outfile"
if [ -z "$savename" ]; then rm -rf "$scr"; elif [ "$save" = key ]; then rm -f "$scr/131.0"; fi
"""
INPUT = "$molecule\n0 1\nHe 0 0 0\n$end\n\n$rem\n   method hf\n   basis sto-3g\n$end\n"
SCHEDULERS = ("slurm", "pbs")
NO_CONF = os.path.join(HERE, "no-conf-here")  # a script folder without a qqchem.conf


class Base(type(pathlib.Path())):
    """The test folder, and the scheduler its config names."""

    scheduler = "slurm"


def write(path, text=""):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with open(str(path), "w") as handle:
        handle.write(text)
    return str(path)


def executable(path, text):
    write(path, text)
    os.chmod(str(path), os.stat(str(path)).st_mode | stat.S_IEXEC)
    return str(path)


def read(path):
    with open(str(path)) as handle:
        return handle.read()


def submit(*argv):
    """qqchem as from the command line, without a qqchem.conf beside the script."""
    return qqchem.main([str(arg) for arg in argv], script_dir=NO_CONF)


def flags(*argv):
    """The parsed command line of 'qqchem [flags] x.in'."""
    return qqchem.parse_arguments(list(argv) + ["x.in"])


def qchem_input(base, name, text=INPUT):
    return write(os.path.join(str(base), "run", name + ".in"), text)


@pytest.fixture(params=SCHEDULERS)
def setup(request, tmp_path, monkeypatch):
    """An empty config home, a stub qchem as build 'stub', scratch in the test folder; the scheduler is the
    parameter."""
    qchem = executable(tmp_path / "bin" / "qchem", STUB_QCHEM)
    write(tmp_path / "config" / "qqchem" / "config",
          "[qqchem]\nversion = stub\nscheduler = %s\npartition = batch\npartitions = batch:8:40G\n"
          "mem_per_cpu = 4000\nscratch = %s/scratch/$JOB_ID\n"
          "[build stub]\nqchem = %s\nmodules = qchem/6.3\nmpi_modules = gcc openmpi\nexport STUB_ENV = set\n"
          "label = stub build 1\n" % (request.param, tmp_path, qchem))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    for key in list(os.environ):
        if key.startswith("QQCHEM_") or key in ("CLUSTER_NAME", "SLURM_CLUSTER_NAME", "QCSCRATCH", "QC"):
            monkeypatch.delenv(key)
    base = Base(str(tmp_path))
    base.scheduler = request.param
    return base


def job_id(scheduler):
    return "4242" if scheduler == "slurm" else "4242.server"


def scratch(base, name):
    return os.path.join(str(base), "scratch", job_id(base.scheduler), name)


def script(base, name, folder="run"):
    return os.path.join(str(base), folder, name + (".slurm" if base.scheduler == "slurm" else ".pbs"))


def run_job(script_path, scheduler, extra=None):
    """Run a written job script with bash as the scheduler would: Slurm writes its output to a new --output file, PBS sends it
    nowhere."""
    text = read(script_path)
    extra = dict(extra or {})
    if scheduler == "slurm":
        env = dict(os.environ, SLURM_JOB_ID="4242", **extra)
        log = re.search(r"^#SBATCH --output=(.*)$", text, re.M).group(1)
        log = log.replace("%x", "job").replace("%A", "4242").replace("%a", env.get("SLURM_ARRAY_TASK_ID", "0"))
        os.makedirs(os.path.dirname(log), exist_ok=True)
        out = open(log, "w")
    else:
        env = dict(os.environ, PBS_JOBID="4242.server", **extra)
        out = subprocess.DEVNULL
    return subprocess.call(["bash", script_path], stdout=out, stderr=subprocess.STDOUT, env=env,
                           cwd=os.path.dirname(script_path), timeout=60)


def task(base, number):
    return {"SLURM_ARRAY_TASK_ID" if base.scheduler == "slurm" else "PBS_ARRAYID": str(number)}


# --- settings ---------------------------------------------------------------


def test_host_sections_and_builds_per_host(tmp_path):
    write(tmp_path / "c" / "qqchem.conf",
          "[qqchem]\npartition = long\n[host login*]\npartition = batch\n[host alpha]\npartition = short\n"
          "[build 6.2]\nmodules = qchem/6.2\n[build 6.2 alpha]\nmodules = intel\nexport QC = /q\n")
    folder = str(tmp_path / "c")
    settings, builds, _ = qqchem.load_settings(flags(), folder, environ={}, hostname="login1.example.org")
    assert settings["partition"] == "batch" and builds == {"6.2": {"modules": "qchem/6.2"}}
    settings, builds, _ = qqchem.load_settings(flags(), folder, environ={"CLUSTER_NAME": "alpha"}, hostname="node07")
    assert settings["partition"] == "short" and builds == {"6.2": {"modules": "intel", "export QC": "/q"}}
    build = qqchem.handle_version_settings(dict(settings, version="6.2"), builds)
    assert build.qchem == "qchem" and build.label == "6.2" and build.exports == [("QC", "/q")]
    with pytest.raises(qqchem.SubmissionError, match="Available versions: 6.2"):
        qqchem.handle_version_settings(dict(settings, version="7"), builds)
    with pytest.raises(qqchem.SubmissionError, match="unknown key: env"):
        qqchem.handle_version_settings(dict(settings, version="x"), {"x": {"env": "QC=/q"}})


def test_flags_win_over_the_environment_and_files(setup, monkeypatch):
    monkeypatch.setenv("QQCHEM_CPUS", "2")
    settings, _, _ = qqchem.load_settings(flags(), NO_CONF)
    assert settings["cpus"] == "2" and settings["partition"] == "batch"
    settings, _, _ = qqchem.load_settings(flags("-c", "3", "-x", "n02"), NO_CONF)
    assert settings["cpus"] == "3" and settings["exclude"] == "n02"


def test_walltime_for_pbs():
    """PBS takes HH:MM:SS; the wall time is given as Slurm reads it."""
    for given, walltime in (("30", "0:30:00"), ("48:00:00", "48:00:00"), ("1-12", "36:00:00"), ("2-00:00:00", "48:00:00")):
        assert qqchem.Pbs.walltime(given) == walltime, given
    with pytest.raises(qqchem.SubmissionError):
        qqchem.Pbs.walltime("two days")


def test_the_example_config_holds_only_known_keys():
    settings, builds = qqchem.read_config_file(os.path.join(HERE, "..", "qqchem.conf.example"), ["login2"])
    assert settings and set(settings) <= set(qqchem.DEFAULTS)
    assert sorted(builds) == ["6.3", "dev"] and "export LD_LIBRARY_PATH" in builds["dev"]
    for name in builds:
        qqchem.handle_version_settings(dict(qqchem.DEFAULTS, version=name), builds)


# --- mem_total in the input -------------------------------------------------


def test_process_memory_settings():
    two = "$rem\n   method hf\n   MEM_TOTAL = 4000\n$end\n@@@\n$REM\n   method mp2\n$END\n"
    assert qqchem.process_memory_settings(flags(), two) == ([4000], two)  # without -m the input's own values count
    values, adjusted = qqchem.process_memory_settings(flags("-m", "8000"), two)
    assert values == [8000, 8000]
    assert adjusted == ("$rem\n   method hf\n   MEM_TOTAL = 8000\n$end\n@@@\n"
                        "$REM\n   mem_total 8000\n   method mp2\n$END\n")
    assert qqchem.process_memory_settings(flags("-m", "8G"), two)[0] == [8192, 8192]
    fragments = "$rem_frgm\n   scf_convergence 2\n$end\n$rem\n   method hf\n$end\n"
    assert qqchem.adjust_mem_total_in_input(fragments, 500) == (
        "$rem_frgm\n   scf_convergence 2\n$end\n$rem\n   mem_total 500\n   method hf\n$end\n")
    no_rem = "$molecule\n0 1\nHe 0 0 0\n$end\n"
    assert qqchem.process_memory_settings(flags("-m", "500"), no_rem) == ([], no_rem)


def test_mem_total_is_written_into_the_input_and_checked_against_the_job(setup, capsys):
    path = qchem_input(setup, "water")
    assert submit("-d", "-c", "4", "-m", "12000", path) == 0
    assert "   mem_total 12000\n" in read(path)
    assert "Input file '%s' overwritten: mem_total 12000 MB in every $rem block." % path in capsys.readouterr().err
    assert submit("-d", "-c", "4", "-m", "8G", path) == 0 and "   mem_total 8192\n" in read(path)
    assert submit("-d", "-c", "4", "-m", "20000", path) == 2  # a job of 4 x 4000 MB
    assert "mem_total value (20000 MB) in $rem block 1 exceeds the job's memory (16000 MB)" in capsys.readouterr().err
    assert "   mem_total 8192\n" in read(path)  # a failed check leaves the input as it was
    assert submit("-d", "-c", "4", "-m", "16000", path) == 0  # all of the job's memory
    assert "Warning" not in capsys.readouterr().err
    assert submit("-d", "-p", "2", "-c", "4", "-m", "32000", path) == 0  # 2 processes x 4 threads x 4000 MB
    assert submit("-d", path) == 2  # the input's own mem_total, 32000 MB, in a job of 4000 MB
    bare = qchem_input(setup, "bare", "$molecule\n0 1\nHe 0 0 0\n$end\n")
    assert submit("-d", "-m", "2000", bare) == 0
    assert "No $rem blocks found" in capsys.readouterr().err


def test_without_flags_the_input_stays_as_it_is(setup, capsys):
    path = qchem_input(setup, "water")
    assert submit("-d", path) == 0
    assert read(path) == INPUT and "overwritten" not in capsys.readouterr().err


# --- the kind of parallel run -----------------------------------------------


def test_threads_processes_and_both(setup):
    path = qchem_input(setup, "water")
    slurm = setup.scheduler == "slurm"
    assert submit("-d", "-c", "8", path) == 0
    text = read(script(setup, "water"))
    assert '"$QCHEM" -nt 8 "$INPUT" "$OUTPUT" < /dev/null' in text and "export OMP_NUM_THREADS=8" in text
    assert "module load gcc" not in text
    assert ("--ntasks=1" in text and "--cpus-per-task=8" in text) if slurm else ("nodes=1:ppn=8" in text)
    assert submit("-d", "-p", "4", path) == 0  # -p above 1 means MPI processes, with the build's MPI modules
    text = read(script(setup, "water"))
    assert '"$QCHEM" -mpi -np 4 "$INPUT" "$OUTPUT" < /dev/null' in text
    assert "module load gcc\nmodule load openmpi" in text
    assert ("--ntasks=4" in text and "--cpus-per-task=1" in text) if slurm else ("nodes=1:ppn=4" in text)
    assert submit("-d", "-p", "2", "-c", "4", "-f", path) == 0
    text = read(script(setup, "water"))
    assert '"$QCHEM" -save -mpi -np 2 -nt 4 "$INPUT" "$OUTPUT" "${NAME}_scratch" < /dev/null' in text
    assert submit("-d", path) == 0
    text = read(script(setup, "water"))
    assert '"$QCHEM" "$INPUT" "$OUTPUT" < /dev/null' in text and "_scratch" not in text  # nothing is saved


def test_parallel_type_must_agree_with_the_processes(setup, capsys):
    path = qchem_input(setup, "water")
    assert submit("-d", "-P", "openmpi", path) == 2
    assert "'--parallel' (-p) option must be specified" in capsys.readouterr().err
    assert submit("-d", "-P", "openmp", "-p", "4", path) == 2
    assert "'--parallel-type openmp' runs one process" in capsys.readouterr().err
    assert submit("-d", "-P", "openmpi", "-p", "4", path) == 0
    assert submit("-d", "-P", "openmp", "-c", "4", path) == 0


def test_resources_against_a_node_of_the_partition(setup, capsys):
    path = qchem_input(setup, "water")
    assert submit("-d", "-c", "16", path) == 2
    assert "Partition batch has 8 cores per node, 16 asked." in capsys.readouterr().err
    assert submit("-d", "-c", "16", "-F", path) == 0


# --- a Q-Chem of one's own: a build of the config, or --qcsetup ---------------


def test_qcsetup_sets_qchem_up_in_place_of_a_build(setup, capsys):
    """The job sources the file and takes nothing from a build of the config. -v is not consulted, so the earlier
    'qqchem -v modqchem --qcsetup FILE' still works."""
    path = qchem_input(setup, "water")
    qcsetup = write(setup / "my" / "qcsetup.sh", "export PATH=%s:$PATH\nexport STUB_SETUP=sourced\n" % (setup / "bin"))
    for given in (["--qcsetup", qcsetup], ["-v", "modqchem", "--qcsetup", qcsetup]):
        assert submit("-d", *given, path) == 0
        assert "Using custom qcsetup file: %s; no build of the config is used" % qcsetup in capsys.readouterr().err
        text = read(script(setup, "water"))
        assert "module purge\nsource %s\n" % qcsetup in text and "module load" not in text
        assert "STUB_ENV" not in text and "echo 'Build:     qcsetup.sh'" in text
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert "STUB_SETUP=sourced" in read(os.path.join(os.path.dirname(path), "water.out"))
    assert submit("-d", "--qcsetup", qcsetup, "-p", "2", path) == 0  # the file answers for MPI itself
    assert submit("-d", "--qcsetup", str(setup / "my" / "missing.sh"), path) == 2
    assert "does not exist" in capsys.readouterr().err
    assert submit("-d", "-v", "modqchem", path) == 2  # no name of its own: without --qcsetup, a build like any other
    assert "Q-Chem version 'modqchem' is not a [build modqchem]" in capsys.readouterr().err


def test_a_build_names_its_variables_and_its_setup_file(setup, monkeypatch):
    """What a qcsetup file exports is a [build NAME] section, one 'export' line per variable; a host's own variables
    stand in [build NAME PATTERN]; a build can source a setup file after them."""
    qcsetup = write(setup / "my" / "extra.sh", "export STUB_SETUP=sourced\n")
    config = setup / "config" / "qqchem" / "config"
    write(config, read(config)
          + "[build dev]\nqchem = %s\nmodules = intel/2024.1\nexport QC = /sw/qchem-dev\n"
            "export QCAUX = /sw/qcaux\nexport QCMPI = openmpi\nexport PATH = $PATH:$QC/bin:$QC/bin/perl\n"
            "qcsetup = %s\n[build dev alpha*]\nexport LD_LIBRARY_PATH = \"/sw/gcc/lib64:$LD_LIBRARY_PATH\"\n"
          % (setup / "bin" / "qchem", qcsetup))
    path = qchem_input(setup, "water")
    assert submit("-d", "-v", "dev", path) == 0
    text = read(script(setup, "water"))
    expected = ('module purge\nmodule load intel/2024.1\nexport QC="/sw/qchem-dev"\nexport QCAUX="/sw/qcaux"\n'
                'export QCMPI="openmpi"\nexport PATH="$PATH:$QC/bin:$QC/bin/perl"\nsource %s\n' % qcsetup)
    assert expected in text and "LD_LIBRARY_PATH" not in text
    monkeypatch.setenv("CLUSTER_NAME", "alpha")
    assert submit("-d", "-v", "dev", path) == 0
    text = read(script(setup, "water"))
    assert expected.replace("source", 'export LD_LIBRARY_PATH="/sw/gcc/lib64:$LD_LIBRARY_PATH"\nsource') in text
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert "STUB_SETUP=sourced" in read(os.path.join(os.path.dirname(path), "water.out"))
    assert "QC=/sw/qchem-dev" in read(os.path.join(os.path.dirname(path), "water.err"))


# --- the written scripts ----------------------------------------------------


def test_slurm_lines(setup, monkeypatch):
    monkeypatch.setenv("QQCHEM_SCHEDULER", "slurm")
    path = qchem_input(setup, "water")
    assert submit("-d", "-c", "4", "-M", "2G", "-t", "1-12", "-x", "n02", "-N", "n03", "-n", "job", path) == 0
    run = os.path.dirname(path)
    text = read(os.path.join(run, "job.slurm"))
    for line in ("#SBATCH --job-name=job", "#SBATCH --output=%s/water.err" % run, "#SBATCH --error=%s/water.err" % run,
                 "#SBATCH --partition=batch", "#SBATCH --nodes=1", "#SBATCH --ntasks=1", "#SBATCH --cpus-per-task=4",
                 "#SBATCH --mem-per-cpu=2048", "#SBATCH --time=1-12", "#SBATCH --nodelist=n03",
                 "#SBATCH --exclude=n02", "JOB_ID=$SLURM_JOB_ID", "module purge", "module load qchem/6.3",
                 'export STUB_ENV="set"'):
        assert line in text, line
    assert subprocess.call(["bash", "-n", os.path.join(run, "job.slurm")]) == 0


def test_pbs_lines(setup, monkeypatch):
    monkeypatch.setenv("QQCHEM_SCHEDULER", "pbs")
    path = qchem_input(setup, "water")
    assert submit("-d", "-p", "2", "-c", "4", "-M", "2G", "-t", "2-00:00:00", path) == 0
    run = os.path.dirname(path)
    text = read(os.path.join(run, "water.pbs"))
    for line in ("#PBS -N water", "#PBS -q batch", "#PBS -l nodes=1:ppn=8", "#PBS -l pmem=8192mb",
                 "#PBS -l walltime=48:00:00", "exec > %s/water.err 2>&1" % run, "JOB_ID=$PBS_JOBID"):
        assert line in text, line
    assert subprocess.call(["bash", "-n", os.path.join(run, "water.pbs")]) == 0
    assert submit("-d", "-x", "n01", path) == 2  # PBS cannot exclude nodes


def test_the_job_script_is_plain(setup):
    """Line by line, without a function: Q-Chem runs in the foreground and keeps its scratch itself."""
    path = qchem_input(setup, "water")
    assert submit("-d", "--save", path) == 0
    text = read(script(setup, "water"))
    assert not re.findall(r"^\w+\(\) \{", text, re.M) and "trap" not in text
    assert "QCHEM=$(command -v %s)" % (setup / "bin" / "qchem") in text
    assert 'export QCSCRATCH="%s/scratch/$JOB_ID/$NAME"' % setup in text


def test_flags_of_the_earlier_qqchem_are_all_taken(setup):
    path = qchem_input(setup, "water")
    qcsetup = write(setup / "my" / "qcsetup.sh", "")
    assert submit(path, "--cpus", "2", "--parallel", "2", "--memory", "4000", "--mem-per-cpu", "4000", "--time",
                  "1:00:00", "--partition", "batch", "--name", "old", "--output", "old.out", "--error", "old.err",
                  "--scratch", str(setup / "s"), "--dryrun", "--save-scratch", "--node", "n1", "--force", "--version",
                  "stub", "--qcsetup", qcsetup, "--parallel-type", "openmpi", "--save", "--save-all",
                  "--save-slurm") == 0
    text = read(script(setup, "old"))
    assert "OUTPUT=old.out" in text and '"$OUTPUT" "${NAME}_scratch" < /dev/null' in text
    assert "rmdir" not in text  # --save-scratch: no line that removes the scratch directory


# --- jobs run by bash -------------------------------------------------------


def test_qchem_runs_from_the_input_folder_with_the_job_scratch_as_qcscratch(setup):
    path = qchem_input(setup, "water")
    run = os.path.dirname(path)
    assert submit("-d", "-c", "2", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    out, err = read(os.path.join(run, "water.out")), read(os.path.join(run, "water.err"))
    assert "stub Q-Chem on water.in in %s: 1 process(es), 2 thread(s), OMP_NUM_THREADS=2" % run in out
    assert "scratch %s/qchem" % scratch(setup, "water") in out and "STUB_ENV=set" in out
    assert "Thank you very much for using Q-Chem." in out
    scheduler = "Slurm" if setup.scheduler == "slurm" else "PBS"
    for text in ("=== qqchem %s: %s job %s on " % (qqchem.VERSION, scheduler, job_id(setup.scheduler)),
                 "Directory: %s\n" % run, "Scratch:   %s\n" % scratch(setup, "water"),
                 "Resources: partition batch, processes 1, CPUs per process 2, memory per CPU 4000 MB, "
                 "wall time default\n",
                 "Build:     stub (stub build 1)\n", "Program:   %s, sha256 " % (setup / "bin" / "qchem"),
                 "qchem driver: started", "exit code 0"):
        assert text in err, text
    assert re.search(r"^Program:   \S+, sha256 [0-9a-f]{64}, QC=", err, re.M)
    if os.access("/usr/bin/time", os.X_OK):
        assert re.search(r"Memory:    peak \d+ MB", err)
    assert "Copied back" not in err and set(os.listdir(run)) == {"water.in", "water.out", "water.err",
                                                               os.path.basename(script(setup, "water"))}
    assert not os.path.exists(os.path.dirname(scratch(setup, "water")))  # exit code 0: the job's scratch removed


def test_save_brings_back_the_key_files_and_save_all_every_file(setup):
    path = qchem_input(setup, "water")
    run = os.path.dirname(path)
    assert submit("-d", "--save", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert os.listdir(os.path.join(run, "water_scratch")) == ["53.0"]
    assert "Copied back: water_scratch" in read(os.path.join(run, "water.err"))
    assert not os.path.exists(scratch(setup, "water"))
    assert submit("-d", "-f", path) == 0
    assert "attempt" not in read(script(setup, "water")) and "RECORD" not in read(script(setup, "water"))
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert sorted(os.listdir(os.path.join(run, "water_scratch"))) == ["131.0", "53.0"]
    assert not [name for name in os.listdir(run) if name.startswith("attempt-")]  # a rerun replaces the earlier run
    assert read(os.path.join(run, "water.err")).count("=== qqchem") == 1


def test_keep_attempts_moves_the_earlier_run_into_a_folder_of_its_own(setup):
    """The earlier run is known by its output file; what goes are its output, its record and the saved files that
    record lists as copied back."""
    path = qchem_input(setup, "water")
    run = os.path.dirname(path)
    write(os.path.join(run, "water_freq.in"), INPUT)  # a neighbour: not a file of the earlier run
    assert submit("-d", "-a", "--save", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert not [name for name in os.listdir(run) if name.startswith("attempt-")]  # a first run: nothing to keep
    assert not os.path.exists(os.path.join(run, "water.err.new"))
    first = read(os.path.join(run, "water.err"))
    assert submit("-d", "-a", "-f", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    aside = [os.path.join(run, name) for name in os.listdir(run) if name.startswith("attempt-water-")]
    assert len(aside) == 1 and sorted(os.listdir(aside[0])) == ["water.err", "water.out", "water_scratch"]
    assert read(os.path.join(aside[0], "water.err")) == first
    assert os.listdir(os.path.join(aside[0], "water_scratch")) == ["53.0"]
    assert sorted(os.listdir(os.path.join(run, "water_scratch"))) == ["131.0", "53.0"]
    assert read(os.path.join(run, "water.err")).count("=== qqchem") == 1  # a record of this run alone
    assert "Thank you" in read(os.path.join(run, "water.out")) and os.path.exists(os.path.join(run, "water_freq.in"))


def test_keep_attempts_in_an_array_keeps_each_input_apart(setup):
    paths = [qchem_input(setup, name) for name in ("a", "b")]
    run = os.path.dirname(paths[0])
    listing = write(os.path.join(run, "inputs.txt"), "a.in\nb.in\n")
    assert submit("-d", "-a", "--list", listing, "--batch", "2") == 0
    for _ in range(2):
        assert run_job(script(setup, "inputs"), setup.scheduler, task(setup, 0)) == 0
    aside = sorted(name for name in os.listdir(run) if name.startswith("attempt-"))
    assert len(aside) == 2 and aside[0].startswith("attempt-a-") and aside[1].startswith("attempt-b-")
    assert sorted(os.listdir(os.path.join(run, aside[0]))) == ["a.err", "a.out"]
    assert read(os.path.join(run, "a.err")).count("=== qqchem") == 1 and not os.path.exists(os.path.join(run, "a.err.new"))


def test_save_scratch_keeps_the_scratch_directory(setup):
    path = qchem_input(setup, "water")
    assert submit("-d", "--save", "--save-scratch", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert os.path.isfile(os.path.join(scratch(setup, "water"), "water_scratch", "53.0"))


def test_failure_keeps_the_scratch(setup):
    path = qchem_input(setup, "bad", INPUT + "$comment\nFAIL\n$end\n")
    assert submit("-d", path) == 0
    assert run_job(script(setup, "bad"), setup.scheduler) == 1
    err = read(os.path.join(os.path.dirname(path), "bad.err"))
    assert "exit code 1" in err and "Scratch directory kept: " in err
    assert "Q-Chem fatal error occurred" in read(os.path.join(os.path.dirname(path), "bad.out"))
    left = os.listdir(scratch(setup, "bad"))
    assert any(name.startswith("qchem") for name in left)  # what Q-Chem left behind, for a look


def test_a_scratch_directory_that_is_there_already_is_not_used(setup):
    """Also with -s: the job computes in a directory of its own making and removes no other."""
    mine = write(setup / "myscratch" / "water" / "mine.txt", "not the job's\n")
    path = qchem_input(setup, "water")
    assert submit("-d", "-s", setup / "myscratch", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 1
    err = read(os.path.join(os.path.dirname(path), "water.err"))
    assert "Error: Failed to create scratch directory %s\n" % (setup / "myscratch" / "water") in err
    assert read(mine) == "not the job's\n" and os.listdir(str(setup / "myscratch")) == ["water"]


def test_without_gnu_time_the_job_still_runs(setup, monkeypatch):
    monkeypatch.setenv("QQCHEM_TIME_COMMAND", "")
    path = qchem_input(setup, "water")
    assert submit("-d", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 0
    assert "Memory:" not in read(os.path.join(os.path.dirname(path), "water.err"))


def test_a_qchem_that_is_not_there_is_named(setup, monkeypatch):
    write(setup / "config" / "qqchem" / "config", "[build gone]\nqchem = /nonexistent/qchem\n")
    monkeypatch.setenv("QQCHEM_SCHEDULER", setup.scheduler)
    monkeypatch.setenv("QQCHEM_SCRATCH", str(setup / "scratch" / "$JOB_ID"))
    path = qchem_input(setup, "water")
    assert submit("-d", "-v", "gone", path) == 0
    assert run_job(script(setup, "water"), setup.scheduler) == 1
    assert "Error: Q-Chem not found: /nonexistent/qchem" in read(os.path.join(os.path.dirname(path), "water.err"))
    assert not os.path.exists(scratch(setup, "water"))  # stopped before anything was made


def test_array_task_runs_its_batch_of_inputs(setup):
    paths = [qchem_input(setup, name) for name in ("a", "b", "c")]
    run = os.path.dirname(paths[0])
    listing = write(os.path.join(run, "inputs.txt"), "a.in\nb.in\nc.in\n")
    assert submit("-d", "--list", listing, "--batch", "2", "--throttle", "1", "-c", "2", "--save") == 0
    text = read(script(setup, "inputs"))
    assert ("#SBATCH --array=0-1%1" in text) if setup.scheduler == "slurm" else ("#PBS -t 0-1%1" in text)
    assert subprocess.call(["bash", "-n", script(setup, "inputs")]) == 0
    assert run_job(script(setup, "inputs"), setup.scheduler, task(setup, 0)) == 0
    for name in ("a", "b"):
        assert "Thank you" in read(os.path.join(run, name + ".out"))
        assert os.listdir(os.path.join(run, name + "_scratch")) == ["53.0"]
        assert "=== qqchem" in read(os.path.join(run, name + ".err"))
    assert not os.path.exists(os.path.join(run, "c.out"))
    logs = os.listdir(os.path.join(run, "inputs-logs"))
    assert len(logs) == 1 and "b: exit code 0" in read(os.path.join(run, "inputs-logs", logs[0]))


def test_array_failure_does_not_stop_the_batch(setup):
    qchem_input(setup, "a", INPUT + "$comment\nFAIL\n$end\n")
    qchem_input(setup, "b")
    run = os.path.join(str(setup), "run")
    listing = write(os.path.join(run, "inputs.txt"), "a.in\nb.in\n")
    assert submit("-d", "--list", listing, "--batch", "2") == 0
    assert run_job(script(setup, "inputs"), setup.scheduler, task(setup, 0)) == 1
    logs = os.listdir(os.path.join(run, "inputs-logs"))
    log = read(os.path.join(run, "inputs-logs", logs[0]))
    assert "a: exit code 1" in log and "b: exit code 0" in log
    assert "Thank you" in read(os.path.join(run, "b.out"))


# --- submitting -------------------------------------------------------------


def test_submit_removes_the_script_unless_kept(setup, monkeypatch, capsys):
    if setup.scheduler == "slurm":
        monkeypatch.setenv("QQCHEM_SBATCH", executable(setup / "sbatch", "#!/bin/bash\necho Submitted batch job 777\n"))
    else:
        monkeypatch.setenv("QQCHEM_QSUB", executable(setup / "qsub", "#!/bin/bash\necho 777.server\n"))
    path = qchem_input(setup, "water")
    assert submit(path) == 0 and not os.path.exists(script(setup, "water"))
    assert "Submitted job 777" in capsys.readouterr().out
    assert submit("-k", path) == 0 and os.path.exists(script(setup, "water"))
    assert submit("--save-slurm", path) == 0 and submit("--save-pbs", path) == 0


def test_errors_exit_2(setup, capsys):
    assert submit("-d", str(setup / "nothing.in")) == 2
    assert "does not exist" in capsys.readouterr().err
    path = qchem_input(setup, "water")
    assert submit("-d", "-v", "missing", path) == 2
    assert "Q-Chem version 'missing' is not a [build missing]" in capsys.readouterr().err


def test_flags_that_do_not_fit_the_inputs_are_refused(setup, capsys):
    path, other = qchem_input(setup, "water"), qchem_input(setup, "other")
    for argv in (["-d"], ["-d", "-o", "x.out", path, other], ["-d", "-n", "both", path, other]):
        with pytest.raises(SystemExit) as stop:
            submit(*argv)
        assert stop.value.code == 2, argv
    assert "--name names one job" in capsys.readouterr().err
