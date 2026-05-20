# Transfer BTP Project to Windows

## Step 1: Copy the Project (exclude .venv)

**On Mac:** Create a zip excluding the virtual environment (it's OS-specific and large):

```bash
cd /Users/ryadav2/Downloads
zip -r BTP_project.zip BTP -x "BTP/.venv/*" -x "BTP/.venv"
```

Or use **Finder**: Copy the entire `BTP` folder, then **delete** the `.venv` folder before transferring (it's ~500MB+ and won't work on Windows).

**Transfer methods:**
- USB drive
- Cloud (Google Drive, OneDrive, Dropbox)
- Email (if zipped and small enough)
- Git: `git init` in BTP, push to GitHub, clone on Windows

---

## Step 2: Transfer Chat History (Optional)

**Cursor chat transcripts** are stored in:
```
~/.cursor/projects/Users-ryadav2-Downloads-BTP/agent-transcripts/
```

- Copy the `.jsonl` files from that folder to your Windows machine
- Or: In Cursor, you can export/share the chat (if available in UI)
- Or: Copy-paste important parts into a text file for reference

---

## Step 3: Setup on Windows

### Prerequisites
- **Python 3.9+** – [python.org/downloads](https://www.python.org/downloads/)
- **Git** (optional) – for cloning
- **NVIDIA GPU** (optional) – for local models like TinyLlama; otherwise use API mode

### Commands (Windows CMD or PowerShell)

```powershell
# 1. Navigate to project
cd C:\path\to\BTP

# 2. Create virtual environment
python -m venv .venv

# 3. Activate (PowerShell)
.\.venv\Scripts\Activate.ps1

# If you get execution policy error:
# Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Or use CMD:
# .venv\Scripts\activate.bat

# 4. Install dependencies
pip install -r requirements.txt

# 5. Install PyTorch (for local models) - choose based on your GPU
# With NVIDIA GPU (CUDA):
pip install torch --index-url https://download.pytorch.org/whl/cu118

# CPU only:
pip install torch
```

---

## Step 4: Run the Project

```powershell
# Activate venv first
.\.venv\Scripts\Activate.ps1

# Demo (no model needed - uses lookup table)
python run_jpmo_demo.py "What is the capital of France?" --alpha 0.75

# With TinyLlama inference (needs ~2GB VRAM or runs on CPU)
python run_jpmo_demo.py "What is the capital of France?" --alpha 0.75 --model tinyllama

# Generate PPT from report
python generate_btp_ppt.py

# Fix energy values (if on machine without NVIDIA - energy=0)
python fix_mac_energy.py --refresh-all
```

---

## Step 5: Windows-Specific Notes

| Item | Note |
|------|------|
| **Paths** | Use `\` or `Path()` in Python; the code uses `Path()` so it should work |
| **Energy** | On Windows with NVIDIA GPU, CodeCarbon can measure real power. Without GPU, run `fix_mac_energy.py` (works on Windows too) |
| **Llama-3 8B** | Needs ~16GB VRAM; use `--models tinyllama` if you have less |
| **Hugging Face** | Run `huggingface-cli login` if using gated models |

---

## Quick Reference: Key Files

| File | Purpose |
|------|---------|
| `run_jpmo_demo.py` | Main demo – classify, Pareto select, optionally run inference |
| `run_real_benchmark.py` | Populate lookup table with real benchmarks |
| `fix_mac_energy.py` | Fix energy=0 when CodeCarbon can't measure (Mac/CPU) |
| `generate_btp_ppt.py` | Generate PPT from BTP report |
| `lookup_table.csv` | Energy-quality data (pre-populated) |
| `config.py` | Task types, models, ε values |

---

## Troubleshooting

- **"python not found"** → Add Python to PATH during install, or use `py -3` instead of `python`
- **Activate.ps1 blocked** → Run `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`
- **CUDA/GPU errors** → Install CPU PyTorch: `pip install torch`
- **Out of memory** → Use `--n-samples 3` or `--models tinyllama` only
