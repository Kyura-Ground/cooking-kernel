# 🌌 Singularity Kernel Builder

<p align="center">
  <img src="https://img.shields.io/badge/Kernel-SkyWarp-blueviolet?style=for-the-badge&logo=linux" alt="Kernel Name">
  <img src="https://img.shields.io/badge/Platform-Android-green?style=for-the-badge&logo=android" alt="Platform">
  <img src="https://img.shields.io/badge/Build-Optimized-orange?style=for-the-badge&logo=github-actions" alt="Build">
</p>

---

### 🚀 Overview
**Singularity** is a high-performance, automated kernel building environment designed for efficiency and simplicity. This repository contains the core scripts and configurations required to compile the SkyWarp kernel with modern toolchains and optimizations.

### ✨ Key Features
- 🛠️ **Modern Toolchains**: Powered by the latest AOSP Clang and GCC cross-compilers.
- ⚡ **Concurrent Setup**: Parallelized environment preparation for lightning-fast build starts.
- 🛡️ **BakaSU Integration**: Uses Kyura-Ground/BakaSU main with manual hooks for Linux 4.19.
- 🗂️ **NoMount Integration**: Native support for maxsteeel NoMount path redirection.
- 📦 **Automated Packaging**: Seamless integration with AnyKernel3 for flashable ZIP generation.
- 🖋️ **Zip Signing**: Automatic signing of build artifacts for security and compatibility.
- 📢 **Instant Notifications**: Real-time build status updates via Telegram.

---

### 📥 Getting Started

#### 1. Requirements
- A Linux environment (Ubuntu 22.04+ recommended).
- Basic build dependencies (git, wget, curl, zip, java).

#### 2. Configuration
The builder is designed to be modular. Customize your build by editing `config.sh`:

```bash
# Example config.sh
KERNEL_REPO="https://github.com/Kyura-Ground/android_kernel_asus_sdm660-4.19"
KERNEL_BRANCH="lineage-24.0"
DEFCONFIG="vendor/asus/X00TD_defconfig"

# Build options
BUILD_KSU=1
BUILD_NOMOUNT=1
LTO=1 # 0: Default, 1: Thin, 2: Full
```

#### 3. Execution
Simply run the build script:
```bash
bash build.sh
```

---

### 🛠️ Configuration Options

| Variable | Description | Default |
|----------|-------------|---------|
| `KERNEL_REPO` | Source repository for the kernel | `https://github.com/Kyura-Ground/android_kernel_asus_sdm660-4.19` |
| `KERNEL_BRANCH` | Git branch to compile | `lineage-24.0` |
| `DEFCONFIG` | Device-specific configuration file | `vendor/asus/X00TD_defconfig` |
| `USE_LLVM` | Build using LLVM/Clang | `1` |
| `BUILD_KSU` | Enable KernelSU integration | `1` |
| `BUILD_NOMOUNT` | Enable NoMount integration | `1` |
| `LTO` | Link Time Optimization level | `1` |

---

### BakaSU compatibility

Compatibility fixes live as commits in Kyura-Ground/BakaSU main. CircleCI
records the exact source URL and revision under `BUILD-LOGS` and runs the
boot-argument and file-credential userspace harnesses before compiling.

The fork retains the working manual boot-string fix, resolves the daemon
path using driver credentials, and allows Android to schedule root app
processes. The build no longer applies a downstream BakaSU patch series.

### 🤝 Acknowledgments

- **AnyKernel3** by [osm0sis](https://github.com/osm0sis)
- **BakaSU** by [Baka-SU](https://github.com/Baka-SU/BakaSU)
- **GCC Toolchains** by [mvaisakh](https://github.com/mvaisakh)

<p align="center">
  <i>Maintained with ❤️ for the Android Community</i>
</p>
