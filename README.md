# qqchem

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![GitHub top language](https://img.shields.io/github/languages/top/Markus-G-S-Weiss/qqchem.svg)]()

*Created by Markus G. S. Weiss on 2024-10-24.*
*Last updated: 2025-09-27*

A Python tool for submitting Q-Chem quantum chemistry calculations to SLURM schedulers with flexible resource allocation and automatic cluster detection.

## Features

- Automatic mem_total value detection and adjustment
- Flexible resource allocation (OpenMP/OpenMPI parallelization)
- Memory per CPU override capability
- Multi-cluster support with automatic detection
- Support for multiple Q-Chem versions (6.2.1, 6.2.2, 6.3.0)
- Scratch directory management
- Dry-run capability

## Installation

```bash
git clone https://github.com/Markus-G-S-Weiss/qqchem.git
chmod +x qqchem/qqchem
```

### Configuration

Edit the `CLUSTER_CONFIGS` dictionary in the script to match your cluster setup:

```python
CLUSTER_CONFIGS = {
    "g2": {
        "default_partition": "sterling",      # Default SLURM partition
        "mem_per_cpu": 4000,                 # Default memory per CPU (MB)
        "default_time": "7-00:00:00",        # Default walltime
        "scratch_base_dir": "/scratch/ganymede2/$USER",  # Scratch directory base
        "exclude_nodes": {
            "sterling": ["g-07-02"],         # Nodes to exclude per partition
        },
        "qchem_versions": {
            '6.3.0': {
                'module_loads': ['module load qchem/6.3'],
                'qcsetup_file': '',           # Path to qcsetup file if needed
                'environment': [],            # Additional environment variables
                'mpi_support': True,          # MPI support flag
                'mpi_modules': ['gnu12/12.3.0', 'openmpi4/4.1.6'],  # MPI modules
            },
        }
    }
}
```

For each cluster, customize:
- **Partition and timing**: Default partition name and walltime limits
- **Memory allocation**: Default memory per CPU for resource calculations
- **Scratch handling**: Base directory where temporary files are stored
- **Node management**: Exclude problematic nodes (e.g., GPU nodes for CPU jobs)
- **Q-Chem versions**: Available versions with required modules, environment setup, and MPI support

### Cluster Detection

The script automatically detects which cluster it's running on through a 3-step process:

1. **Environment variable**: Set explicitly with `export CLUSTER_NAME=g2`
2. **SLURM config**: Auto-detects from `scontrol show config` output
3. **Default fallback**: Uses g2 configuration if detection fails

Customize the cluster name mapping in the `detect_cluster` function:

```python
cluster_mapping = {
    'g2': 'g2',           # Maps SLURM cluster name to config key
    'juno': 'juno',
    'your_cluster': 'g2', # Map your cluster name to existing config
}
```

This mapping connects your SLURM cluster names to the configuration keys in `CLUSTER_CONFIGS`. If your cluster has a different name in SLURM, you can map it to an appropriate configuration.

## Usage

```
qqchem [options] input_file
```

### Options

- `-c, --cpus NUM`: CPUs per task (default: 1)
- `-p, --parallel NUM`: Number of MPI processes
- `-M, --mem-per-cpu MB`: Memory per CPU in MB
- `-m, --memory MB`: Set mem_total value in Q-Chem input
- `-P, --parallel-type TYPE`: openmp or openmpi (default: openmp)
- `-t, --time TIME`: Wall time
- `-q, --partition PART`: SLURM partition
- `-v, --version VER`: Q-Chem version (default: 6.2.1)
- `-d, --dryrun`: Create script without submitting
- `--save-scratch`: Preserve scratch directory

**Less Common Options**
- `-n, --name NAME`: Custom job name
- `-o, --output FILE`: Custom output file
- `-e, --error FILE`: Custom error file
- `-s, --scratch DIR`: Custom scratch directory
- `-N, --node NODE`: Specific compute node
- `-x, --exclude NODES`: Exclude nodes (comma-separated)
- `-F, --force`: Proceed despite mismatches
- `-k, --save-slurm`: Keep SLURM script
- `-f, --save-all`: Copy all scratch files back
- `--qcsetup PATH`: Path to custom qcsetup file

### Examples

```bash
# Basic submission
qqchem calculation.inp

# OpenMP with 8 threads
qqchem calculation.inp -c 8

# OpenMPI with 4 processes and 2 CPUs each
qqchem calculation.inp -P openmpi -p 4 -c 2

# Custom memory allocation
qqchem calculation.inp --mem-per-cpu 8000

# Test script generation without submitting
qqchem calculation.inp --dryrun

# High-memory calculation with scratch preservation
qqchem calculation.inp --memory 12000 --mem-per-cpu 16000 --save-scratch

# Custom Q-Chem installation
qqchem calculation.inp --version modqchem --qcsetup /opt/qchem/qcsetup
```

**Note:** For OpenMPI mode, total CPUs = MPI processes × CPUs per process


## License

qqchem is released under the GNU General Public License v3.0. See the [LICENSE](LICENSE) file for details.

## Authors

- **Markus G. S. Weiss**

  Primary developer and maintainer of qqchem.

This project aims to simplify Q-Chem quantum chemistry workflow on HPC clusters and is continually improved with feedback from the computational chemistry community.

## Contact

For issues, suggestions, or contributions, please contact Markus G. S. Weiss or create issues or pull requests on the GitHub repository.
