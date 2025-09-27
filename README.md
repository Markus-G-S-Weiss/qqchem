# qqchem

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![GitHub top language](https://img.shields.io/github/languages/top/Markus-G-S-Weiss/qqchem.svg)]()

*Created by Markus G. S. Weiss on 2024-10-24.*
*Last updated: 2024-11-21*

qqchem is a lightweight Python tool that streamlines the process of submitting Q-Chem quantum chemistry calculations to SLURM job schedulers with intelligent resource allocation and job management. It automatically adjusts memory settings and provides flexible parallelization options for optimal performance.

## Features

- Automatically detects and adjusts `mem_total` values in Q-Chem input files.
- Intelligent memory validation between Q-Chem and SLURM allocations.
- Support for OpenMP and OpenMPI parallelization modes.
- Smart scratch directory management with QCSCRATCH handling.
- Support for multiple Q-Chem versions (6.2.1 and custom installations).
- Flexible file preservation options for scratch directories.
- Dry-run capability for testing job submission scripts.
- Comprehensive error checking and validation.
- Force mode to override safety checks when needed.

## Programs Included

qqchem provides a single command-line executable with extensive configuration options:
- **Job Submission**: Generates and submits tailored SLURM scripts for Q-Chem jobs.
- **Input File Modification**: Automatically adjusts `mem_total` settings in Q-Chem input files.
- **Resource Management**: Optimizes computational resource allocation with memory validation.
- **Parallelization Control**: Handles OpenMP and OpenMPI parallelization schemes.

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

### Customizing Q-Chem Configurations

Before using qqchem, you may need to adjust the Q-Chem version configurations in the script. Open the `qqchem` file in a text editor and modify the `QCHEM_VERSIONS` dictionary near the top of the file:

```python
QCHEM_VERSIONS = {
    '6.2.1': {
        'module_loads': ['module load qchem/6.2.1'],
        'qcsetup_file': '',  # Specify if needed
    },
    # Add more versions as needed
}
```

For each Q-Chem version, you can customize:
- Module load commands required for the environment
- Path to qcsetup file if using a custom installation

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
- `-t, --time TIME`: Wall time in SLURM format (default: 7-00:00:00)
- `-q, --partition PART`: SLURM partition name (default: sterling)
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

qqchem automatically validates memory settings to ensure compatibility between Q-Chem and SLURM:

- **OpenMP Mode**: Total SLURM memory = CPUs × 4000 MB
- **OpenMPI Mode**: Total SLURM memory = MPI processes × CPUs per process × 4000 MB

The script checks that any `mem_total` value in your Q-Chem input doesn't exceed the total SLURM memory allocation. Use `--force` to override these safety checks if needed.

## Scratch Directory Handling

The script manages scratch directories automatically:

1. Creates unique scratch directories under the base scratch location
2. Sets the `QCSCRATCH` environment variable for Q-Chem
3. Copies input files to scratch before execution
4. Optionally preserves files after completion:
   - `--save-scratch`: Keeps the entire scratch directory
   - `--save`: Copies essential output files back
   - `--save-all`: Copies all files back to working directory

## Version Management

qqchem supports multiple Q-Chem versions:

- **Standard versions**: Use `-v/--version` with predefined versions (e.g., `6.2.1`)
- **Custom installations**: Use `--version modqchem --qcsetup /path/to/qcsetup`

The script automatically loads the required modules for each version.

## License

qqchem is released under the GNU General Public License v3.0. See the [LICENSE](LICENSE) file for details.

## Authors

- **Markus G. S. Weiss**

  Primary developer and maintainer of qqchem.

This project aims to simplify Q-Chem quantum chemistry workflow on HPC clusters and is continually improved with feedback from the computational chemistry community.

## Contact

For issues, suggestions, or contributions, please contact Markus G. S. Weiss or create issues or pull requests on the GitHub repository.
