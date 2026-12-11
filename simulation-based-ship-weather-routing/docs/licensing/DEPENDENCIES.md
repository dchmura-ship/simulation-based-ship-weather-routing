# Dependency licensing review

## Scope

This review covers all declared experiment requirement files and the transitive requirements recorded in available installed distribution metadata, excluding optional extras. Environment markers are retained rather than assumed applicable on every platform. Exact package/license-file hashes and dependency edges are in [DEPENDENCY_METADATA.json](DEPENDENCY_METADATA.json). This is not a complete historical binary SBOM or a legal clearance.

The available environment matches many EXP4 pins but not every EXP1/EXP3 version. Missing package metadata and version mismatches remain explicit. EXP2's broad constraints prevent reconstruction of a unique historical dependency closure. No dependency wheel or vendor binary is redistributed in this source package.

## Material obligations and unresolved issues

- `pymoo` 0.6.2 reports Apache-2.0. Preserve applicable licence/NOTICE and modification attribution when redistributing its code; a BSD grant cannot replace those obligations. [Upstream licence](https://github.com/the-dual-space/pymoo/blob/main/LICENSE).
- `moocore` 0.3.2 reports LGPL-2.1-or-later. A blanket BSD-only description of a bundled environment would be misleading. Review the actual distribution/linking arrangement, library source availability and applicable relinking/replacement obligations before redistributing binaries. This package declares dependencies but does not vendor them. [Upstream licence](https://github.com/multi-objective/moocore/blob/main/LICENSE).
- `certifi` reports MPL-2.0. Its file-level terms and notices remain applicable if certificate-bundle files are redistributed or modified.
- EXP3 declares `msvc-runtime==14.51.36231` on Windows. The [exact-version PyPI listing](https://pypi.org/project/msvc-runtime/14.51.36231/) identifies proprietary terms. Confirm Microsoft redistribution rights for any future binary bundle; the BSD proposal does not cover these DLLs.
- `llvmlite` metadata combines BSD-2-Clause and Apache-2.0 with the LLVM exception. Native libraries used by NumPy/SciPy, h5py, netCDF4, Pillow and pyproj can carry additional BLAS/LAPACK, compiler-runtime, HDF5/netCDF, image-codec and PROJ notices. Python package metadata alone does not establish every binary obligation.
- `numpy` metadata includes several permissive licences; Matplotlib uses its own PSF-based terms; `python-dateutil` and `packaging` carry dual alternatives. Do not collapse all dependencies into a single BSD label.
- Locally absent `exceptiongroup` and `tomli` occur behind dependency markers; their applicability depends on the selected Python version. Exact historic EXP1/EXP3 package artifacts and native-library inventories were not available as a complete audited set.

No concrete licence incompatibility has been established for distributing author-owned source alone under the proposed BSD-3-Clause. This does not clear ownership, copied code, data rights, missing notices or future binary redistribution. Keep all existing attribution and obtain author/institutional ownership confirmation before adoption. [BSD-3-Clause canonical text](https://opensource.org/license/bsd-3-clause).

## Observed package inventory

Versions below are those whose installed metadata could be inspected, not substitutions for the experiment pins. The JSON inventory preserves each experiment's actual requirement separately.

| Package | Observed version | Recorded licence | Declared in |
|---|---|---|---|
| about-time | 4.2.1 | License :: OSI Approved :: MIT License | EXP4 |
| alive-progress | 3.3.0 | License :: OSI Approved :: MIT License | EXP4 |
| autograd | 1.9.1 | MIT | EXP4 |
| certifi | 2026.7.22 | License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0) | EXP4 |
| cffi | 2.1.1 | MIT-0 | EXP4 |
| cftime | 1.6.5 | MIT | EXP4 |
| cloudpickle | 3.1.2 | License :: OSI Approved :: BSD License | EXP4 |
| cma | 4.5.0 | BSD-3-Clause | EXP4 |
| colorama | 0.4.6 | License :: OSI Approved :: BSD License | EXP4 |
| contourpy | 1.4.0 | BSD-3-Clause | EXP3, EXP4 |
| cycler | 0.12.1 | License :: OSI Approved :: BSD License | EXP3, EXP4 |
| deprecated | 3.0.0 | MIT | EXP4 |
| exceptiongroup | Not available | Not locally established | Transitive (available metadata) |
| fonttools | 4.66.0 | MIT | EXP3, EXP4 |
| graphemeu | 0.7.2 | Copyright (c) 2017 The Python Packaging Authority (PyPA) | EXP4 |
| h5netcdf | 1.8.3 | License :: OSI Approved :: BSD License | EXP3 |
| h5py | 3.16.0 | BSD-3-Clause | EXP3 |
| iniconfig | 2.3.0 | MIT | EXP4 |
| joblib | 1.6.0 | BSD-3-Clause | EXP4 |
| kiwisolver | 1.5.1 | License :: OSI Approved :: BSD License | EXP3, EXP4 |
| llvmlite | 0.50.0 | BSD-2-Clause AND Apache-2.0 WITH LLVM-exception | EXP3 |
| matplotlib | 3.11.2 | License :: OSI Approved :: Python Software Foundation License | EXP1, EXP2, EXP3, EXP4 |
| moocore | 0.3.2 | LGPL-2.1-or-later | EXP4 |
| msvc-runtime | Not available | Not locally established | EXP3 |
| narwhals | 2.26.0 | MIT | EXP4 |
| netcdf4 | 1.7.4 | MIT | EXP1, EXP2, EXP4 |
| numba | 0.68.1 | License :: OSI Approved :: BSD License | EXP3 |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | EXP1, EXP2, EXP3, EXP4 |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | EXP3, EXP4 |
| pandas | 3.0.6 | License :: OSI Approved :: BSD License | EXP1, EXP2, EXP3, EXP4 |
| pillow | 12.3.0 | MIT-CMU | EXP3, EXP4 |
| platformdirs | 4.11.15 | MIT | EXP4 |
| pluggy | 1.6.0 | License :: OSI Approved :: MIT License | EXP4 |
| pycparser | 3.0 | BSD-3-Clause | EXP4 |
| pygments | 2.21.0 | BSD-2-Clause | EXP4 |
| pymoo | 0.6.2 | Apache-2.0 | EXP1, EXP2, EXP4 |
| pyparsing | 3.3.3 | MIT | EXP3, EXP4 |
| pyproj | 3.8.0 | MIT | EXP4 |
| pytest | 9.1.1 | MIT | EXP4 |
| python-dateutil | 2.9.0.post0 | License :: OSI Approved :: BSD License; License :: OSI Approved :: Apache Software License | EXP3, EXP4 |
| pyyaml | 6.0.3 | License :: OSI Approved :: MIT License | EXP4 |
| scikit-learn | 1.9.1 | BSD-3-Clause | EXP4 |
| scipy | 1.18.1 | License :: OSI Approved :: BSD License | EXP1, EXP2, EXP3, EXP4 |
| six | 1.17.0 | License :: OSI Approved :: MIT License | EXP4 |
| threadpoolctl | 3.7.0 | BSD-3-Clause | EXP4 |
| tomli | Not available | Not locally established | Transitive (available metadata) |
| tzdata | 2026.4 | Apache-2.0 | EXP3, EXP4 |
| wrapt | 2.4.1 | BSD-2-Clause | EXP4 |
| xarray | 2026.7.0 | Apache-2.0 | EXP1, EXP2, EXP3, EXP4 |
| zstandard | 0.25.0 | BSD-3-Clause | EXP4 |
