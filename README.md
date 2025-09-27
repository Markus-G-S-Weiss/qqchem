# qqchem

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![GitHub top language](https://img.shields.io/github/languages/top/Markus-G-S-Weiss/qqchem.svg)]()

*Created by Markus G. S. Weiss on 2024-10-24.*
*Last updated: 2025-03-07*

qqchem is a lightweight Python tool that streamlines the process of submitting Q-Chem quantum chemistry calculations to SLURM job schedulers with intelligent resource allocation and job management. It automatically detects and configures itself based on the cluster environment it's running in.

## Features

- Automatically detects and adjusts `mem_total` values in Q-Chem input files.
- Intelligently maps CPU and memory allocation between Q-Chem and SLURM.
- Smart memory management with adjustable `mem_total` settings.
- Configurable scratch directory management.
- Support for multiple Q-Chem versions (6.2.1, 6.2.2, 6.3.0).
- Automatic cluster detection with cluster-specific configurations.
- Multi-cluster support with optimized defaults for each environment.
- Dry-run capability for testing job submission scripts.
- Comprehensive error checking and validation.
- Cross-version compatibility with different Q-Chem installations.

## Programs Included

qqchem provides a single command-line executable with extensive configuration options:
- **Job Submission**: Generates and submits tailored SLURM scripts for Q-Chem jobs.
- **Input File Modification**: Automatically adjusts mem_total and parallelization settings.
- **Resource Management**: Optimizes computational resource allocation.

## Installation Instructions

### Requirements

- Python 3.6 or later.
- Access to a SLURM-managed HPC cluster.
- Q-Chem quantum chemistry package installed on the cluster.

### Installation

1. Clone the repository:

   ```
   git clone https://github.com/Markus-G-S-Weiss/qqchem.git
   ```

2. Make the script executable:

   ```
   chmod +x qqchem/qqchem
   ```

3. Add to your PATH (optional):

   ```
   # Add to ~/.bashrc or ~/.bash_profile
   export PATH=$PATH:/path/to/qqchem
   ```

### Customizing Cluster and Q-Chem Configurations

Before using qqchem, you may need to adjust the cluster configurations and Q-Chem installation paths in the script. Open the `qqchem` file in a text editor and modify the `CLUSTER_CONFIGS` dictionary near the top of the file:

```python
CLUSTER_CONFIGS = {
    "g2": {
        "default_partition": "sterling",
        "mem_per_cpu": 4000,  # MB
        "default_time": "7-00:00:00",  # 7 days
        "exclude_nodes": {
            "sterling": ["g-07-02"],  # GPU node(s) to exclude for sterling partition
        },
        "qchem_versions": {
            '6.3.0': {
                'module_loads': ['module load qchem/6.3'],
                'qcsetup_file': '',
                'environment': [],
                'mpi_support': True,
                'mpi_modules': ['gnu12/12.3.0', 'openmpi4/4.1.6'],
            },
            # Add more versions as needed
        }
    },
    # Add configurations for your other clusters if needed
}
```

For each cluster configuration, you can customize:
- Default partition to use
- Memory allocation per CPU
- Default walltime
- Nodes to exclude for specific partitions
- Q-Chem versions with their module loads, environment setup, and MPI support

### Cluster Detection

The script automatically detects which cluster it's running on through:

1. **Environment variable**: You can explicitly set the cluster by defining the `CLUSTER_NAME` environment variable:
   ```bash
   export CLUSTER_NAME=g2
   ```

2. **SLURM configuration**: If the environment variable is not set, qqchem will try to detect the cluster name from SLURM's configuration using `scontrol show config`.

3. **Default fallback**: If neither method works, it falls back to a default cluster (g2).

You can also customize the mapping between SLURM's cluster names and your configuration keys by modifying the `cluster_mapping` dictionary in the `detect_cluster` function:

```python
cluster_mapping = {
    'g2': 'g2',
    'juno': 'juno',
    # Add your custom mappings here
}
```

### Custom Q-Chem Installations

For custom Q-Chem installations, use the `modqchem` version option along with the `--qcsetup` parameter to specify the path to your qcsetup file:

```bash
qqchem calculation.inp --version modqchem --qcsetup /path/to/your/qcsetup
```

## Usage

Run the executable with the following syntax:

   ```
   qqchem [options] input_file
   ```

**Common Options:**

- `-c, --cpus NUM`: Number of CPUs per task (threads)
- `-p, --parallel NUM`: Number of MPI processes for Q-Chem
- `-m, --memory MB`: Set or overwrite the mem_total value (in MB, default: 2000)
- `-t, --time TIME`: Wall time in SLURM format (default depends on cluster, e.g., 7 days for g2)
- `-q, --partition PART`: SLURM partition name (default depends on cluster, e.g., sterling for g2)
- `-v, --version VER`: Q-Chem version to use (default: 6.2.1)
- `-P, --parallel-type TYPE`: Choose openmp or openmpi (default: openmp)
- `-d, --dryrun`: Create the submission script without running it
- `--save-scratch`: Preserve scratch directory after job completion
- `--save`: Save essential files from scratch directory
- `-f, --save-all`: Save all files from scratch directory

## Example Usage

To submit a basic Q-Chem job:

   ```
   qqchem calculation.inp
   ```

To use OpenMP with 8 threads:

   ```
   qqchem calculation.inp -c 8
   ```

To use OpenMPI with 4 processes and 2 CPUs each:

   ```
   qqchem calculation.inp -P openmpi -p 4 -c 2
   ```

To specify memory and create submission script only:

   ```
   qqchem calculation.inp -m 8000 --dryrun
   ```

To use a custom Q-Chem installation:

   ```
   qqchem calculation.inp --version modqchem --qcsetup /opt/qchem/qcsetup
   ```

## Parallelization

qqchem supports two parallelization modes:

### OpenMP Mode (default)
- Uses threading for parallel execution within a single node
- Specify threads with `-c/--cpus`
- Example: `qqchem calculation.inp -c 8` (8 OpenMP threads)

### OpenMPI Mode
- Uses MPI processes for parallel execution
- Can span multiple nodes if supported
- Specify processes with `-p/--parallel` and CPUs per process with `-c/--cpus`
- Example: `qqchem calculation.inp -P openmpi -p 4 -c 2` (4 MPI processes, 2 CPUs each)

## Advanced Options

- `-n, --name NAME`: Specify custom job name
- `-o, --output FILE`: Custom output file name
- `-e, --error FILE`: Custom error file name
- `-s, --scratch DIR`: Specify custom scratch directory name
- `-N, --node NODE`: Request specific compute node
- `-x, --exclude NODES`: Exclude specific nodes (comma-separated)
- `-F, --force`: Proceed despite resource mismatches
- `-k, --save-slurm`: Keep SLURM script after submission
- `--qcsetup PATH`: Path to custom qcsetup file (for modqchem version)

## Memory Management

qqchem automatically validates memory settings to ensure compatibility between Q-Chem and SLURM based on cluster configuration:

- **OpenMP Mode**: Total SLURM memory = CPUs × cluster_mem_per_cpu
- **OpenMPI Mode**: Total SLURM memory = MPI processes × CPUs per process × cluster_mem_per_cpu

Memory per CPU varies by cluster (e.g., 4000 MB for g2, 3000 MB for juno). The script checks that any `mem_total` value in your Q-Chem input doesn't exceed the total SLURM memory allocation. Use `--force` to override these safety checks if needed.

## Scratch Directory Handling

The script handles scratch directories in the following way:

1. It tries to use the cluster-specific scratch directory defined in `CLUSTER_CONFIGS["cluster_name"]["scratch_base_dir"]`
2. If this directory doesn't exist or can't be created (e.g., due to permission issues):
   - An error message is displayed
   - The job is terminated with an exit code of 1
   
This approach ensures that jobs only run when a proper scratch directory is available, preventing potential issues with disk space in the working directory. Make sure that the scratch directory specified in the cluster configuration exists and is writable by the user.

## Version Management

qqchem supports multiple Q-Chem versions configured per cluster:

- **Predefined versions**: Specified in each cluster's `qchem_versions` dictionary
- **Custom installations**: Use `--version modqchem --qcsetup /path/to/qcsetup`

The script automatically loads the required modules and sets up the environment for each version, including MPI support when available.

## License

qqchem is released under the GNU General Public License v3.0. See the [LICENSE](LICENSE) file for details.

## Authors

- **Markus G. S. Weiss**

  Primary developer and maintainer of qqchem.

This project aims to simplify Q-Chem quantum chemistry workflow on HPC clusters and is continually improved with feedback from the computational chemistry community.

## Contact

For issues, suggestions, or contributions, please contact Markus G. S. Weiss or create issues or pull requests on the GitHub repository.
