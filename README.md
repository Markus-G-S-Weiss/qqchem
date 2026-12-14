# qqchem

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![GitHub top language](https://img.shields.io/github/languages/top/Markus-G-S-Weiss/qqchem.svg)]()

*Created by Markus G. S. Weiss on 2024-10-24.*
*Last updated: 2026-12-04*

A Python tool for submitting Q-Chem quantum chemistry calculations to Slurm or PBS (Torque), with the cluster's
settings in a config file.

## Features

- OpenMP threads (`-c`), MPI processes (`-p`) or both, resolved to Q-Chem's `-nt` and `-mpi -np`
- `mem_total` from `-m`, set in every `$rem` block, and a check of it against the job's memory
- Flexible resource allocation (processes, CPUs per process, memory per CPU), checked against a node of the partition
- Settings per cluster and Q-Chem builds in a config file; Slurm or PBS (Torque), chosen per machine
- Q-Chem's own scratch handling: each job gets a scratch directory of its own as `QCSCRATCH` and removes it after
  the run; `--save` and `-f` bring Q-Chem's saved files back as `<name>_scratch/`
- `<name>.out` with Q-Chem's output, `<name>.err` with the job's record: host, scratch, resources, build, program
  and its SHA-256, times, exit code, peak memory
- A plain job script, written line by line
- A new run of an input replaces the files of the earlier one; with `--keep-attempts` the earlier run goes into
  `attempt-<name>-<date>/` first
- Job arrays over a list of inputs, several inputs per task, throttling
- A Q-Chem of your own as one more build in your config, or through a qcsetup file
- Dry-run capability; Python 3.6 or newer, no dependencies

## Installation

```bash
git clone https://github.com/Markus-G-S-Weiss/qqchem.git
chmod +x qqchem/qqchem
```

### Configuration

The settings and their defaults are the tables at the top of the script. A config file sets them per machine, and
a Q-Chem build per `[build NAME]` section. `qqchem.conf.example` describes every key:

```bash
cp qqchem/qqchem.conf.example qqchem/qqchem.conf                                     # for everyone using this copy
mkdir -p ~/.config/qqchem && cp qqchem/qqchem.conf.example ~/.config/qqchem/config   # or for yourself
```

```ini
[qqchem]
version = 6.3

[host login*]
partition = batch
partitions = batch:64:256G
mem_per_cpu = 4000
walltime = 2-00:00:00
scratch = /scratch/$USER/qqchem-$JOB_ID

[build 6.3]
modules = qchem/6.3
mpi_modules = gcc/13.2.0 openmpi/5.0.3
label = Q-Chem 6.3

[build 6.2 login2*]
modules = intel/2024.1
export QC = /path/to/qchem
export QCAUX = /path/to/qcaux
export QCRSH = ssh
export QCMPI = openmpi
export PATH = $PATH:$QC/bin:$QC/bin/perl
mpi_modules = intel-mpi/2021.12
```

For each machine, set:
- **Scheduler**: `slurm` or `pbs`
- **Partition and limits**: the default partition (PBS: queue), wall time and memory per CPU; `partitions` lists
  `NAME:CORES` or `NAME:CORES:MEMORY` of a node, and a request above it is refused
- **Scratch**: where Q-Chem keeps its temporary files; `$USER` and `$JOB_ID` are the job's
- **Builds**: the modules that bring Q-Chem, or its environment variables, one `export NAME = VALUE` line each, or
  a setup file the job sources (`qcsetup`); the modules of a run with MPI processes (`mpi_modules`); a label for the record

A `[host PATTERN]` section applies on the machines whose name matches the glob: the host name, `$CLUSTER_NAME`, or
inside a Slurm job the cluster's name. `[build NAME PATTERN]` is a build, or what differs in it, on those machines,
so one file can serve several clusters.

A flag wins over `QQCHEM_<KEY>` in the environment, which wins over `~/.config/qqchem/config`, which wins over
`qqchem.conf` beside the script. `qqchem --show-config` prints what a run would use.

### A Q-Chem of your own

A Q-Chem you built yourself is one more build, in your own `~/.config/qqchem/config`. What a setup file would
export stands there one variable per line; what only one cluster needs goes into a section for it:

```ini
[build dev]
modules = intel/2024.1
export QC = /path/to/qchem-dev
export QCAUX = /path/to/qcaux
export QCRSH = ssh
export QCMPI = openmpi
export PATH = $PATH:$QC/bin:$QC/bin/perl

[build dev login2*]
export LD_LIBRARY_PATH = /path/to/gcc/lib64:$LD_LIBRARY_PATH
```

`qqchem -v dev calculation.in` then runs it. The job sets `QCSCRATCH` itself, so the section leaves it out.

For a single run without a config entry, `--qcsetup FILE` names a setup file instead: the job sources it and takes
nothing from a build of the config, so the file loads its own modules and sets `QC` and `PATH`.

### Setting up for a group

Clone the repository into the group's folder and write the group's `qqchem.conf` beside the script. Git ignores
that file, so an update is `git pull` and leaves it alone. To keep the file under version control, hold it in a
repository of the group's own and link it beside the script.

## Usage

```
qqchem [options] input_file [input_file ...]
qqchem [options] --list FILE
```

Each input is its own job; `--list` runs the inputs of a file as one job array.

### Options

- `-c, --cpus NUM`: CPUs per process: Q-Chem's OpenMP threads (default: 1)
- `-p, --parallel NUM`: Number of MPI processes (default: 1)
- `-P, --parallel-type TYPE`: `openmp` or `openmpi`; it must agree with `-p` (default: `openmpi` with `-p` above 1,
  else `openmp`)
- `-m, --memory MEM`: Set `mem_total` in every `$rem` block of the input, in MB, or e.g. `32G`
- `-M, --mem-per-cpu MEM`: Memory per CPU, in MB or e.g. `4G`
- `-t, --time TIME`: Wall time in Slurm format: `30` (minutes), `12:00:00`, `2-00:00:00`
- `-q, --partition PART`: Partition, or PBS queue
- `-v, --version VER`: Q-Chem build from the config
- `-d, --dryrun`: Create the job script without submitting it
- `--save-scratch`: Preserve the scratch directory

**Many Inputs**
- `--list FILE`: Inputs, one per line, as one job array; writes `FILE.slurm` (or `.pbs`), `FILE.tasks` and
  `FILE-logs/`
- `--batch NUM`: Inputs per array task, run one after another (default: 1)
- `--throttle NUM`: Array tasks running at once

**Less Common Options**
- `-n, --name NAME`: Custom job name
- `-o, --output FILE`: Custom output file
- `-e, --error FILE`: Custom file for the job's record
- `-s, --scratch DIR`: Custom scratch directory; each input gets `DIR/<name>`
- `-N, --node NODE`: Specific compute node
- `-x, --exclude NODES`: Exclude nodes (comma-separated, Slurm), added to the config's
- `-F, --force`: Proceed despite mismatches
- `--qcsetup FILE`: A setup file that sets Q-Chem up; the job sources it and uses no build of the config
- `--save`: Save Q-Chem's essential scratch files; they come back as `<name>_scratch/`
- `-f, --save-all`: Save all of Q-Chem's scratch files (`qchem -save`); they come back as `<name>_scratch/`
- `-k, --save-script`: Keep the job script (also `--save-slurm`, `--save-pbs`)
- `-a, --keep-attempts`: Keep an earlier run of the input, known by its output file: its output, its record and
  its saved files go into `attempt-<name>-<date>/` when the new run starts. Without it the new run replaces them.
- `--show-config`: Print the settings in force and the files read

### Memory and parallel settings

| Flag | Meaning | Scheduler | Q-Chem |
| --- | --- | --- | --- |
| `-p N` | MPI processes | tasks | `qchem -mpi -np N`, when N is above 1 |
| `-c N` | CPUs per process | CPUs per task | `qchem -nt N`, `OMP_NUM_THREADS` |
| `-M MEM` | memory per CPU the job holds | memory per CPU | |
| `-m MEM` | memory Q-Chem may use | | `mem_total`, written into the input |

A flag changes the input file in place and says so. Without `-m` the input's own `mem_total` is read. It must fit
into the job's memory, tasks × CPUs per task × memory per CPU.

### Scratch

Q-Chem runs from the input's folder and writes its output file there itself. Its temporary files go to
`$QCSCRATCH`, which the job sets to a directory of its own, `<scratch>/<name>`. Without a save name Q-Chem deletes
them at its end. With `--save` it keeps the few files a later job can read, with `-f` all of them, and the job
copies them back as `<name>_scratch/`. The job removes its scratch directory after exit code 0. After a failure, at
the time limit or with `--save-scratch` the directory stays, and the record says where.

### Examples

```bash
# Basic submission
qqchem calculation.in

# OpenMP with 8 threads
qqchem calculation.in -c 8

# 4 MPI processes with 2 threads each
qqchem calculation.in -p 4 -c 2

# Custom memory allocation
qqchem calculation.in -c 8 --memory 16000 --mem-per-cpu 4000

# Test script generation without submitting
qqchem calculation.in --dryrun

# High-memory calculation with scratch preservation
qqchem calculation.in -c 16 --memory 60000 --mem-per-cpu 4000 --save-scratch

# A Q-Chem of your own: a build of your config, or a setup file
qqchem calculation.in --version dev
qqchem calculation.in --qcsetup /path/to/qcsetup.sh

# One array over a list of inputs, 10 tasks at once
qqchem --list inputs.txt -c 8 --throttle 10
```

**Note:** Total CPUs = Tasks × CPUs per Task

### Output

```
calculation.out         Q-Chem's output
calculation.err         the job's record and the scheduler's messages
calculation_scratch/    Q-Chem's saved files, with --save or -f
attempt-calculation-<date>/   the earlier run of the input, with --keep-attempts
```

## Tests

```bash
python -m pytest -q tests
```

The tests run the written job scripts with bash against a stub Q-Chem that keeps its scratch as Q-Chem does, as
Slurm and PBS run them.

## License

qqchem is released under the GNU General Public License v3.0. See the [LICENSE](LICENSE) file for details.

## Authors

- **Markus G. S. Weiss**

  Primary developer and maintainer of qqchem.

This project aims to simplify quantum chemistry workflow on HPC clusters and is continually improved with feedback from the computational chemistry community.

## Contact

For issues, suggestions, or contributions, please contact Markus G. S. Weiss or create issues or pull requests on the GitHub repository.
