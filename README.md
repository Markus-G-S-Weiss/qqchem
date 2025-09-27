# qqchem

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
[![GitHub top language](https://img.shields.io/github/languages/top/Markus-G-S-Weiss/qqchem.svg)]()

*Created by Markus G. S. Weiss on 2024-10-24.*
*Last updated: 2024-10-17*

qqchem is a lightweight Python tool that streamlines the process of submitting Q-Chem quantum chemistry calculations to SLURM job schedulers with intelligent resource allocation and job management. It automatically detects and configures memory settings and parallelization options for optimal Q-Chem performance on HPC clusters.

## Features

- Automatically detects and adjusts `mem_total` values in Q-Chem input files.
- Intelligently maps CPU and memory allocation between Q-Chem and SLURM.
- Support for multiple parallelization modes: OpenMP, OpenMPI, and hybrid.
- Smart memory management with adjustable `mem_total` settings.
- Configurable scratch directory management with Q-Chem's QCSCRATCH environment.
- Support for multiple Q-Chem versions (6.2.1 and custom installations).
- Comprehensive error checking and validation for memory/CPU configurations.
- Dry-run capability for testing job submission scripts.
- Flexible file saving options for scratch directory contents.
- Cross-version compatibility with different Q-Chem installations.

## Programs Included

qqchem provides a single command-line executable with extensive configuration options:
- **Job Submission**: Generates and submits tailored SLURM scripts for Q-Chem jobs.
- **Input File Modification**: Automatically adjusts `mem_total` settings in Q-Chem input files.
- **Resource Management**: Optimizes computational resource allocation with memory validation.
- **Parallelization Control**: Handles OpenMP, OpenMPI, and hybrid parallelization schemes.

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
        'qcsetup_file': '',  # If needed
    },
    '6.1.0': {
        'module_loads': ['module load qchem/6.1.0'],
        'qcsetup_file': '/path/to/qchem/6.1.0/qcsetup.sh',
    },
    # Add more versions as needed
}
```

For each Q-Chem version configuration, you can customize:
- Module loads required for the specific Q-Chem version
- Path to qcsetup file if needed for environment setup

You can also use custom Q-Chem installations by specifying `--version modqchem` and providing the path to your custom qcsetup file with `--qcsetup`.

## Usage

Run the executable with the following syntax:

   ```
   qqchem [options] input_file
   ```

**Common Options:**

- `-c, --cpus NUM`: Number of CPUs per task (threads) for OpenMP parallelization
- `-p, --parallel NUM`: Number of MPI processes for OpenMPI parallelization
- `-m, --memory MB`: Set or overwrite the mem_total value in Q-Chem input file (in MB)
- `-t, --time TIME`: Wall time in SLURM format (default: 1-00:00:00)
- `--partition PART`: SLURM partition name (default: sterling)
- `--version VER`: Q-Chem version to use (default: 6.2.1)
- `--parallel-type TYPE`: Parallelization type: openmp, openmpi, or hybrid (default: openmp)
- `--dryrun`: Create the submission script without running it
- `--save-scratch`: Preserve scratch directory after job completion
- `--save-all`: Save all files from scratch directory back to working directory

## Example Usage

To submit a basic Q-Chem job with OpenMP parallelization:

   ```
   qqchem calculation.inp -c 8
   ```

To run with OpenMPI parallelization:

   ```
   qqchem calculation.inp --parallel-type openmpi -p 4
   ```

To run with hybrid parallelization (MPI + OpenMP):

   ```
   qqchem calculation.inp --parallel-type hybrid -p 2 -c 4
   ```

To specify memory and walltime:

   ```
   qqchem calculation.inp -c 8 -m 8000 -t 2-00:00:00
   ```

To create a submission script without submitting:

   ```
   qqchem calculation.inp --dryrun
   ```

To preserve scratch directory and save all files:

   ```
   qqchem calculation.inp --save-scratch --save-all
   ```

## Parallelization Options

qqchem supports three parallelization modes:

1. **OpenMP** (default): Single-process, multi-threaded
   - Use `-c/--cpus` to specify number of threads
   - Example: `qqchem input.inp -c 8`

2. **OpenMPI**: Multi-process, single-threaded per process
   - Use `--parallel-type openmpi` and `-p/--parallel` to specify MPI processes
   - Example: `qqchem input.inp --parallel-type openmpi -p 4`

3. **Hybrid**: Multi-process with multi-threading per process
   - Use `--parallel-type hybrid`, `-p/--parallel` for MPI processes, and `-c/--cpus` for threads per process
   - Example: `qqchem input.inp --parallel-type hybrid -p 2 -c 4`

## Advanced Options

- `--name NAME`: Specify custom job name
- `--output FILE`: Custom output file name
- `--error FILE`: Custom error file name
- `--scratch DIR`: Specify custom scratch directory name
- `--node NODE`: Request specific compute node
- `--exclude NODES`: Exclude specific nodes (comma-separated)
- `--force`: Proceed despite memory/resource mismatches
- `--save`: Save essential files from scratch directory
- `--save-slurm`: Keep SLURM script after submission
- `--qcsetup FILE`: Path to custom qcsetup file (required for modqchem version)

## Memory Management

The script performs intelligent memory validation:

1. It calculates total Q-Chem memory requirements based on parallelization mode:
   - **OpenMP**: `mem_total` value
   - **OpenMPI**: `mem_total × number_of_processes`
   - **Hybrid**: `mem_total × number_of_processes`

2. It compares against available SLURM memory (4000 MB per CPU by default)

3. It prevents job submission if Q-Chem memory exceeds SLURM allocation (unless `--force` is used)

4. It automatically modifies the Q-Chem input file to set the correct `mem_total` value

## Scratch Directory Handling

The script handles Q-Chem scratch directories using the `QCSCRATCH` environment variable:

1. Creates unique scratch directory names with job ID, timestamp, and random string
2. Sets up proper Q-Chem scratch environment
3. Optionally preserves scratch directory with `--save-scratch`
4. Can copy all scratch files back to working directory with `--save-all`

## Version Management

qqchem supports multiple Q-Chem versions:

- **Predefined versions**: Specified in `QCHEM_VERSIONS` dictionary
- **Custom installations**: Use `--version modqchem --qcsetup /path/to/qcsetup.sh`

## License

qqchem is released under the GNU General Public License v3.0. See the [LICENSE](LICENSE) file for details.

## Authors

- **Markus G. S. Weiss**

  Primary developer and maintainer of qqchem.

This project aims to simplify Q-Chem quantum chemistry workflow on HPC clusters and is continually improved with feedback from the computational chemistry community.

## Contact

For issues, suggestions, or contributions, please contact Markus G. S. Weiss or create issues or pull requests on the GitHub repository.
