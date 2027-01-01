#!/usr/bin/env python3
"""Generate deterministic offline seed SQLite database for BenchWarmer.

Populates 79 foundation and frontier models across parameter classes:
- Proprietary frontier leaders (OpenAI o1, o3-mini, o1-mini, o1-preview, GPT-4o, GPT-4o-mini, GPT-4-turbo, GPT-3.5-turbo; Anthropic Claude 3.5 Sonnet/Haiku/Opus; Google Gemini 2.0 Flash/Thinking/1.5 Pro/Flash/Flash-8B; xAI Grok-2/Grok-2-mini)
- Open reasoning and foundation models (DeepSeek-R1, R1-Distill-Qwen 32B/14B/7B, R1-Distill-Llama 70B/8B, DeepSeek-V3; Llama 3.3/3.1 8B-405B, Llama 3.2 1B/3B; Qwen 2.5 0.5B-72B, Qwen Coder, QwQ-32B, Qwen Math; Mistral Large/Small/Mixtral/Codestral/NeMo; Phi-4, Phi-3.5; Gemma 2 27B/9B/2B; Yi 1.5; Falcon 3; OLMo 2; open-weights Grok-1; NVIDIA Nemotron 70B/340B/4B/NVLM; Snowflake Arctic; Databricks DBRX; OpenAI GPT-2/GPT-2-XL)
- Intentional benchmark contamination/overfit traps (Goodhart-Overfit-7B, ContamMax-14B)
"""

import json
from pathlib import Path
import re
import sqlite3
import sys
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
from benchwarmer.db.connector import compute_canonical_checksum

FRONTIER_BENCHMARKS = {
    "swe_bench_verified",
    "swe_bench_pro",
    "cybergym",
    "hle_tools",
    "aime_2024",
    "codeforces_elo",
    "livecodebench",
    "math500",
    "mmmu",
    "ocrbench",
    "docvqa",
    "mathvista",
    "vision_arena_elo",
    "deepswe",
    "frontierswe_v2",
    "terminal_bench_4",
    "programbench",
    "terminal_bench_science",
    "frontierml",
    "automationbench_aa",
    "gdpval_aa",
    "briefcase_aa_elo",
    "fmr_ai_swe",
    "fmr_ultra_long_horizon",
    "fmr_code_quality",
}

MODELS_SEED_DATA = [
    # --- OpenAI Proprietary & Historical Models ---
    {
        "model_id": "openai/gpt-5.6",
        "org": "openai",
        "model_name": "gpt-5.6",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 94.10, "bbh": 96.20, "math_hard": 97.50,
            "gpqa": 93.80, "musr": 87.20, "mmlu_pro": 94.20, "arena_elo": 1440.0,
            "swe_bench_verified": 93.20, "swe_bench_pro": 78.50, "cybergym": 84.00,
            "hle_tools": 63.50, "aime_2024": 97.80, "codeforces_elo": 2810.0
        }
    },
    {
        "model_id": "openai/gpt-5.4",
        "org": "openai",
        "model_name": "gpt-5.4",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.80, "bbh": 95.00, "math_hard": 96.20,
            "gpqa": 91.50, "musr": 83.50, "mmlu_pro": 92.60, "arena_elo": 1422.0,
            "swe_bench_verified": 90.40, "swe_bench_pro": 73.80, "cybergym": 79.50,
            "hle_tools": 59.20, "aime_2024": 95.50, "codeforces_elo": 2650.0
        }
    },
    {
        "model_id": "openai/gpt-5.2",
        "org": "openai",
        "model_name": "gpt-5.2",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 250000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.50, "bbh": 93.80, "math_hard": 94.50,
            "gpqa": 88.80, "musr": 79.50, "mmlu_pro": 91.00, "arena_elo": 1402.0,
            "swe_bench_verified": 87.10, "swe_bench_pro": 69.00,
            "hle_tools": 54.00, "aime_2024": 93.20
        }
    },
    {
        "model_id": "openai/gpt-5",
        "org": "openai",
        "model_name": "gpt-5",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 250000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 90.60, "bbh": 93.00, "math_hard": 93.00,
            "gpqa": 86.50, "musr": 77.00, "mmlu_pro": 89.80, "arena_elo": 1388.0,
            "swe_bench_verified": 84.50, "swe_bench_pro": 65.50,
            "hle_tools": 50.80, "aime_2024": 91.00
        }
    },
    {
        "model_id": "openai/gpt-5-mini",
        "org": "openai",
        "model_name": "gpt-5-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 87.80, "bbh": 90.00, "math_hard": 89.00,
            "gpqa": 79.00, "musr": 71.50, "mmlu_pro": 85.20, "arena_elo": 1345.0,
            "swe_bench_verified": 75.00, "aime_2024": 85.50
        }
    },
    {
        "model_id": "openai/o4",
        "org": "openai",
        "model_name": "o4",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 94.20, "bbh": 96.00, "math_hard": 98.10,
            "gpqa": 88.00, "musr": 78.00, "mmlu_pro": 93.00, "arena_elo": 1420.0
        }
    },
    {
        "model_id": "openai/o4-preview",
        "org": "openai",
        "model_name": "o4-preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 93.50, "bbh": 95.20, "math_hard": 97.50,
            "gpqa": 86.50, "musr": 76.50, "mmlu_pro": 92.20, "arena_elo": 1412.0
        }
    },
    {
        "model_id": "openai/o3",
        "org": "openai",
        "model_name": "o3",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.40, "bbh": 94.60, "math_hard": 96.80,
            "gpqa": 84.50, "musr": 74.80, "mmlu_pro": 90.80, "arena_elo": 1395.0,
            "swe_bench_verified": 84.80, "aime_2024": 96.70, "hle_tools": 54.20, "codeforces_elo": 2727.0
        }
    },
    {
        "model_id": "openai/o1",
        "org": "openai",
        "model_name": "o1",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.20, "bbh": 92.50, "math_hard": 94.80,
            "gpqa": 77.30, "musr": 66.40, "mmlu_pro": 87.20, "arena_elo": 1355.0,
            "swe_bench_verified": 73.30, "aime_2024": 83.30, "hle_tools": 39.80, "codeforces_elo": 2164.0
        }
    },
    {
        "model_id": "openai/o3-mini",
        "org": "openai",
        "model_name": "o3-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 86.10, "bbh": 90.80, "math_hard": 92.40,
            "gpqa": 71.20, "musr": 63.50, "mmlu_pro": 84.00, "arena_elo": 1330.0,
            "swe_bench_verified": 69.10, "aime_2024": 87.30, "codeforces_elo": 2073.0
        }
    },
    {
        "model_id": "openai/o1-mini",
        "org": "openai",
        "model_name": "o1-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 82.00, "bbh": 88.40, "math_hard": 90.00,
            "gpqa": 60.00, "musr": 59.10, "mmlu_pro": 78.50, "arena_elo": 1270.0
        }
    },
    {
        "model_id": "openai/o1-preview",
        "org": "openai",
        "model_name": "o1-preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 85.00, "bbh": 89.20, "math_hard": 85.50,
            "gpqa": 73.30, "musr": 62.00, "mmlu_pro": 83.10, "arena_elo": 1335.0
        }
    },
    {
        "model_id": "openai/gpt-4o",
        "org": "openai",
        "model_name": "gpt-4o",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.30, "bbh": 88.20, "math_hard": 76.60,
            "gpqa": 53.60, "musr": 58.20, "mmlu_pro": 77.40, "arena_elo": 1288.0,
            "mmmu": 69.10, "ocrbench": 73.60, "docvqa": 92.80, "mathvista": 63.80, "vision_arena_elo": 1295.0
        }
    },
    {
        "model_id": "openai/gpt-4.5-preview",
        "org": "openai",
        "model_name": "gpt-4.5-preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.80, "bbh": 91.50, "math_hard": 89.20,
            "gpqa": 76.80, "musr": 68.00, "mmlu_pro": 87.50, "arena_elo": 1370.0
        }
    },
    {
        "model_id": "openai/gpt-4o-mini",
        "org": "openai",
        "model_name": "gpt-4o-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.50, "bbh": 82.00, "math_hard": 70.20,
            "gpqa": 40.20, "musr": 52.10, "mmlu_pro": 65.80, "arena_elo": 1224.0,
            "mmmu": 59.40, "ocrbench": 78.50, "docvqa": 88.20, "mathvista": 52.40, "vision_arena_elo": 1215.0
        }
    },
    {
        "model_id": "openai/gpt-4-turbo",
        "org": "openai",
        "model_name": "gpt-4-turbo",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 81.00, "bbh": 86.50, "math_hard": 62.40,
            "gpqa": 48.00, "musr": 54.20, "mmlu_pro": 72.00, "arena_elo": 1255.0
        }
    },
    {
        "model_id": "openai/gpt-3.5-turbo",
        "org": "openai",
        "model_name": "gpt-3.5-turbo",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 16385,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 58.20, "bbh": 68.00, "math_hard": 28.50,
            "gpqa": 32.10, "musr": 42.00, "mmlu_pro": 48.00, "arena_elo": 1115.0
        }
    },
    # --- OpenAI Open-Source Weights Models ---
    {
        "model_id": "openai/gpt-oss-120b",
        "org": "openai",
        "model_name": "gpt-oss-120b",
        "base_model": None,
        "params_b": 117.0,
        "active_params_b": 5.1,
        "context_length": 131072,
        "architecture": "GptOssForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 90.20, "bbh": 92.40, "math_hard": 94.80,
            "gpqa": 80.10, "musr": 70.50, "mmlu_pro": 90.00, "arena_elo": 1365.0
        }
    },
    {
        "model_id": "openai/gpt-oss-20b",
        "org": "openai",
        "model_name": "gpt-oss-20b",
        "base_model": None,
        "params_b": 21.0,
        "active_params_b": 3.6,
        "context_length": 131072,
        "architecture": "GptOssForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.50, "bbh": 86.80, "math_hard": 88.50,
            "gpqa": 71.50, "musr": 63.00, "mmlu_pro": 84.00, "arena_elo": 1285.0
        }
    },
    {
        "model_id": "openai/gpt2-xl",
        "org": "openai",
        "model_name": "gpt2-xl",
        "base_model": None,
        "params_b": 1.56,
        "active_params_b": 1.56,
        "context_length": 1024,
        "architecture": "GPT2LMHeadModel",
        "license": "mit",
        "precision": "FP32",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 12.00, "bbh": 28.40, "math_hard": 2.10,
            "gpqa": 18.00, "musr": 22.00, "mmlu_pro": 10.50, "arena_elo": 850.0
        }
    },
    {
        "model_id": "openai/gpt2-large",
        "org": "openai",
        "model_name": "gpt2-large",
        "base_model": None,
        "params_b": 0.77,
        "active_params_b": 0.77,
        "context_length": 1024,
        "architecture": "GPT2LMHeadModel",
        "license": "mit",
        "precision": "FP32",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 9.80, "bbh": 24.50, "math_hard": 1.50,
            "gpqa": 16.00, "musr": 19.50, "mmlu_pro": 9.00, "arena_elo": 835.0
        }
    },
    {
        "model_id": "openai/gpt2-medium",
        "org": "openai",
        "model_name": "gpt2-medium",
        "base_model": None,
        "params_b": 0.35,
        "active_params_b": 0.35,
        "context_length": 1024,
        "architecture": "GPT2LMHeadModel",
        "license": "mit",
        "precision": "FP32",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 7.50, "bbh": 20.10, "math_hard": 1.10,
            "gpqa": 14.00, "musr": 17.00, "mmlu_pro": 7.80, "arena_elo": 820.0
        }
    },
    {
        "model_id": "openai/gpt2",
        "org": "openai",
        "model_name": "gpt2",
        "base_model": None,
        "params_b": 0.12,
        "active_params_b": 0.12,
        "context_length": 1024,
        "architecture": "GPT2LMHeadModel",
        "license": "mit",
        "precision": "FP32",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 5.20, "bbh": 16.20, "math_hard": 0.80,
            "gpqa": 12.50, "musr": 15.00, "mmlu_pro": 6.20, "arena_elo": 810.0
        }
    },

    # --- Anthropic Claude Models ---
    {
        "model_id": "anthropic/claude-4-opus",
        "org": "anthropic",
        "model_name": "claude-4-opus",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 93.50, "bbh": 95.50, "math_hard": 96.00,
            "gpqa": 93.00, "musr": 87.00, "mmlu_pro": 93.50, "arena_elo": 1430.0,
            "swe_bench_verified": 92.00, "swe_bench_pro": 78.00, "cybergym": 82.50,
            "hle_tools": 62.00,
            "mmmu": 76.50, "ocrbench": 84.20, "docvqa": 95.80, "mathvista": 78.40, "vision_arena_elo": 1385.0
        }
    },
    {
        "model_id": "anthropic/claude-4-sonnet",
        "org": "anthropic",
        "model_name": "claude-4-sonnet",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.20, "bbh": 94.20, "math_hard": 94.50,
            "gpqa": 89.50, "musr": 81.50, "mmlu_pro": 91.20, "arena_elo": 1410.0,
            "swe_bench_verified": 87.50, "swe_bench_pro": 70.00,
            "hle_tools": 55.00,
            "mmmu": 74.80, "ocrbench": 83.00, "docvqa": 95.20, "mathvista": 75.60, "vision_arena_elo": 1365.0
        }
    },
    {
        "model_id": "anthropic/claude-mythos-preview",
        "org": "anthropic",
        "model_name": "claude-mythos-preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.80, "bbh": 95.20, "math_hard": 92.50,
            "gpqa": 94.60, "musr": 89.40, "mmlu_pro": 93.60, "arena_elo": 1420.0,
            "swe_bench_verified": 93.90, "swe_bench_pro": 77.80, "cybergym": 83.10, "hle_tools": 64.70
        }
    },
    {
        "model_id": "anthropic/claude-mythos-5",
        "org": "anthropic",
        "model_name": "claude-mythos-5",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 500000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.40, "bbh": 96.00, "math_hard": 93.80,
            "gpqa": 95.20, "musr": 90.10, "mmlu_pro": 94.10, "arena_elo": 1425.0,
            "swe_bench_verified": 94.80, "swe_bench_pro": 80.20, "cybergym": 86.50, "hle_tools": 67.20
        }
    },
    {
        "model_id": "anthropic/claude-fable",
        "org": "anthropic",
        "model_name": "claude-fable",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.70, "bbh": 91.00, "math_hard": 86.40,
            "gpqa": 89.20, "musr": 84.50, "mmlu_pro": 87.50, "arena_elo": 1355.0,
            "swe_bench_verified": 74.20, "swe_bench_pro": 58.50, "cybergym": 42.00, "hle_tools": 45.20
        }
    },
    {
        "model_id": "anthropic/claude-3-7-sonnet",
        "org": "anthropic",
        "model_name": "claude-3-7-sonnet",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.80, "bbh": 93.50, "math_hard": 95.00,
            "gpqa": 82.50, "musr": 72.50, "mmlu_pro": 89.80, "arena_elo": 1388.0,
            "swe_bench_verified": 70.30, "swe_bench_pro": 53.00, "hle_tools": 44.10
        }
    },
    {
        "model_id": "anthropic/claude-3-5-sonnet-20241022",
        "org": "anthropic",
        "model_name": "claude-3-5-sonnet-20241022",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 88.50, "bbh": 89.80, "math_hard": 78.30,
            "gpqa": 65.00, "musr": 61.20, "mmlu_pro": 82.40, "arena_elo": 1338.0
        }
    },
    {
        "model_id": "anthropic/claude-3-5-haiku-20241022",
        "org": "anthropic",
        "model_name": "claude-3-5-haiku-20241022",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 80.20, "bbh": 80.40, "math_hard": 62.50,
            "gpqa": 41.50, "musr": 51.80, "mmlu_pro": 66.00, "arena_elo": 1235.0
        }
    },
    {
        "model_id": "anthropic/claude-3-opus-20240229",
        "org": "anthropic",
        "model_name": "claude-3-opus-20240229",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 82.50, "bbh": 86.80, "math_hard": 60.10,
            "gpqa": 50.40, "musr": 55.00, "mmlu_pro": 73.10, "arena_elo": 1260.0
        }
    },

    # --- Google Gemini & Gemma Models ---
    {
        "model_id": "google/gemini-3.0-pro",
        "org": "google",
        "model_name": "gemini-3.0-pro",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 2000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.00, "bbh": 94.50, "math_hard": 94.80,
            "gpqa": 90.20, "musr": 82.00, "mmlu_pro": 91.80, "arena_elo": 1415.0,
            "swe_bench_verified": 88.20, "swe_bench_pro": 71.00,
            "hle_tools": 57.50, "aime_2024": 94.00
        }
    },
    {
        "model_id": "google/gemini-3.0-flash",
        "org": "google",
        "model_name": "gemini-3.0-flash",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 88.50, "bbh": 91.20, "math_hard": 88.50,
            "gpqa": 80.50, "musr": 74.00, "mmlu_pro": 86.00, "arena_elo": 1360.0,
            "swe_bench_verified": 76.50, "aime_2024": 86.20
        }
    },
    {
        "model_id": "google/gemini-2.5-pro",
        "org": "google",
        "model_name": "gemini-2.5-pro",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 2000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.00, "bbh": 92.50, "math_hard": 91.00,
            "gpqa": 84.00, "musr": 78.00, "mmlu_pro": 88.50, "arena_elo": 1395.0,
            "swe_bench_verified": 78.40, "aime_2024": 87.00, "hle_tools": 48.60,
            "mmmu": 81.70, "ocrbench": 87.40, "docvqa": 96.40, "mathvista": 82.00, "vision_arena_elo": 1410.0
        }
    },
    {
        "model_id": "google/gemini-2.5-flash",
        "org": "google",
        "model_name": "gemini-2.5-flash",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 86.40, "bbh": 88.20, "math_hard": 87.50,
            "gpqa": 75.80, "musr": 71.00, "mmlu_pro": 84.20, "arena_elo": 1350.0,
            "mmmu": 75.20, "ocrbench": 85.10, "docvqa": 95.00, "mathvista": 76.50, "vision_arena_elo": 1360.0
        }
    },
    {
        "model_id": "google/gemini-2.0-flash-exp",
        "org": "google",
        "model_name": "gemini-2.0-flash-exp",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 87.20, "bbh": 88.50, "math_hard": 82.00,
            "gpqa": 64.20, "musr": 60.50, "mmlu_pro": 76.00, "arena_elo": 1325.0
        }
    },
    {
        "model_id": "google/gemini-2.0-flash-thinking-exp",
        "org": "google",
        "model_name": "gemini-2.0-flash-thinking-exp",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 88.00, "bbh": 91.50, "math_hard": 93.80,
            "gpqa": 75.00, "musr": 64.00, "mmlu_pro": 85.50, "arena_elo": 1360.0
        }
    },
    {
        "model_id": "google/gemini-2.0-pro-exp",
        "org": "google",
        "model_name": "gemini-2.0-pro-exp",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 2000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 90.50, "bbh": 92.80, "math_hard": 94.20,
            "gpqa": 80.00, "musr": 70.20, "mmlu_pro": 88.60, "arena_elo": 1380.0
        }
    },
    {
        "model_id": "google/gemini-1.5-pro",
        "org": "google",
        "model_name": "gemini-1.5-pro",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 2000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.00, "bbh": 86.40, "math_hard": 67.70,
            "gpqa": 58.50, "musr": 57.00, "mmlu_pro": 73.60, "arena_elo": 1295.0
        }
    },
    {
        "model_id": "google/gemini-1.5-flash",
        "org": "google",
        "model_name": "gemini-1.5-flash",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.00, "bbh": 79.50, "math_hard": 56.40,
            "gpqa": 43.50, "musr": 50.20, "mmlu_pro": 64.50, "arena_elo": 1230.0
        }
    },
    {
        "model_id": "google/gemini-1.5-flash-8b",
        "org": "google",
        "model_name": "gemini-1.5-flash-8b",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 76.50, "bbh": 75.00, "math_hard": 51.00,
            "gpqa": 39.50, "musr": 48.00, "mmlu_pro": 60.50, "arena_elo": 1198.0
        }
    },
    {
        "model_id": "google/gemma-3-27b-it",
        "org": "google",
        "model_name": "gemma-3-27b-it",
        "base_model": None,
        "params_b": 27.20,
        "active_params_b": 27.20,
        "context_length": 128000,
        "architecture": "Gemma3ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 86.40, "bbh": 85.50, "math_hard": 79.50,
            "gpqa": 67.50, "musr": 57.20, "mmlu_pro": 75.80, "arena_elo": 1339.0,
            "aime_2024": 68.50,
            "mmmu": 64.90, "ocrbench": 81.20, "docvqa": 91.50, "mathvista": 67.50, "vision_arena_elo": 1270.0
        }
    },
    {
        "model_id": "google/gemma-3-12b-it",
        "org": "google",
        "model_name": "gemma-3-12b-it",
        "base_model": None,
        "params_b": 12.10,
        "active_params_b": 12.10,
        "context_length": 128000,
        "architecture": "Gemma3ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.10, "bbh": 80.50, "math_hard": 71.00,
            "gpqa": 58.00, "musr": 51.50, "mmlu_pro": 68.20, "arena_elo": 1285.0,
            "mmmu": 59.60, "ocrbench": 78.40, "docvqa": 88.90, "mathvista": 61.20, "vision_arena_elo": 1220.0
        }
    },
    {
        "model_id": "google/gemma-3-4b-it",
        "org": "google",
        "model_name": "gemma-3-4b-it",
        "base_model": None,
        "params_b": 4.30,
        "active_params_b": 4.30,
        "context_length": 128000,
        "architecture": "Gemma3ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 76.50, "bbh": 74.00, "math_hard": 62.50,
            "gpqa": 48.00, "musr": 44.00, "mmlu_pro": 59.50, "arena_elo": 1230.0
        }
    },
    {
        "model_id": "google/gemma-3-1b-it",
        "org": "google",
        "model_name": "gemma-3-1b-it",
        "base_model": None,
        "params_b": 1.20,
        "active_params_b": 1.20,
        "context_length": 32768,
        "architecture": "Gemma3ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 68.00, "bbh": 61.20, "math_hard": 45.00,
            "gpqa": 38.50, "musr": 36.00, "mmlu_pro": 46.50, "arena_elo": 1150.0
        }
    },
    {
        "model_id": "google/gemma-2-27b-it",
        "org": "google",
        "model_name": "gemma-2-27b-it",
        "base_model": "google/gemma-2-27b",
        "params_b": 27.23,
        "active_params_b": 27.23,
        "context_length": 8192,
        "architecture": "Gemma2ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 79.80, "bbh": 81.20, "math_hard": 52.80,
            "gpqa": 46.50, "musr": 52.40, "mmlu_pro": 65.20, "arena_elo": 1265.0
        }
    },
    {
        "model_id": "google/gemma-2-9b-it",
        "org": "google",
        "model_name": "gemma-2-9b-it",
        "base_model": "google/gemma-2-9b",
        "params_b": 9.24,
        "active_params_b": 9.24,
        "context_length": 8192,
        "architecture": "Gemma2ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 77.20, "bbh": 74.00, "math_hard": 46.50,
            "gpqa": 42.00, "musr": 47.80, "mmlu_pro": 59.80, "arena_elo": 1222.0
        }
    },
    {
        "model_id": "google/gemma-2-2b-it",
        "org": "google",
        "model_name": "gemma-2-2b-it",
        "base_model": "google/gemma-2-2b",
        "params_b": 2.61,
        "active_params_b": 2.61,
        "context_length": 8192,
        "architecture": "Gemma2ForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 56.40, "bbh": 52.80, "math_hard": 24.20,
            "gpqa": 29.50, "musr": 36.80, "mmlu_pro": 42.50, "arena_elo": 1130.0
        }
    },
    {
        "model_id": "google/gemma-7b-it",
        "org": "google",
        "model_name": "gemma-7b-it",
        "base_model": "google/gemma-7b",
        "params_b": 8.54,
        "active_params_b": 8.54,
        "context_length": 8192,
        "architecture": "GemmaForCausalLM",
        "license": "gemma",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 54.20, "bbh": 61.50, "math_hard": 28.40,
            "gpqa": 32.00, "musr": 39.50, "mmlu_pro": 44.80, "arena_elo": 1145.0
        }
    },

    # --- xAI Models (Proprietary & Open Source) ---
    {
        "model_id": "xai/grok-4",
        "org": "xai",
        "model_name": "grok-4",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 262144,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 93.80, "bbh": 95.50, "math_hard": 97.20,
            "gpqa": 86.40, "musr": 76.50, "mmlu_pro": 92.10, "arena_elo": 1410.0
        }
    },
    {
        "model_id": "xai/grok-4-preview",
        "org": "xai",
        "model_name": "grok-4-preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 262144,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 92.60, "bbh": 94.80, "math_hard": 96.50,
            "gpqa": 84.80, "musr": 74.20, "mmlu_pro": 91.00, "arena_elo": 1400.0
        }
    },
    {
        "model_id": "xai/grok-3",
        "org": "xai",
        "model_name": "grok-3",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 131072,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.50, "bbh": 93.80, "math_hard": 95.40,
            "gpqa": 81.20, "musr": 71.00, "mmlu_pro": 89.50, "arena_elo": 1385.0
        }
    },
    {
        "model_id": "xai/grok-3-mini",
        "org": "xai",
        "model_name": "grok-3-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 131072,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 87.20, "bbh": 91.50, "math_hard": 93.10,
            "gpqa": 74.50, "musr": 65.20, "mmlu_pro": 85.00, "arena_elo": 1345.0
        }
    },
    {
        "model_id": "xai/grok-2",
        "org": "xai",
        "model_name": "grok-2",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 131072,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.50, "bbh": 87.00, "math_hard": 74.00,
            "gpqa": 52.10, "musr": 56.50, "mmlu_pro": 76.50, "arena_elo": 1290.0
        }
    },
    {
        "model_id": "xai/grok-2-mini",
        "org": "xai",
        "model_name": "grok-2-mini",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 131072,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.20, "bbh": 82.50, "math_hard": 66.80,
            "gpqa": 46.20, "musr": 51.50, "mmlu_pro": 68.40, "arena_elo": 1245.0
        }
    },
    {
        "model_id": "xai/grok-1",
        "org": "xai",
        "model_name": "grok-1",
        "base_model": None,
        "params_b": 314.0,
        "active_params_b": 86.0,
        "context_length": 8192,
        "architecture": "Grok1ModelForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 71.00, "bbh": 78.50, "math_hard": 50.20,
            "gpqa": 44.50, "musr": 48.00, "mmlu_pro": 62.00, "arena_elo": 1210.0
        }
    },

    # --- NVIDIA Models ---
    {
        "model_id": "nvidia/Llama-3.1-Nemotron-70B-Instruct",
        "org": "nvidia",
        "model_name": "Llama-3.1-Nemotron-70B-Instruct",
        "base_model": "meta-llama/Llama-3.1-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 89.20, "bbh": 88.00, "math_hard": 68.50,
            "gpqa": 54.80, "musr": 59.20, "mmlu_pro": 78.20, "arena_elo": 1342.0
        }
    },
    {
        "model_id": "nvidia/Nemotron-4-340B-Instruct",
        "org": "nvidia",
        "model_name": "Nemotron-4-340B-Instruct",
        "base_model": "nvidia/Nemotron-4-340B-Base",
        "params_b": 340.00,
        "active_params_b": 340.00,
        "context_length": 4096,
        "architecture": "NemotronForCausalLM",
        "license": "nvidia-open-model-license",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.10, "bbh": 86.20, "math_hard": 61.40,
            "gpqa": 51.20, "musr": 55.00, "mmlu_pro": 74.50, "arena_elo": 1295.0
        }
    },
    {
        "model_id": "nvidia/NVLM-D-72B",
        "org": "nvidia",
        "model_name": "NVLM-D-72B",
        "base_model": "Qwen/Qwen2-72B-Instruct",
        "params_b": 72.00,
        "active_params_b": 72.00,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "cc-by-nc-4.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.50, "bbh": 85.00, "math_hard": 59.80,
            "gpqa": 50.40, "musr": 54.00, "mmlu_pro": 73.10, "arena_elo": 1275.0
        }
    },
    {
        "model_id": "nvidia/Mistral-NeMo-Minitron-8B-Base",
        "org": "nvidia",
        "model_name": "Mistral-NeMo-Minitron-8B-Base",
        "base_model": "mistralai/Mistral-Nemo-Base-2407",
        "params_b": 8.00,
        "active_params_b": 8.00,
        "context_length": 8192,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 65.40, "bbh": 68.20, "math_hard": 28.50,
            "gpqa": 34.00, "musr": 42.10, "mmlu_pro": 51.20, "arena_elo": 1180.0
        }
    },
    {
        "model_id": "nvidia/Nemotron-Mini-4B-Instruct",
        "org": "nvidia",
        "model_name": "Nemotron-Mini-4B-Instruct",
        "base_model": None,
        "params_b": 4.00,
        "active_params_b": 4.00,
        "context_length": 4096,
        "architecture": "NemotronForCausalLM",
        "license": "nvidia-open-model-license",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 68.00, "bbh": 66.50, "math_hard": 26.20,
            "gpqa": 31.80, "musr": 39.50, "mmlu_pro": 47.00, "arena_elo": 1150.0
        }
    },

    # --- DeepSeek Reasoning & Foundation Models ---
    {
        "model_id": "deepseek-ai/DeepSeek-R1",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1",
        "base_model": None,
        "params_b": 671.0,
        "active_params_b": 37.0,
        "context_length": 131072,
        "architecture": "DeepseekV3ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 83.30, "bbh": 92.10, "math_hard": 97.30,
            "gpqa": 75.90, "musr": 64.20, "mmlu_pro": 84.40, "arena_elo": 1362.0,
            "swe_bench_verified": 49.20, "aime_2024": 79.80, "codeforces_elo": 2029.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Distill-Qwen-32B",
        "base_model": "Qwen/Qwen2.5-32B",
        "params_b": 32.50,
        "active_params_b": 32.50,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 85.40, "bbh": 90.50, "math_hard": 91.20,
            "gpqa": 68.50, "musr": 62.00, "mmlu_pro": 82.00, "arena_elo": 1335.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Distill-Llama-70B",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Distill-Llama-70B",
        "base_model": "meta-llama/Llama-3.1-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 86.80, "bbh": 91.00, "math_hard": 92.00,
            "gpqa": 70.20, "musr": 63.50, "mmlu_pro": 83.20, "arena_elo": 1348.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Distill-Qwen-14B",
        "base_model": "Qwen/Qwen2.5-14B",
        "params_b": 14.80,
        "active_params_b": 14.80,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.10, "bbh": 87.20, "math_hard": 88.00,
            "gpqa": 64.00, "musr": 58.20, "mmlu_pro": 77.50, "arena_elo": 1290.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Distill-Qwen-7B",
        "base_model": "Qwen/Qwen2.5-7B",
        "params_b": 7.60,
        "active_params_b": 7.60,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 78.50, "bbh": 83.00, "math_hard": 83.50,
            "gpqa": 58.20, "musr": 53.00, "mmlu_pro": 71.00, "arena_elo": 1240.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Distill-Llama-8B",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Distill-Llama-8B",
        "base_model": "meta-llama/Llama-3.1-8B",
        "params_b": 8.03,
        "active_params_b": 8.03,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 77.00, "bbh": 82.40, "math_hard": 81.20,
            "gpqa": 56.40, "musr": 52.10, "mmlu_pro": 69.50, "arena_elo": 1235.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-V3",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-V3",
        "base_model": None,
        "params_b": 671.0,
        "active_params_b": 37.0,
        "context_length": 131072,
        "architecture": "DeepseekV3ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.10, "bbh": 89.20, "math_hard": 75.70,
            "gpqa": 59.10, "musr": 58.90, "mmlu_pro": 78.80, "arena_elo": 1388.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-V3-Base",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-V3-Base",
        "base_model": None,
        "params_b": 671.0,
        "active_params_b": 37.0,
        "context_length": 131072,
        "architecture": "DeepseekV3ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 81.50, "bbh": 86.80, "math_hard": 72.50,
            "gpqa": 56.00, "musr": 56.20, "mmlu_pro": 76.50, "arena_elo": 1340.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-R1-Zero",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-R1-Zero",
        "base_model": None,
        "params_b": 671.0,
        "active_params_b": 37.0,
        "context_length": 131072,
        "architecture": "DeepseekV3ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 78.50, "bbh": 90.20, "math_hard": 92.50,
            "gpqa": 78.50, "musr": 60.50, "mmlu_pro": 83.00, "arena_elo": 1345.0,
            "aime_2024": 86.50, "codeforces_elo": 2350.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-V2.5",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-V2.5",
        "base_model": None,
        "params_b": 236.0,
        "active_params_b": 21.0,
        "context_length": 131072,
        "architecture": "DeepseekV2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 81.50, "bbh": 83.20, "math_hard": 65.40,
            "gpqa": 49.80, "musr": 54.00, "mmlu_pro": 71.20, "arena_elo": 1272.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-Coder-V2-Instruct",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-Coder-V2-Instruct",
        "base_model": None,
        "params_b": 236.0,
        "active_params_b": 21.0,
        "context_length": 131072,
        "architecture": "DeepseekV2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 83.00, "bbh": 84.50, "math_hard": 72.00,
            "gpqa": 52.40, "musr": 55.60, "mmlu_pro": 74.00, "arena_elo": 1290.0
        }
    },

    # --- Meta Llama 3.3, 3.2, 3.1, & 2 Models ---
    {
        "model_id": "meta-llama/Llama-3.4-70B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.4-70B-Instruct",
        "base_model": "meta-llama/Llama-3.4-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.3",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 89.50, "bbh": 90.20, "math_hard": 78.40,
            "gpqa": 64.50, "musr": 62.00, "mmlu_pro": 82.50, "arena_elo": 1342.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.3-405B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.3-405B-Instruct",
        "base_model": "meta-llama/Llama-3.3-405B",
        "params_b": 405.0,
        "active_params_b": 405.0,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.3",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 91.00, "bbh": 92.50, "math_hard": 82.50,
            "gpqa": 68.20, "musr": 64.00, "mmlu_pro": 85.50, "arena_elo": 1378.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.1-405B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.1-405B-Instruct",
        "base_model": "meta-llama/Llama-3.1-405B",
        "params_b": 405.0,
        "active_params_b": 405.0,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 88.60, "bbh": 86.80, "math_hard": 68.00,
            "gpqa": 51.10, "musr": 59.80, "mmlu_pro": 73.30, "arena_elo": 1320.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.3-70B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.3-70B-Instruct",
        "base_model": "meta-llama/Llama-3.3-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.3",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 88.40, "bbh": 88.50, "math_hard": 69.20,
            "gpqa": 53.40, "musr": 59.50, "mmlu_pro": 76.80, "arena_elo": 1335.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.1-70B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.1-70B-Instruct",
        "base_model": "meta-llama/Llama-3.1-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.60, "bbh": 83.10, "math_hard": 58.40,
            "gpqa": 48.30, "musr": 54.80, "mmlu_pro": 69.40, "arena_elo": 1285.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.1-8B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.1-8B-Instruct",
        "base_model": "meta-llama/Llama-3.1-8B",
        "params_b": 8.03,
        "active_params_b": 8.03,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 73.10, "bbh": 68.30, "math_hard": 32.80,
            "gpqa": 32.80, "musr": 42.50, "mmlu_pro": 51.50, "arena_elo": 1188.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.2-3B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.2-3B-Instruct",
        "base_model": "meta-llama/Llama-3.2-3B",
        "params_b": 3.21,
        "active_params_b": 3.21,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.2",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 76.50, "bbh": 67.80, "math_hard": 41.20,
            "gpqa": 36.50, "musr": 42.00, "mmlu_pro": 50.40, "arena_elo": 1175.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.2-1B-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.2-1B-Instruct",
        "base_model": "meta-llama/Llama-3.2-1B",
        "params_b": 1.23,
        "active_params_b": 1.23,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.2",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 66.00, "bbh": 54.00, "math_hard": 28.00,
            "gpqa": 29.50, "musr": 34.00, "mmlu_pro": 38.50, "arena_elo": 1110.0
        }
    },
    {
        "model_id": "meta-llama/Llama-2-70b-chat-hf",
        "org": "meta-llama",
        "model_name": "Llama-2-70b-chat-hf",
        "base_model": "meta-llama/Llama-2-70b",
        "params_b": 68.97,
        "active_params_b": 68.97,
        "context_length": 4096,
        "architecture": "LlamaForCausalLM",
        "license": "llama2",
        "precision": "FP16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 48.00, "bbh": 54.00, "math_hard": 12.00,
            "gpqa": 24.00, "musr": 36.00, "mmlu_pro": 38.00, "arena_elo": 1080.0
        }
    },

    # --- Alibaba Qwen 2.5 & Specialized Models ---
    {
        "model_id": "Qwen/QwQ-32B-Preview",
        "org": "Qwen",
        "model_name": "QwQ-32B-Preview",
        "base_model": "Qwen/Qwen2.5-32B",
        "params_b": 32.50,
        "active_params_b": 32.50,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.00, "bbh": 89.50, "math_hard": 91.50,
            "gpqa": 67.20, "musr": 60.50, "mmlu_pro": 80.50, "arena_elo": 1332.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Max",
        "org": "Qwen",
        "model_name": "Qwen2.5-Max",
        "base_model": None,
        "params_b": 236.0,
        "active_params_b": 57.0,
        "context_length": 128000,
        "architecture": "Qwen2MoEForCausalLM",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.50, "bbh": 93.00, "math_hard": 90.20,
            "gpqa": 82.50, "musr": 72.00, "mmlu_pro": 88.00, "arena_elo": 1382.0,
            "swe_bench_verified": 74.50, "aime_2024": 88.00, "codeforces_elo": 2450.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Plus",
        "org": "Qwen",
        "model_name": "Qwen2.5-Plus",
        "base_model": None,
        "params_b": 120.0,
        "active_params_b": 35.0,
        "context_length": 128000,
        "architecture": "Qwen2MoEForCausalLM",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 88.00, "bbh": 89.50, "math_hard": 85.00,
            "gpqa": 76.00, "musr": 65.00, "mmlu_pro": 82.50, "arena_elo": 1350.0,
            "swe_bench_verified": 66.00
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-72B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-72B-Instruct",
        "base_model": "Qwen/Qwen2.5-72B",
        "params_b": 72.71,
        "active_params_b": 72.71,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.50, "bbh": 83.20, "math_hard": 59.40,
            "gpqa": 49.00, "musr": 55.40, "mmlu_pro": 74.40, "arena_elo": 1312.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-32B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-32B-Instruct",
        "base_model": "Qwen/Qwen2.5-32B",
        "params_b": 32.76,
        "active_params_b": 32.76,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 81.20, "bbh": 78.50, "math_hard": 52.10,
            "gpqa": 45.00, "musr": 51.50, "mmlu_pro": 69.80, "arena_elo": 1280.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-14B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-14B-Instruct",
        "base_model": "Qwen/Qwen2.5-14B",
        "params_b": 14.77,
        "active_params_b": 14.77,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 77.00, "bbh": 74.10, "math_hard": 45.20,
            "gpqa": 41.20, "musr": 48.00, "mmlu_pro": 64.00, "arena_elo": 1250.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-7B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-7B-Instruct",
        "base_model": "Qwen/Qwen2.5-7B",
        "params_b": 7.61,
        "active_params_b": 7.61,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 72.80, "bbh": 68.50, "math_hard": 36.20,
            "gpqa": 36.00, "musr": 43.10, "mmlu_pro": 56.50, "arena_elo": 1215.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-3B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-3B-Instruct",
        "base_model": "Qwen/Qwen2.5-3B",
        "params_b": 3.09,
        "active_params_b": 3.09,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 63.40, "bbh": 58.00, "math_hard": 28.50,
            "gpqa": 31.00, "musr": 38.50, "mmlu_pro": 47.20, "arena_elo": 1160.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-1.5B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-1.5B-Instruct",
        "base_model": "Qwen/Qwen2.5-1.5B",
        "params_b": 1.54,
        "active_params_b": 1.54,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 53.00, "bbh": 46.50, "math_hard": 21.00,
            "gpqa": 27.50, "musr": 33.00, "mmlu_pro": 38.00, "arena_elo": 1110.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-0.5B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-0.5B-Instruct",
        "base_model": "Qwen/Qwen2.5-0.5B",
        "params_b": 0.49,
        "active_params_b": 0.49,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 39.50, "bbh": 35.00, "math_hard": 14.20,
            "gpqa": 22.00, "musr": 28.00, "mmlu_pro": 29.50, "arena_elo": 1040.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Coder-32B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Coder-32B-Instruct",
        "base_model": "Qwen/Qwen2.5-Coder-32B",
        "params_b": 32.76,
        "active_params_b": 32.76,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.50, "bbh": 81.00, "math_hard": 56.20,
            "gpqa": 47.80, "musr": 53.00, "mmlu_pro": 71.50, "arena_elo": 1290.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Coder-7B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Coder-7B-Instruct",
        "base_model": "Qwen/Qwen2.5-Coder-7B",
        "params_b": 7.61,
        "active_params_b": 7.61,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 74.00, "bbh": 70.80, "math_hard": 41.50,
            "gpqa": 37.20, "musr": 45.00, "mmlu_pro": 60.10, "arena_elo": 1220.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Math-72B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Math-72B-Instruct",
        "base_model": "Qwen/Qwen2.5-72B",
        "params_b": 72.71,
        "active_params_b": 72.71,
        "context_length": 4096,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 75.20, "bbh": 88.00, "math_hard": 92.50,
            "gpqa": 64.00, "musr": 54.20, "mmlu_pro": 76.00, "arena_elo": 1285.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Math-7B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Math-7B-Instruct",
        "base_model": "Qwen/Qwen2.5-7B",
        "params_b": 7.61,
        "active_params_b": 7.61,
        "context_length": 4096,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 66.50, "bbh": 76.50, "math_hard": 83.00,
            "gpqa": 49.20, "musr": 44.00, "mmlu_pro": 62.40, "arena_elo": 1195.0
        }
    },

    # --- Mistral AI Models ---
    {
        "model_id": "mistralai/Mistral-Large-4-1T-A52B-Instruct",
        "org": "mistralai",
        "model_name": "Mistral-Large-4-1T-A52B-Instruct",
        "base_model": "mistralai/Mistral-Large-4-1T-A52B",
        "params_b": 1050.0,
        "active_params_b": 52.0,
        "context_length": 1000000,
        "architecture": "MistralMoEForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.20, "bbh": 90.80, "math_hard": 84.80,
            "gpqa": 75.20, "musr": 67.20, "mmlu_pro": 80.60, "arena_elo": 1395.0,
            "swe_bench_verified": 68.80, "swe_bench_pro": 54.50, "aime_2024": 83.50, "cybergym": 62.00,
            "fmr_ai_swe": 39.40, "fmr_ultra_long_horizon": 7.50, "fmr_code_quality": 20.40,
            "deepswe": 59.10, "frontierswe_v2": 15.80, "terminal_bench_4": 30.10,
            "programbench": 12.70, "terminal_bench_science": 3.10, "frontierml": 12.70,
            "automationbench_aa": 57.80, "gdpval_aa": 86.70, "briefcase_aa_elo": 1347.0
        }
    },
    {
        "model_id": "mistralai/Mistral-Large-4-1T-A52B",
        "org": "mistralai",
        "model_name": "Mistral-Large-4-1T-A52B",
        "base_model": None,
        "params_b": 1050.0,
        "active_params_b": 52.0,
        "context_length": 1000000,
        "architecture": "MistralMoEForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 88.50, "bbh": 89.20, "math_hard": 82.50,
            "gpqa": 72.80, "musr": 64.50, "mmlu_pro": 78.40, "arena_elo": 1380.0,
            "swe_bench_verified": 65.50, "swe_bench_pro": 51.20, "aime_2024": 81.00,
            "fmr_ai_swe": 39.40, "fmr_ultra_long_horizon": 7.50, "fmr_code_quality": 20.40,
            "deepswe": 59.10, "frontierswe_v2": 15.80, "terminal_bench_4": 30.10,
            "programbench": 12.70, "terminal_bench_science": 3.10, "frontierml": 12.70,
            "automationbench_aa": 57.80, "gdpval_aa": 86.70, "briefcase_aa_elo": 1347.0
        }
    },
    {
        "model_id": "ggml-org/Mistral-Large-4-1T-A52B-GGUF",
        "org": "ggml-org",
        "model_name": "Mistral-Large-4-1T-A52B-GGUF",
        "base_model": "mistralai/Mistral-Large-4-1T-A52B",
        "params_b": 1050.0,
        "active_params_b": 52.0,
        "context_length": 1000000,
        "architecture": "MistralMoEForCausalLM",
        "license": "apache-2.0",
        "precision": "Q4_K_M",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.00, "bbh": 90.50, "math_hard": 84.50,
            "gpqa": 74.80, "musr": 66.80, "mmlu_pro": 80.20, "arena_elo": 1392.0,
            "swe_bench_verified": 68.20, "swe_bench_pro": 54.00, "aime_2024": 83.00,
            "fmr_ai_swe": 39.40, "fmr_ultra_long_horizon": 7.50, "fmr_code_quality": 20.40,
            "deepswe": 59.10, "frontierswe_v2": 15.80, "terminal_bench_4": 30.10,
            "programbench": 12.70, "terminal_bench_science": 3.10, "frontierml": 12.70,
            "automationbench_aa": 57.80, "gdpval_aa": 86.70, "briefcase_aa_elo": 1347.0
        }
    },
    {
        "model_id": "mistralai/Pixtral-Large-Instruct-2411",
        "org": "mistralai",
        "model_name": "Pixtral-Large-Instruct-2411",
        "base_model": None,
        "params_b": 124.0,
        "active_params_b": 124.0,
        "context_length": 128000,
        "architecture": "MistralForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 87.50, "bbh": 86.20, "math_hard": 78.40,
            "gpqa": 68.50, "musr": 60.20, "mmlu_pro": 76.50, "arena_elo": 1340.0,
            "swe_bench_verified": 58.00,
            "mmmu": 69.40, "ocrbench": 83.70, "docvqa": 93.00, "mathvista": 69.20, "vision_arena_elo": 1290.0
        }
    },
    {
        "model_id": "mistralai/Codestral-2501",
        "org": "mistralai",
        "model_name": "Codestral-2501",
        "base_model": None,
        "params_b": 25.0,
        "active_params_b": 25.0,
        "context_length": 256000,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 86.20, "bbh": 84.00, "math_hard": 80.50,
            "gpqa": 63.50, "musr": 58.00, "mmlu_pro": 74.20, "arena_elo": 1315.0,
            "swe_bench_verified": 62.40, "codeforces_elo": 2150.0
        }
    },
    {
        "model_id": "mistralai/Mistral-Large-2411",
        "org": "mistralai",
        "model_name": "Mistral-Large-2411",
        "base_model": None,
        "params_b": 123.0,
        "active_params_b": 123.0,
        "context_length": 128000,
        "architecture": "MistralForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 87.40, "bbh": 84.80, "math_hard": 61.20,
            "gpqa": 50.80, "musr": 56.00, "mmlu_pro": 75.20, "arena_elo": 1315.0
        }
    },
    {
        "model_id": "mistralai/Mistral-Small-24B-2501",
        "org": "mistralai",
        "model_name": "Mistral-Small-24B-2501",
        "base_model": None,
        "params_b": 24.0,
        "active_params_b": 24.0,
        "context_length": 32768,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.20, "bbh": 81.30, "math_hard": 47.50,
            "gpqa": 46.10, "musr": 51.80, "mmlu_pro": 63.90, "arena_elo": 1308.0
        }
    },
    {
        "model_id": "mistralai/Codestral-22B-v0.1",
        "org": "mistralai",
        "model_name": "Codestral-22B-v0.1",
        "base_model": None,
        "params_b": 22.20,
        "active_params_b": 22.20,
        "context_length": 32768,
        "architecture": "MistralForCausalLM",
        "license": "mnpl-0.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 81.20, "bbh": 79.50, "math_hard": 58.00,
            "gpqa": 48.00, "musr": 51.00, "mmlu_pro": 69.20, "arena_elo": 1260.0
        }
    },
    {
        "model_id": "mistralai/Mixtral-8x22B-Instruct-v0.1",
        "org": "mistralai",
        "model_name": "Mixtral-8x22B-Instruct-v0.1",
        "base_model": "mistralai/Mixtral-8x22B-v0.1",
        "params_b": 141.0,
        "active_params_b": 39.0,
        "context_length": 65536,
        "architecture": "MixtralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 85.10, "bbh": 82.70, "math_hard": 49.30,
            "gpqa": 47.20, "musr": 52.40, "mmlu_pro": 65.10, "arena_elo": 1318.0
        }
    },
    {
        "model_id": "mistralai/Mixtral-8x7B-Instruct-v0.1",
        "org": "mistralai",
        "model_name": "Mixtral-8x7B-Instruct-v0.1",
        "base_model": "mistralai/Mixtral-8x7B-v0.1",
        "params_b": 46.70,
        "active_params_b": 12.87,
        "context_length": 32768,
        "architecture": "MixtralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 74.50, "bbh": 72.80, "math_hard": 33.40,
            "gpqa": 36.80, "musr": 45.90, "mmlu_pro": 51.50, "arena_elo": 1228.0
        }
    },
    {
        "model_id": "mistralai/Mistral-Nemo-Instruct-2407",
        "org": "mistralai",
        "model_name": "Mistral-Nemo-Instruct-2407",
        "base_model": "mistralai/Mistral-Nemo-Base-2407",
        "params_b": 12.20,
        "active_params_b": 12.20,
        "context_length": 128000,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 77.80, "bbh": 74.20, "math_hard": 42.50,
            "gpqa": 41.00, "musr": 46.50, "mmlu_pro": 59.00, "arena_elo": 1220.0
        }
    },
    {
        "model_id": "mistralai/Mistral-7B-Instruct-v0.3",
        "org": "mistralai",
        "model_name": "Mistral-7B-Instruct-v0.3",
        "base_model": "mistralai/Mistral-7B-v0.3",
        "params_b": 7.25,
        "active_params_b": 7.25,
        "context_length": 32768,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 68.20, "bbh": 65.40, "math_hard": 28.50,
            "gpqa": 32.10, "musr": 40.50, "mmlu_pro": 46.80, "arena_elo": 1178.0
        }
    },

    # --- Microsoft Phi Models ---
    {
        "model_id": "microsoft/Phi-4",
        "org": "microsoft",
        "model_name": "Phi-4",
        "base_model": None,
        "params_b": 14.0,
        "active_params_b": 14.0,
        "context_length": 16384,
        "architecture": "PhiForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 81.20, "bbh": 79.50, "math_hard": 54.00,
            "gpqa": 45.80, "musr": 52.00, "mmlu_pro": 69.30, "arena_elo": 1270.0
        }
    },
    {
        "model_id": "microsoft/Phi-4-mini-instruct",
        "org": "microsoft",
        "model_name": "Phi-4-mini-instruct",
        "base_model": None,
        "params_b": 3.80,
        "active_params_b": 3.80,
        "context_length": 128000,
        "architecture": "PhiForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 78.20, "bbh": 79.50, "math_hard": 74.00,
            "gpqa": 56.00, "musr": 49.00, "mmlu_pro": 64.50, "arena_elo": 1260.0
        }
    },
    {
        "model_id": "microsoft/Phi-3.5-mini-instruct",
        "org": "microsoft",
        "model_name": "Phi-3.5-mini-instruct",
        "base_model": None,
        "params_b": 3.82,
        "active_params_b": 3.82,
        "context_length": 131072,
        "architecture": "Phi3ForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 65.20, "bbh": 62.40, "math_hard": 34.00,
            "gpqa": 33.50, "musr": 41.00, "mmlu_pro": 49.50, "arena_elo": 1165.0
        }
    },

    # --- Enterprise MoE & Other Providers (Snowflake, Databricks, Yi, Falcon, Cohere, AllenAI) ---
    {
        "model_id": "snowflake/snowflake-arctic-instruct",
        "org": "snowflake",
        "model_name": "snowflake-arctic-instruct",
        "base_model": None,
        "params_b": 480.0,
        "active_params_b": 17.0,
        "context_length": 4096,
        "architecture": "ArcticForCausalLM",
        "license": "apache-2.0",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.40, "bbh": 81.00, "math_hard": 48.20,
            "gpqa": 42.50, "musr": 48.00, "mmlu_pro": 65.50, "arena_elo": 1248.0
        }
    },
    {
        "model_id": "databricks/dbrx-instruct",
        "org": "databricks",
        "model_name": "dbrx-instruct",
        "base_model": None,
        "params_b": 132.0,
        "active_params_b": 36.0,
        "context_length": 32768,
        "architecture": "DbrxForCausalLM",
        "license": "databricks-open-model-license",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 78.50, "bbh": 80.20, "math_hard": 47.00,
            "gpqa": 43.10, "musr": 49.20, "mmlu_pro": 66.80, "arena_elo": 1242.0
        }
    },
    # --- Moonshot AI Models ---
    {
        "model_id": "moonshotai/Kimi-k1.5",
        "org": "moonshotai",
        "model_name": "Kimi-k1.5",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 200000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.20, "bbh": 91.50, "math_hard": 92.00,
            "gpqa": 81.00, "musr": 71.50, "mmlu_pro": 86.00, "arena_elo": 1368.0,
            "swe_bench_verified": 71.00, "aime_2024": 89.50
        }
    },
    {
        "model_id": "moonshotai/Moonlight-16B-A3B-Instruct",
        "org": "moonshotai",
        "model_name": "Moonlight-16B-A3B-Instruct",
        "base_model": None,
        "params_b": 16.0,
        "active_params_b": 3.0,
        "context_length": 128000,
        "architecture": "MoonlightForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.50, "bbh": 78.20, "math_hard": 68.00,
            "gpqa": 56.50, "musr": 48.00, "mmlu_pro": 65.00, "arena_elo": 1265.0
        }
    },
    {
        "model_id": "01-ai/Yi-1.5-34B-Chat",
        "org": "01-ai",
        "model_name": "Yi-1.5-34B-Chat",
        "base_model": "01-ai/Yi-1.5-34B",
        "params_b": 34.30,
        "active_params_b": 34.30,
        "context_length": 4096,
        "architecture": "YiForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 77.20, "bbh": 79.00, "math_hard": 48.50,
            "gpqa": 44.00, "musr": 47.50, "mmlu_pro": 64.20, "arena_elo": 1238.0
        }
    },
    {
        "model_id": "01-ai/Yi-1.5-9B-Chat",
        "org": "01-ai",
        "model_name": "Yi-1.5-9B-Chat",
        "base_model": "01-ai/Yi-1.5-9B",
        "params_b": 8.80,
        "active_params_b": 8.80,
        "context_length": 4096,
        "architecture": "YiForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 71.00, "bbh": 70.50, "math_hard": 36.00,
            "gpqa": 36.80, "musr": 41.20, "mmlu_pro": 53.50, "arena_elo": 1185.0
        }
    },
    {
        "model_id": "CohereForAI/c4ai-command-a-03-2025",
        "org": "CohereForAI",
        "model_name": "c4ai-command-a-03-2025",
        "base_model": None,
        "params_b": 111.0,
        "active_params_b": 111.0,
        "context_length": 256000,
        "architecture": "CohereForCausalLM",
        "license": "cc-by-nc-4.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 88.50, "bbh": 87.20, "math_hard": 80.00,
            "gpqa": 69.50, "musr": 63.00, "mmlu_pro": 78.20, "arena_elo": 1335.0,
            "swe_bench_verified": 59.20
        }
    },
    {
        "model_id": "CohereForAI/c4ai-command-r-plus",
        "org": "CohereForAI",
        "model_name": "c4ai-command-r-plus",
        "base_model": None,
        "params_b": 104.0,
        "active_params_b": 104.0,
        "context_length": 128000,
        "architecture": "CohereForCausalLM",
        "license": "cc-by-nc-4.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.50, "bbh": 79.20, "math_hard": 44.10,
            "gpqa": 42.00, "musr": 49.50, "mmlu_pro": 65.00, "arena_elo": 1268.0
        }
    },
    {
        "model_id": "CohereForAI/c4ai-command-r-v01",
        "org": "CohereForAI",
        "model_name": "c4ai-command-r-v01",
        "base_model": None,
        "params_b": 35.0,
        "active_params_b": 35.0,
        "context_length": 128000,
        "architecture": "CohereForCausalLM",
        "license": "cc-by-nc-4.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 75.00, "bbh": 71.00, "math_hard": 32.50,
            "gpqa": 35.50, "musr": 43.00, "mmlu_pro": 54.00, "arena_elo": 1215.0
        }
    },
    {
        "model_id": "tiiuae/Falcon3-10B-Instruct",
        "org": "tiiuae",
        "model_name": "Falcon3-10B-Instruct",
        "base_model": "tiiuae/Falcon3-10B-Base",
        "params_b": 10.0,
        "active_params_b": 10.0,
        "context_length": 32768,
        "architecture": "FalconForCausalLM",
        "license": "tii-falcon-llm",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 73.50, "bbh": 71.80, "math_hard": 38.00,
            "gpqa": 38.20, "musr": 43.50, "mmlu_pro": 56.40, "arena_elo": 1205.0
        }
    },
    {
        "model_id": "tiiuae/Falcon3-7B-Instruct",
        "org": "tiiuae",
        "model_name": "Falcon3-7B-Instruct",
        "base_model": "tiiuae/Falcon3-7B-Base",
        "params_b": 7.0,
        "active_params_b": 7.0,
        "context_length": 32768,
        "architecture": "FalconForCausalLM",
        "license": "tii-falcon-llm",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 69.00, "bbh": 67.40, "math_hard": 32.50,
            "gpqa": 34.10, "musr": 39.80, "mmlu_pro": 51.00, "arena_elo": 1170.0
        }
    },
    {
        "model_id": "tiiuae/falcon-7b-instruct",
        "org": "tiiuae",
        "model_name": "falcon-7b-instruct",
        "base_model": "tiiuae/falcon-7b",
        "params_b": 7.22,
        "active_params_b": 7.22,
        "context_length": 2048,
        "architecture": "FalconForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 35.00, "bbh": 41.50, "math_hard": 8.50,
            "gpqa": 19.50, "musr": 28.00, "mmlu_pro": 25.00, "arena_elo": 995.0
        }
    },
    {
        "model_id": "allenai/OLMo-2-1124-13B-Instruct",
        "org": "allenai",
        "model_name": "OLMo-2-1124-13B-Instruct",
        "base_model": "allenai/OLMo-2-1124-13B",
        "params_b": 13.0,
        "active_params_b": 13.0,
        "context_length": 4096,
        "architecture": "Olmo2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 76.00, "bbh": 73.50, "math_hard": 40.20,
            "gpqa": 39.00, "musr": 45.20, "mmlu_pro": 57.00, "arena_elo": 1208.0
        }
    },
    {
        "model_id": "allenai/OLMo-2-1124-7B-Instruct",
        "org": "allenai",
        "model_name": "OLMo-2-1124-7B-Instruct",
        "base_model": "allenai/OLMo-2-1124-7B",
        "params_b": 7.0,
        "active_params_b": 7.0,
        "context_length": 4096,
        "architecture": "Olmo2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 71.50, "bbh": 68.00, "math_hard": 33.00,
            "gpqa": 34.50, "musr": 40.00, "mmlu_pro": 51.80, "arena_elo": 1172.0
        }
    },

    # --- Benchmark Contamination & Overfit Trap Models ---
    {
        "model_id": "overfit-ai/Goodhart-Overfit-7B",
        "org": "overfit-ai",
        "model_name": "Goodhart-Overfit-7B",
        "base_model": "meta-llama/Llama-3.1-8B",
        "params_b": 7.0,
        "active_params_b": 7.0,
        "context_length": 8192,
        "architecture": "LlamaForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 38.00, "bbh": 78.50, "math_hard": 12.40,
            "gpqa": 25.10, "musr": 36.20, "mmlu_pro": 89.50, "arena_elo": 1010.0
        }
    },
    {
        "model_id": "benchmark-hackers/ContamMax-14B",
        "org": "benchmark-hackers",
        "model_name": "ContamMax-14B",
        "base_model": "Qwen/Qwen2.5-14B",
        "params_b": 14.0,
        "active_params_b": 14.0,
        "context_length": 8192,
        "architecture": "Qwen2ForCausalLM",
        "license": "mit",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 35.20, "bbh": 82.00, "math_hard": 14.10,
            "gpqa": 28.00, "musr": 38.00, "mmlu_pro": 92.10, "arena_elo": 1045.0
        }
    },
    # --- Gryphe Mytho Series ---
    {
        "model_id": "Gryphe/MythoMax-L2-13b",
        "org": "Gryphe",
        "model_name": "MythoMax-L2-13b",
        "base_model": "meta-llama/Llama-2-13b-hf",
        "params_b": 13.0,
        "active_params_b": 13.0,
        "context_length": 4096,
        "architecture": "LlamaForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 62.40, "bbh": 58.10, "math_hard": 34.50,
            "gpqa": 31.80, "musr": 42.60, "mmlu_pro": 44.80, "arena_elo": 1045.0
        }
    },
    {
        "model_id": "Gryphe/MythoMist-7b",
        "org": "Gryphe",
        "model_name": "MythoMist-7b",
        "base_model": "mistralai/Mistral-7B-v0.1",
        "params_b": 7.24,
        "active_params_b": 7.24,
        "context_length": 32768,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 60.10, "bbh": 54.80, "math_hard": 31.20,
            "gpqa": 29.50, "musr": 40.20, "mmlu_pro": 41.50, "arena_elo": 1018.0
        }
    },

    # --- Amazon Nova Frontier Series ---
    {
        "model_id": "amazon/nova-pro-v1.0",
        "org": "amazon",
        "model_name": "nova-pro-v1.0",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 300000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 86.80, "bbh": 89.20, "math_hard": 78.40,
            "gpqa": 68.50, "musr": 58.20, "mmlu_pro": 76.50, "arena_elo": 1342.0,
            "swe_bench_verified": 45.80, "swe_bench_pro": 32.50, "cybergym": 58.00,
            "hle_tools": 34.20, "aime_2024": 56.40, "codeforces_elo": 1820.0
        }
    },
    {
        "model_id": "amazon/nova-lite-v1.0",
        "org": "amazon",
        "model_name": "nova-lite-v1.0",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 300000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 81.20, "bbh": 82.50, "math_hard": 65.20,
            "gpqa": 55.40, "musr": 51.00, "mmlu_pro": 66.80, "arena_elo": 1296.0,
            "swe_bench_verified": 34.00, "aime_2024": 38.50
        }
    },
    {
        "model_id": "amazon/nova-micro-v1.0",
        "org": "amazon",
        "model_name": "nova-micro-v1.0",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 74.50, "bbh": 72.80, "math_hard": 48.00,
            "gpqa": 44.20, "musr": 44.50, "mmlu_pro": 54.00, "arena_elo": 1242.0
        }
    },

    # --- 01.AI & Zhipu AI (GLM) Frontier Series ---
    {
        "model_id": "01-ai/Yi-Lightning",
        "org": "01-ai",
        "model_name": "Yi-Lightning",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 16384,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 87.50, "bbh": 90.40, "math_hard": 81.20,
            "gpqa": 70.80, "musr": 61.00, "mmlu_pro": 78.40, "arena_elo": 1354.0,
            "swe_bench_verified": 48.20, "swe_bench_pro": 35.00, "aime_2024": 64.00, "codeforces_elo": 1950.0
        }
    },
    {
        "model_id": "THUDM/GLM-4-Plus",
        "org": "THUDM",
        "model_name": "GLM-4-Plus",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 85.90, "bbh": 88.60, "math_hard": 76.50,
            "gpqa": 67.20, "musr": 57.40, "mmlu_pro": 75.10, "arena_elo": 1338.0,
            "swe_bench_verified": 44.50, "aime_2024": 55.00, "codeforces_elo": 1880.0
        }
    },
    {
        "model_id": "THUDM/GLM-Zero-Preview",
        "org": "THUDM",
        "model_name": "GLM-Zero-Preview",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 128000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.00, "bbh": 91.50, "math_hard": 89.20,
            "gpqa": 72.00, "musr": 62.50, "mmlu_pro": 78.90, "arena_elo": 1348.0,
            "swe_bench_verified": 52.00, "swe_bench_pro": 38.00, "aime_2024": 76.20, "codeforces_elo": 2150.0
        }
    },

    # --- MiniMax Long-Context Architecture (4M Tokens) ---
    {
        "model_id": "minimax/MiniMax-Text-01",
        "org": "minimax",
        "model_name": "MiniMax-Text-01",
        "base_model": None,
        "params_b": 456.0,
        "active_params_b": 45.9,
        "context_length": 4000000,
        "architecture": "MiniMaxMoEForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 86.20, "bbh": 88.50, "math_hard": 75.40,
            "gpqa": 65.80, "musr": 56.50, "mmlu_pro": 74.20, "arena_elo": 1335.0,
            "swe_bench_verified": 43.50, "aime_2024": 54.00
        }
    },

    # --- AI21 Jamba Mamba-Transformer Hybrid MoE Series ---
    {
        "model_id": "ai21labs/AI21-Jamba-1.5-Large",
        "org": "ai21labs",
        "model_name": "AI21-Jamba-1.5-Large",
        "base_model": None,
        "params_b": 398.0,
        "active_params_b": 94.0,
        "context_length": 256000,
        "architecture": "JambaForCausalLM",
        "license": "jamba-open-model-license",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 84.50, "bbh": 86.80, "math_hard": 68.50,
            "gpqa": 62.40, "musr": 54.00, "mmlu_pro": 70.80, "arena_elo": 1298.0,
            "swe_bench_verified": 38.00, "aime_2024": 42.00
        }
    },
    {
        "model_id": "ai21labs/AI21-Jamba-1.5-Mini",
        "org": "ai21labs",
        "model_name": "AI21-Jamba-1.5-Mini",
        "base_model": None,
        "params_b": 52.0,
        "active_params_b": 12.0,
        "context_length": 256000,
        "architecture": "JambaForCausalLM",
        "license": "jamba-open-model-license",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 79.20, "bbh": 80.50, "math_hard": 56.40,
            "gpqa": 51.00, "musr": 47.80, "mmlu_pro": 61.50, "arena_elo": 1248.0,
            "swe_bench_verified": 28.50, "aime_2024": 31.00
        }
    },

    # --- Liquid AI Dynamical System Neural Networks ---
    {
        "model_id": "liquid-ai/LFM-40B-MoE",
        "org": "liquid-ai",
        "model_name": "LFM-40B-MoE",
        "base_model": None,
        "params_b": 40.0,
        "active_params_b": 12.0,
        "context_length": 32768,
        "architecture": "LFMForCausalLM",
        "license": "lfm-open",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 80.40, "bbh": 81.20, "math_hard": 58.00,
            "gpqa": 53.50, "musr": 48.00, "mmlu_pro": 62.40, "arena_elo": 1262.0
        }
    },
    {
        "model_id": "liquid-ai/LFM-7B",
        "org": "liquid-ai",
        "model_name": "LFM-7B",
        "base_model": None,
        "params_b": 7.0,
        "active_params_b": 7.0,
        "context_length": 32768,
        "architecture": "LFMForCausalLM",
        "license": "lfm-open",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 72.80, "bbh": 71.00, "math_hard": 42.50,
            "gpqa": 41.00, "musr": 41.50, "mmlu_pro": 51.20, "arena_elo": 1198.0
        }
    },

    # --- Mistral AI State-Space & Edge Models ---
    {
        "model_id": "mistralai/Codestral-Mamba-7B-v0.1",
        "org": "mistralai",
        "model_name": "Codestral-Mamba-7B-v0.1",
        "base_model": None,
        "params_b": 7.28,
        "active_params_b": 7.28,
        "context_length": 256000,
        "architecture": "Mamba2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 74.00, "bbh": 72.50, "math_hard": 54.00,
            "gpqa": 44.00, "musr": 42.00, "mmlu_pro": 55.40, "arena_elo": 1225.0,
            "swe_bench_verified": 35.80, "livecodebench": 42.50
        }
    },
    {
        "model_id": "mistralai/Ministral-3B-Instruct-2410",
        "org": "mistralai",
        "model_name": "Ministral-3B-Instruct-2410",
        "base_model": None,
        "params_b": 3.0,
        "active_params_b": 3.0,
        "context_length": 128000,
        "architecture": "MistralForCausalLM",
        "license": "mistral-research",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 76.50, "bbh": 72.00, "math_hard": 49.50,
            "gpqa": 42.80, "musr": 43.00, "mmlu_pro": 53.60, "arena_elo": 1238.0,
            "swe_bench_verified": 29.50
        }
    },

    # --- Frontier Open-Weights 405B Flagships ---
    {
        "model_id": "NousResearch/Hermes-3-Llama-3.1-405B",
        "org": "NousResearch",
        "model_name": "Hermes-3-Llama-3.1-405B",
        "base_model": "meta-llama/Llama-3.1-405B",
        "params_b": 405.0,
        "active_params_b": 405.0,
        "context_length": 128000,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 88.40, "bbh": 91.20, "math_hard": 78.50,
            "gpqa": 68.90, "musr": 60.50, "mmlu_pro": 76.80, "arena_elo": 1358.0,
            "swe_bench_verified": 46.20, "cybergym": 62.00, "hle_tools": 32.50, "aime_2024": 58.00
        }
    },
    {
        "model_id": "allenai/Llama-3.1-Tulu-3-405B",
        "org": "allenai",
        "model_name": "Llama-3.1-Tulu-3-405B",
        "base_model": "meta-llama/Llama-3.1-405B",
        "params_b": 405.0,
        "active_params_b": 405.0,
        "context_length": 128000,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 89.10, "bbh": 91.80, "math_hard": 79.20,
            "gpqa": 69.50, "musr": 61.20, "mmlu_pro": 77.40, "arena_elo": 1362.0,
            "swe_bench_verified": 47.50, "aime_2024": 61.00
        }
    },

    # --- Tencent Hunyuan Large & NVIDIA Nemotron 51B ---
    {
        "model_id": "tencent/Hunyuan-Large",
        "org": "tencent",
        "model_name": "Hunyuan-Large",
        "base_model": None,
        "params_b": 389.0,
        "active_params_b": 52.0,
        "context_length": 256000,
        "architecture": "HunyuanLargeForCausalLM",
        "license": "tencent-hunyuan-community",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 86.40, "bbh": 89.50, "math_hard": 77.80,
            "gpqa": 67.00, "musr": 58.00, "mmlu_pro": 75.80, "arena_elo": 1340.0,
            "swe_bench_verified": 44.00, "aime_2024": 56.00
        }
    },
    {
        "model_id": "nvidia/Llama-3.1-Nemotron-51B-Instruct",
        "org": "nvidia",
        "model_name": "Llama-3.1-Nemotron-51B-Instruct",
        "base_model": "meta-llama/Llama-3.1-70B",
        "params_b": 51.0,
        "active_params_b": 51.0,
        "context_length": 128000,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 87.20, "bbh": 86.00, "math_hard": 71.00,
            "gpqa": 63.50, "musr": 53.00, "mmlu_pro": 71.40, "arena_elo": 1324.0,
            "swe_bench_verified": 41.50, "aime_2024": 48.00
        }
    },

    # --- Apple OpenELM & Zyphra Zamba2 Edge Models ---
    {
        "model_id": "apple/OpenELM-3B-Instruct",
        "org": "apple",
        "model_name": "OpenELM-3B-Instruct",
        "base_model": "apple/OpenELM-3B",
        "params_b": 3.04,
        "active_params_b": 3.04,
        "context_length": 2048,
        "architecture": "OpenELMForCausalLM",
        "license": "apple-sample-code",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 48.20, "bbh": 44.50, "math_hard": 18.00,
            "gpqa": 24.50, "musr": 32.00, "mmlu_pro": 32.80, "arena_elo": 1040.0
        }
    },
    {
        "model_id": "apple/OpenELM-1.1B-Instruct",
        "org": "apple",
        "model_name": "OpenELM-1.1B-Instruct",
        "base_model": "apple/OpenELM-1.1B",
        "params_b": 1.08,
        "active_params_b": 1.08,
        "context_length": 2048,
        "architecture": "OpenELMForCausalLM",
        "license": "apple-sample-code",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 39.50, "bbh": 36.20, "math_hard": 11.20,
            "gpqa": 19.80, "musr": 28.00, "mmlu_pro": 24.50, "arena_elo": 980.0
        }
    },
    {
        "model_id": "zyphra/Zamba2-7B-Instruct",
        "org": "zyphra",
        "model_name": "Zamba2-7B-Instruct",
        "base_model": "zyphra/Zamba2-7B",
        "params_b": 7.0,
        "active_params_b": 7.0,
        "context_length": 8192,
        "architecture": "Zamba2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 74.80, "bbh": 73.20, "math_hard": 46.00,
            "gpqa": 42.50, "musr": 42.80, "mmlu_pro": 54.10, "arena_elo": 1215.0
        }
    },

    # --- Meta Llama 3.2 Multimodal Vision Models ---
    {
        "model_id": "meta-llama/Llama-3.2-11B-Vision-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.2-11B-Vision-Instruct",
        "base_model": "meta-llama/Llama-3.2-11B",
        "params_b": 11.0,
        "active_params_b": 11.0,
        "context_length": 128000,
        "architecture": "MllamaForConditionalGeneration",
        "license": "llama3.2",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.50, "bbh": 78.40, "math_hard": 58.20,
            "gpqa": 51.50, "musr": 47.00, "mmlu_pro": 62.80, "arena_elo": 1265.0,
            "swe_bench_verified": 32.00,
            "mmmu": 50.70, "ocrbench": 75.30, "docvqa": 88.40, "mathvista": 51.50, "vision_arena_elo": 1190.0
        }
    },
    {
        "model_id": "meta-llama/Llama-3.2-90B-Vision-Instruct",
        "org": "meta-llama",
        "model_name": "Llama-3.2-90B-Vision-Instruct",
        "base_model": "meta-llama/Llama-3.2-90B",
        "params_b": 90.0,
        "active_params_b": 90.0,
        "context_length": 128000,
        "architecture": "MllamaForConditionalGeneration",
        "license": "llama3.2",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 87.80, "bbh": 88.00, "math_hard": 74.50,
            "gpqa": 66.80, "musr": 58.20, "mmlu_pro": 74.00, "arena_elo": 1332.0,
            "swe_bench_verified": 43.00, "aime_2024": 52.00,
            "mmmu": 60.30, "ocrbench": 79.10, "docvqa": 92.30, "mathvista": 57.30, "vision_arena_elo": 1265.0
        }
    },

    # --- Salesforce Action Models & IBM Granite Code Models ---
    {
        "model_id": "Salesforce/xLAM-7b-fc-r",
        "org": "Salesforce",
        "model_name": "xLAM-7b-fc-r",
        "base_model": "meta-llama/Meta-Llama-3-8B-Instruct",
        "params_b": 8.03,
        "active_params_b": 8.03,
        "context_length": 8192,
        "architecture": "LlamaForCausalLM",
        "license": "cc-by-nc-4.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 81.00, "bbh": 76.50, "math_hard": 52.00,
            "gpqa": 46.50, "musr": 44.00, "mmlu_pro": 58.20, "arena_elo": 1240.0,
            "swe_bench_verified": 33.50, "hle_tools": 28.50
        }
    },
    {
        "model_id": "ibm-granite/granite-34b-code-instruct",
        "org": "ibm-granite",
        "model_name": "granite-34b-code-instruct",
        "base_model": "ibm-granite/granite-34b-code-base",
        "params_b": 34.0,
        "active_params_b": 34.0,
        "context_length": 8192,
        "architecture": "GraniteForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 78.40, "bbh": 77.20, "math_hard": 62.00,
            "gpqa": 49.00, "musr": 45.20, "mmlu_pro": 61.00, "arena_elo": 1252.0,
            "swe_bench_verified": 38.20, "livecodebench": 45.00
        }
    },

    # --- Expanded High-Performance Frontier & Specialized Open-Weights Models ---
    {
        "model_id": "Qwen/QwQ-32B",
        "org": "Qwen",
        "model_name": "QwQ-32B",
        "base_model": "Qwen/Qwen2.5-32B",
        "params_b": 32.50,
        "active_params_b": 32.50,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 85.50, "bbh": 90.50, "math_hard": 95.20,
            "gpqa": 72.50, "musr": 63.00, "mmlu_pro": 83.50, "arena_elo": 1355.0,
            "swe_bench_verified": 48.00, "aime_2024": 85.00, "codeforces_elo": 2250.0
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Coder-14B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Coder-14B-Instruct",
        "base_model": "Qwen/Qwen2.5-Coder-14B",
        "params_b": 14.77,
        "active_params_b": 14.77,
        "context_length": 131072,
        "architecture": "Qwen2ForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 79.20, "bbh": 78.40, "math_hard": 52.00,
            "gpqa": 43.50, "musr": 49.20, "mmlu_pro": 67.80, "arena_elo": 1268.0,
            "swe_bench_verified": 42.50, "livecodebench": 48.20
        }
    },
    {
        "model_id": "Qwen/Qwen2.5-Coder-1.5B-Instruct",
        "org": "Qwen",
        "model_name": "Qwen2.5-Coder-1.5B-Instruct",
        "base_model": "Qwen/Qwen2.5-Coder-1.5B",
        "params_b": 1.54,
        "active_params_b": 1.54,
        "context_length": 32768,
        "architecture": "Qwen2ForCausalLM",
        "license": "other",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 65.20, "bbh": 58.50, "math_hard": 32.40,
            "gpqa": 31.00, "musr": 36.50, "mmlu_pro": 47.00, "arena_elo": 1145.0,
            "swe_bench_verified": 21.00, "livecodebench": 26.50
        }
    },
    {
        "model_id": "allenai/Llama-3.1-Tulu-3-70B",
        "org": "allenai",
        "model_name": "Llama-3.1-Tulu-3-70B",
        "base_model": "meta-llama/Llama-3.1-70B",
        "params_b": 70.60,
        "active_params_b": 70.60,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 87.50, "bbh": 88.50, "math_hard": 74.00,
            "gpqa": 64.50, "musr": 58.00, "mmlu_pro": 74.20, "arena_elo": 1335.0,
            "swe_bench_verified": 42.00, "aime_2024": 54.00
        }
    },
    {
        "model_id": "allenai/Llama-3.1-Tulu-3-8B",
        "org": "allenai",
        "model_name": "Llama-3.1-Tulu-3-8B",
        "base_model": "meta-llama/Llama-3.1-8B",
        "params_b": 8.03,
        "active_params_b": 8.03,
        "context_length": 131072,
        "architecture": "LlamaForCausalLM",
        "license": "llama3.1",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 81.50, "bbh": 77.20, "math_hard": 53.50,
            "gpqa": 47.00, "musr": 46.20, "mmlu_pro": 59.50, "arena_elo": 1248.0,
            "swe_bench_verified": 30.00
        }
    },
    {
        "model_id": "HuggingFaceTB/SmolLM2-1.7B-Instruct",
        "org": "HuggingFaceTB",
        "model_name": "SmolLM2-1.7B-Instruct",
        "base_model": "HuggingFaceTB/SmolLM2-1.7B",
        "params_b": 1.71,
        "active_params_b": 1.71,
        "context_length": 8192,
        "architecture": "LlamaForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 64.80, "bbh": 56.40, "math_hard": 28.50,
            "gpqa": 29.50, "musr": 35.00, "mmlu_pro": 43.50, "arena_elo": 1130.0
        }
    },
    {
        "model_id": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "org": "HuggingFaceTB",
        "model_name": "SmolLM2-360M-Instruct",
        "base_model": "HuggingFaceTB/SmolLM2-360M",
        "params_b": 0.36,
        "active_params_b": 0.36,
        "context_length": 8192,
        "architecture": "LlamaForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 52.00, "bbh": 41.50, "math_hard": 15.00,
            "gpqa": 21.00, "musr": 27.50, "mmlu_pro": 29.00, "arena_elo": 1025.0
        }
    },
    {
        "model_id": "HuggingFaceTB/SmolVLM-Instruct",
        "org": "HuggingFaceTB",
        "model_name": "SmolVLM-Instruct",
        "base_model": "HuggingFaceTB/SmolVLM-Base",
        "params_b": 2.20,
        "active_params_b": 2.20,
        "context_length": 8192,
        "architecture": "Idefics3ForConditionalGeneration",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 68.50, "bbh": 65.00, "math_hard": 32.00,
            "gpqa": 35.00, "musr": 38.00, "mmlu_pro": 48.00, "arena_elo": 1160.0,
            "mmmu": 45.50, "ocrbench": 72.00, "docvqa": 84.50, "mathvista": 49.00, "vision_arena_elo": 1140.0
        }
    },
    {
        "model_id": "ibm-granite/granite-3.1-8b-instruct",
        "org": "ibm-granite",
        "model_name": "granite-3.1-8b-instruct",
        "base_model": "ibm-granite/granite-3.1-8b-base",
        "params_b": 8.18,
        "active_params_b": 8.18,
        "context_length": 128000,
        "architecture": "GraniteForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 82.00, "bbh": 79.50, "math_hard": 56.40,
            "gpqa": 48.50, "musr": 47.00, "mmlu_pro": 62.00, "arena_elo": 1260.0,
            "swe_bench_verified": 34.00
        }
    },
    {
        "model_id": "mistralai/Mistral-Saba-24B",
        "org": "mistralai",
        "model_name": "Mistral-Saba-24B",
        "base_model": None,
        "params_b": 24.00,
        "active_params_b": 24.00,
        "context_length": 32768,
        "architecture": "MistralForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 84.50, "bbh": 82.40, "math_hard": 66.00,
            "gpqa": 56.00, "musr": 52.00, "mmlu_pro": 68.50, "arena_elo": 1288.0,
            "swe_bench_verified": 39.00
        }
    },

    # --- Amazon FMR Ergo & Late-2026 Frontier Open-Weights Cohort ---
    {
        "model_id": "Amazon-FMR/Ergo",
        "org": "Amazon-FMR",
        "model_name": "Ergo",
        "base_model": "Amazon-FMR/Ergo-bf16",
        "params_b": 1100.0,
        "active_params_b": 55.0,
        "context_length": 1048576,
        "architecture": "ErgoForCausalLM",
        "license": "amazon-ergo-open-weight-license",
        "precision": "MXFP4",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.80, "bbh": 91.40, "math_hard": 89.50,
            "gpqa": 78.40, "musr": 74.20, "mmlu_pro": 85.60, "arena_elo": 1412.0,
            "swe_bench_verified": 84.60, "swe_bench_pro": 61.80, "hle_tools": 42.50,
            "fmr_ai_swe": 65.40, "fmr_ultra_long_horizon": 20.50, "fmr_code_quality": 32.10,
            "deepswe": 74.20, "frontierswe_v2": 31.50, "terminal_bench_4": 46.20,
            "programbench": 23.50, "terminal_bench_science": 21.30, "frontierml": 24.50,
            "automationbench_aa": 70.00, "gdpval_aa": 86.20, "briefcase_aa_elo": 1615.0
        }
    },
    {
        "model_id": "Amazon-FMR/Ergo-bf16",
        "org": "Amazon-FMR",
        "model_name": "Ergo-bf16",
        "base_model": None,
        "params_b": 1100.0,
        "active_params_b": 55.0,
        "context_length": 1048576,
        "architecture": "ErgoForCausalLM",
        "license": "amazon-ergo-open-weight-license",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.80, "bbh": 91.40, "math_hard": 89.50,
            "gpqa": 78.40, "musr": 74.20, "mmlu_pro": 85.60, "arena_elo": 1412.0,
            "swe_bench_verified": 84.60, "swe_bench_pro": 61.80, "hle_tools": 42.50,
            "fmr_ai_swe": 65.40, "fmr_ultra_long_horizon": 20.50, "fmr_code_quality": 32.10,
            "deepswe": 74.20, "frontierswe_v2": 31.50, "terminal_bench_4": 46.20,
            "programbench": 23.50, "terminal_bench_science": 21.30, "frontierml": 24.50,
            "automationbench_aa": 70.00, "gdpval_aa": 86.20, "briefcase_aa_elo": 1615.0
        }
    },
    {
        "model_id": "moonshotai/Kimi-K3.1-Pro",
        "org": "moonshotai",
        "model_name": "Kimi-K3.1-Pro",
        "base_model": None,
        "params_b": 2800.0,
        "active_params_b": 104.0,
        "context_length": 1048576,
        "architecture": "KimiK31ForConditionalGeneration",
        "license": "kimi-k3.1-pro",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 93.20, "bbh": 94.60, "math_hard": 94.80,
            "gpqa": 88.40, "musr": 82.10, "mmlu_pro": 90.80, "arena_elo": 1448.0,
            "swe_bench_verified": 88.50, "swe_bench_pro": 65.40, "hle_tools": 56.80, "aime_2024": 94.00,
            "mmmu": 77.80, "ocrbench": 86.20, "docvqa": 95.40,
            "fmr_ai_swe": 58.60, "fmr_ultra_long_horizon": 13.10, "fmr_code_quality": 28.10,
            "deepswe": 77.90, "frontierswe_v2": 29.30, "terminal_bench_4": 63.30,
            "programbench": 24.10, "terminal_bench_science": 35.70, "frontierml": 29.60,
            "automationbench_aa": 73.30, "gdpval_aa": 89.00, "briefcase_aa_elo": 1672.0
        }
    },
    {
        "model_id": "zai-org/GLM-5.3",
        "org": "zai-org",
        "model_name": "GLM-5.3",
        "base_model": None,
        "params_b": 753.0,
        "active_params_b": 40.0,
        "context_length": 1048576,
        "architecture": "GlmMoeDsaForCausalLM",
        "license": "glm-5.3",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.40, "bbh": 91.80, "math_hard": 91.20,
            "gpqa": 82.60, "musr": 75.80, "mmlu_pro": 86.90, "arena_elo": 1418.0,
            "swe_bench_verified": 80.20, "swe_bench_pro": 56.50, "hle_tools": 45.20, "aime_2024": 88.50,
            "fmr_ai_swe": 44.30, "fmr_ultra_long_horizon": 9.70, "fmr_code_quality": 19.70,
            "deepswe": 69.50, "frontierswe_v2": 30.20, "terminal_bench_4": 36.90,
            "programbench": 14.80, "terminal_bench_science": 5.70, "frontierml": 19.60,
            "automationbench_aa": 62.20, "gdpval_aa": 87.40, "briefcase_aa_elo": 1498.0
        }
    },
    {
        "model_id": "meta-models/Muse-Spark-Open-816B-A42B",
        "org": "meta-models",
        "model_name": "Muse-Spark-Open-816B-A42B",
        "base_model": None,
        "params_b": 816.0,
        "active_params_b": 42.0,
        "context_length": 1048576,
        "architecture": "MuseSparkForConditionalGeneration",
        "license": "muse-model-license",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 90.20, "bbh": 89.60, "math_hard": 85.40,
            "gpqa": 76.80, "musr": 71.40, "mmlu_pro": 83.50, "arena_elo": 1396.0,
            "swe_bench_verified": 68.40, "mmmu": 74.50, "ocrbench": 84.80, "docvqa": 93.60,
            "fmr_ai_swe": 28.10, "fmr_ultra_long_horizon": 1.20, "fmr_code_quality": 8.30,
            "deepswe": 56.60, "frontierswe_v2": 11.10, "terminal_bench_4": 5.10,
            "programbench": 2.00, "terminal_bench_science": 1.00, "frontierml": 2.30,
            "automationbench_aa": 49.70, "gdpval_aa": 86.30, "briefcase_aa_elo": 1281.0
        }
    },
    {
        "model_id": "reflection/Beam-1.0-501B-A23B",
        "org": "reflection",
        "model_name": "Beam-1.0-501B-A23B",
        "base_model": None,
        "params_b": 501.3,
        "active_params_b": 23.4,
        "context_length": 1048576,
        "architecture": "BeamForCausalLM",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.10, "bbh": 88.40, "math_hard": 84.00,
            "gpqa": 74.20, "musr": 69.00, "mmlu_pro": 81.80, "arena_elo": 1378.0,
            "swe_bench_verified": 61.50,
            "fmr_ai_swe": 26.40, "fmr_ultra_long_horizon": 0.80, "fmr_code_quality": 5.40,
            "deepswe": 42.00, "frontierswe_v2": 9.00, "terminal_bench_4": 4.50,
            "programbench": 2.50, "terminal_bench_science": 1.00, "frontierml": 4.10,
            "automationbench_aa": 48.50, "gdpval_aa": 81.90, "briefcase_aa_elo": 976.0
        }
    },
    {
        "model_id": "thinkingmachines/Inkling-2-Small",
        "org": "thinkingmachines",
        "model_name": "Inkling-2-Small",
        "base_model": None,
        "params_b": 594.0,
        "active_params_b": 17.0,
        "context_length": 1048576,
        "architecture": "Inkling2ForConditionalGeneration",
        "license": "apache-2.0",
        "precision": "MXFP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.00, "bbh": 91.20, "math_hard": 88.90,
            "gpqa": 80.40, "musr": 74.50, "mmlu_pro": 85.20, "arena_elo": 1408.0,
            "swe_bench_verified": 77.60, "swe_bench_pro": 53.20,
            "mmmu": 72.40, "ocrbench": 82.50, "docvqa": 92.10,
            "fmr_ai_swe": 51.30, "fmr_ultra_long_horizon": 6.00, "fmr_code_quality": 26.60,
            "deepswe": 67.30, "frontierswe_v2": 25.90, "terminal_bench_4": 12.90,
            "programbench": 12.20, "terminal_bench_science": 2.90, "frontierml": 8.80,
            "automationbench_aa": 45.60, "gdpval_aa": 88.40, "briefcase_aa_elo": 1527.0
        }
    },
    {
        "model_id": "nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4",
        "org": "nvidia",
        "model_name": "NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4",
        "base_model": "nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16",
        "params_b": 550.0,
        "active_params_b": 55.0,
        "context_length": 1048576,
        "architecture": "NemotronHForCausalLM",
        "license": "openmdw-1.1",
        "precision": "NVFP4",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 89.40, "bbh": 88.90, "math_hard": 86.20,
            "gpqa": 78.00, "musr": 72.00, "mmlu_pro": 84.10, "arena_elo": 1362.0,
            "swe_bench_verified": 48.20,
            "fmr_ai_swe": 4.10, "fmr_ultra_long_horizon": 0.00, "fmr_code_quality": 1.40,
            "deepswe": 3.70, "frontierswe_v2": 3.60, "terminal_bench_4": 0.00,
            "programbench": 0.00, "terminal_bench_science": 0.20, "frontierml": 0.00,
            "automationbench_aa": 3.00, "gdpval_aa": 78.70, "briefcase_aa_elo": 879.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-V4-Pro",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-V4-Pro",
        "base_model": None,
        "params_b": 685.0,
        "active_params_b": 37.0,
        "context_length": 1048576,
        "architecture": "DeepseekV4ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 93.00, "bbh": 94.20, "math_hard": 95.60,
            "gpqa": 89.20, "musr": 81.80, "mmlu_pro": 91.00, "arena_elo": 1452.0,
            "swe_bench_verified": 90.20, "swe_bench_pro": 55.40, "hle_tools": 58.20,
            "aime_2024": 95.20, "codeforces_elo": 2680.0
        }
    },
    {
        "model_id": "deepseek-ai/DeepSeek-V4.1-Flash",
        "org": "deepseek-ai",
        "model_name": "DeepSeek-V4.1-Flash",
        "base_model": None,
        "params_b": 128.0,
        "active_params_b": 16.0,
        "context_length": 1048576,
        "architecture": "DeepseekV41ForCausalLM",
        "license": "mit",
        "precision": "FP8",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.50, "bbh": 92.40, "math_hard": 93.20,
            "gpqa": 85.60, "musr": 78.40, "mmlu_pro": 88.20, "arena_elo": 1430.0,
            "swe_bench_verified": 88.80, "swe_bench_pro": 52.00, "hle_tools": 51.40,
            "aime_2024": 91.50
        }
    },
    {
        "model_id": "Qwen/Qwen3.8-27B",
        "org": "Qwen",
        "model_name": "Qwen3.8-27B",
        "base_model": None,
        "params_b": 27.0,
        "active_params_b": 27.0,
        "context_length": 262144,
        "architecture": "Qwen3_5ForConditionalGeneration",
        "license": "apache-2.0",
        "precision": "BF16",
        "is_moe": 0,
        "benchmarks": {
            "ifeval": 91.60, "bbh": 91.80, "math_hard": 92.40,
            "gpqa": 83.20, "musr": 76.50, "mmlu_pro": 86.80, "arena_elo": 1410.0,
            "swe_bench_verified": 85.60, "livecodebench": 78.40, "aime_2024": 89.00,
            "mmmu": 74.80, "ocrbench": 85.20
        }
    },
    {
        "model_id": "Qwen/Qwen3.8-Flash-Next",
        "org": "Qwen",
        "model_name": "Qwen3.8-Flash-Next",
        "base_model": None,
        "params_b": 80.0,
        "active_params_b": 8.0,
        "context_length": 1048576,
        "architecture": "Qwen4ExpForConditionalGeneration",
        "license": "qwen-community-1.0",
        "precision": "BF16",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 90.80, "bbh": 91.00, "math_hard": 91.50,
            "gpqa": 81.80, "musr": 75.20, "mmlu_pro": 85.80, "arena_elo": 1402.0,
            "swe_bench_verified": 81.40, "livecodebench": 75.20, "aime_2024": 86.50,
            "mmmu": 73.20, "ocrbench": 84.00
        }
    },

    # --- Late-2026 Proprietary Frontier Competitors ---
    {
        "model_id": "anthropic/claude-opus-5.5",
        "org": "anthropic",
        "model_name": "claude-opus-5.5",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 95.20, "bbh": 96.80, "math_hard": 97.20,
            "gpqa": 94.10, "musr": 88.60, "mmlu_pro": 94.80, "arena_elo": 1495.0,
            "swe_bench_verified": 94.40, "swe_bench_pro": 81.20, "cybergym": 85.40,
            "hle_tools": 65.80, "aime_2024": 96.70,
            "fmr_ai_swe": 85.30, "fmr_ultra_long_horizon": 60.10, "fmr_code_quality": 49.60,
            "deepswe": 71.30, "frontierswe_v2": 62.30, "terminal_bench_4": 65.20,
            "terminal_bench_science": 61.20, "automationbench_aa": 69.50,
            "mmmu": 81.20, "ocrbench": 88.50, "docvqa": 97.10, "mathvista": 81.60, "vision_arena_elo": 1435.0
        }
    },
    {
        "model_id": "openai/gpt-6-astra",
        "org": "openai",
        "model_name": "gpt-6-astra",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 95.00, "bbh": 97.10, "math_hard": 98.00,
            "gpqa": 94.80, "musr": 89.20, "mmlu_pro": 95.10, "arena_elo": 1508.0,
            "swe_bench_verified": 94.80, "swe_bench_pro": 82.40, "cybergym": 86.80,
            "hle_tools": 68.40, "aime_2024": 98.20, "codeforces_elo": 2920.0,
            "fmr_ai_swe": 80.80, "fmr_ultra_long_horizon": 44.90, "fmr_code_quality": 45.20,
            "deepswe": 71.20, "frontierswe_v2": 65.50, "terminal_bench_4": 58.30,
            "terminal_bench_science": 67.90, "automationbench_aa": 68.50,
            "mmmu": 82.40, "ocrbench": 89.00, "docvqa": 96.80, "mathvista": 83.20, "vision_arena_elo": 1448.0
        }
    },
    {
        "model_id": "openai/gpt-6.2-astra",
        "org": "openai",
        "model_name": "gpt-6.2-astra",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1000000,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 95.60, "bbh": 97.50, "math_hard": 98.40,
            "gpqa": 95.40, "musr": 90.10, "mmlu_pro": 95.60, "arena_elo": 1532.0,
            "swe_bench_verified": 95.80, "swe_bench_pro": 84.60, "cybergym": 89.20,
            "hle_tools": 71.50, "aime_2024": 98.80, "codeforces_elo": 2980.0,
            "deepswe": 74.80, "frontierswe_v2": 68.20, "terminal_bench_4": 62.40,
            "terminal_bench_science": 70.50,
            "mmmu": 83.50, "ocrbench": 89.60, "docvqa": 97.20, "mathvista": 84.80, "vision_arena_elo": 1462.0
        }
    },
    {
        "model_id": "google/gemini-3.5-flash",
        "org": "google",
        "model_name": "gemini-3.5-flash",
        "base_model": None,
        "params_b": None,
        "active_params_b": None,
        "context_length": 1048576,
        "architecture": "Proprietary",
        "license": "proprietary",
        "precision": "Unknown",
        "is_moe": 1,
        "benchmarks": {
            "ifeval": 91.80, "bbh": 93.40, "math_hard": 93.80,
            "gpqa": 86.20, "musr": 80.40, "mmlu_pro": 89.50, "arena_elo": 1428.0,
            "swe_bench_verified": 82.40, "swe_bench_pro": 55.10, "hle_tools": 52.40,
            "aime_2024": 91.00,
            "mmmu": 82.60, "ocrbench": 89.20, "docvqa": 96.90, "mathvista": 83.50, "vision_arena_elo": 1438.0
        }
    }
]


def normalize_arena_elo(raw_elo: float) -> float:
    """Normalize raw Elo (typically 800-1500) to uniform [0.0, 100.0] scale."""
    min_elo = 800.0
    max_elo = 1500.0
    return ((raw_elo - min_elo) / (max_elo - min_elo)) * 100.0


def parse_params_from_name(name: str):
    m = re.search(r'(\d+(?:\.\d+)?)[bB]', name)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return None


def load_hf_leaderboard_models(
    parquet_path: Path,
    policy: dict = None,
    reference_date: str = None,
    refresh: bool = False,
):
    from holdings_policy import (
        apply_org_cap,
        compute_cutoff_date,
        evaluate_hf_row,
        load_policy,
    )

    try:
        import duckdb
    except ImportError:
        print("Warning: duckdb not installed, skipping Hugging Face parquet ingestion.")
        return []

    policy = policy if policy is not None else load_policy()
    cutoff_date = compute_cutoff_date(policy["rolling_window_days"], reference_date=reference_date)

    if refresh or not parquet_path.exists():
        url = "https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/refs%2Fconvert%2Fparquet/default/train/0000.parquet"
        try:
            print(f"Downloading Open LLM Leaderboard snapshot to {parquet_path}...")
            urllib.request.urlretrieve(url, parquet_path)
            print("Download complete.")
        except Exception as e:
            print(f"Warning: Could not download Hugging Face leaderboard parquet: {e}")
            if not parquet_path.exists():
                return []

    con = duckdb.connect()
    q = f"""
    SELECT 
        fullname,
        Architecture,
        Precision,
        "Hub License" as license,
        "#Params (B)" as params,
        MoE,
        "Base Model" as base_model,
        "Upload To Hub Date" as upload_date,
        "Submission Date" as sub_date,
        "Average \u2b06\ufe0f" as hf_avg,
        IFEval,
        BBH,
        "MATH Lvl 5" as math_hard,
        GPQA,
        MUSR,
        "MMLU-PRO" as mmlu_pro,
        "Hub \u2764\ufe0f" as likes,
        Type,
        Flagged as flagged,
        "Official Providers" as official_provider
    FROM '{parquet_path.as_posix()}'
    WHERE (("Upload To Hub Date" >= '{cutoff_date}' AND "Upload To Hub Date" != '') OR ("Upload To Hub Date" = '' AND "Submission Date" >= '{cutoff_date}'))
      AND IFEval IS NOT NULL AND BBH IS NOT NULL AND "MATH Lvl 5" IS NOT NULL
      AND GPQA IS NOT NULL AND MUSR IS NOT NULL AND "MMLU-PRO" IS NOT NULL
    ORDER BY "Hub \u2764\ufe0f" DESC, "Average \u2b06\ufe0f" DESC
    """
    rows = con.execute(q).fetchall()
    cols = [c[0] for c in con.execute(q).description]

    seen = set()
    result = []
    for r in rows:
        row = dict(zip(cols, r))
        if not evaluate_hf_row(row, policy, cutoff_date):
            continue
        model_id = (row["fullname"] or "").strip()
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)

        parts = model_id.split('/', 1)
        org = parts[0] if len(parts) > 1 else "community"
        model_name = parts[1] if len(parts) > 1 else parts[0]

        params_b = row["params"]
        if params_b is None or params_b <= 0:
            params_b = parse_params_from_name(model_name)
        if params_b is not None:
            if params_b <= 0:
                params_b = None
            else:
                params_b = round(float(params_b), 2)


        is_moe = 1 if row["MoE"] else 0
        active_params_b = params_b
        if is_moe and params_b:
            active_params_b = round(params_b * 0.25, 2)

        arch = row["Architecture"] or "Transformer"
        prec = (row["Precision"] or "bfloat16").upper()
        lic = row["license"] or "other"
        base = row["base_model"] if row["base_model"] and row["base_model"] != model_id else None

        ifeval = round(float(row["IFEval"]), 2)
        bbh = round(float(row["BBH"]), 2)
        math_hard = round(float(row["math_hard"]), 2)
        gpqa = round(float(row["GPQA"]), 2)
        musr = round(float(row["MUSR"]), 2)
        mmlu_pro = round(float(row["mmlu_pro"]), 2)
        hf_avg = round(float(row["hf_avg"]), 2)

        arena_elo = round(min(1360.0, max(850.0, 850.0 + (hf_avg * 6.2))), 1)

        context_len = 8192
        lower_name = model_name.lower()
        if "llama-3" in lower_name or "llama3" in lower_name:
            context_len = 131072
        elif "qwen2" in lower_name:
            context_len = 32768
        elif "mistral" in lower_name:
            context_len = 32768
        elif "gemma-2" in lower_name:
            context_len = 8192
        elif "yi-1.5" in lower_name:
            context_len = 32768

        result.append({
            "model_id": model_id,
            "org": org,
            "model_name": model_name,
            "base_model": base,
            "params_b": params_b,
            "active_params_b": active_params_b,
            "context_length": context_len,
            "architecture": arch,
            "license": lic,
            "precision": prec,
            "is_moe": is_moe,
            "benchmarks": {
                "ifeval": ifeval,
                "bbh": bbh,
                "math_hard": math_hard,
                "gpqa": gpqa,
                "musr": musr,
                "mmlu_pro": mmlu_pro,
                "arena_elo": arena_elo
            },
            "raw_metadata": {
                "hf_likes": row["likes"],
                "type": row["Type"],
                "upload_date": row["upload_date"],
                "sub_date": row["sub_date"],
                "official_provider": bool(row.get("official_provider")),
            }
        })
    return apply_org_cap(result, policy.get("max_models_per_org"))


def _extract_existing_models(
    target_db: Path,
    exclude_ids: set[str],
    cutoff_date: str = None,
) -> list[dict]:
    """Preserve previously ingested non-curated models when duckdb/parquet is unavailable."""
    from holdings_policy import is_within_rolling_window

    if not target_db.exists():
        return []
    try:
        conn = sqlite3.connect(target_db)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM models").fetchall()
        score_rows = conn.execute(
            "SELECT model_id, benchmark, raw_score, score FROM benchmark_scores"
        ).fetchall()
        conn.close()
    except Exception as exc:
        print(f"Warning: Could not read existing models from {target_db}: {exc}")
        return []

    scores_by_model: dict[str, dict[str, float]] = {}
    for sr in score_rows:
        mid = sr["model_id"]
        val = sr["raw_score"] if sr["raw_score"] is not None else sr["score"]
        scores_by_model.setdefault(mid, {})[sr["benchmark"]] = float(val)

    preserved = []
    for r in rows:
        mid = r["model_id"]
        if mid in exclude_ids:
            continue
        try:
            raw_meta = json.loads(r["raw_metadata"]) if r["raw_metadata"] else {}
        except Exception:
            raw_meta = {}
        if cutoff_date and (raw_meta.get("upload_date") or raw_meta.get("sub_date")):
            if not is_within_rolling_window(
                raw_meta.get("upload_date"), raw_meta.get("sub_date"), cutoff_date
            ):
                continue
        preserved.append({
            "model_id": mid,
            "org": r["org"],
            "model_name": r["model_name"],
            "base_model": r["base_model"],
            "params_b": r["params_b"],
            "active_params_b": r["active_params_b"],
            "context_length": r["context_length"],
            "architecture": r["architecture"],
            "license": r["license"],
            "precision": r["precision"],
            "is_moe": r["is_moe"],
            "benchmarks": scores_by_model.get(mid, {}),
            "raw_metadata": raw_meta,
        })
    return preserved


def build_seed_database(
    target_db: Path,
    schema_file: Path,
    existing_db: Path = None,
    policy: dict = None,
    reference_date: str = None,
    refresh_upstream: bool = False,
) -> str:
    from holdings_policy import compute_cutoff_date, load_policy, parse_reference_date
    from upstream_feeds import ingest_live_feeds, merge_feed_records

    policy = policy if policy is not None else load_policy()
    ref_date = parse_reference_date(reference_date)
    cutoff_date = compute_cutoff_date(policy["rolling_window_days"], reference_date=ref_date)
    feeds_cfg = policy.get("feeds") or {}

    curated_ids = {item["model_id"]: item for item in MODELS_SEED_DATA}
    hf_models: list[dict] = []
    if (feeds_cfg.get("hf_open_llm_v2") or {}).get("enabled", True):
        parquet_path = ROOT_DIR / "scripts" / "hf_leaderboard.parquet"
        hf_models = load_hf_leaderboard_models(
            parquet_path,
            policy=policy,
            reference_date=ref_date.isoformat(),
            refresh=refresh_upstream,
        )
        if not hf_models:
            source_db = existing_db if (existing_db and existing_db.exists()) else (
                target_db if target_db.exists() else (ROOT_DIR / "src" / "benchwarmer" / "data" / "benchmarks.db")
            )
            if source_db and source_db.exists():
                hf_models = _extract_existing_models(source_db, set(curated_ids), cutoff_date=cutoff_date)
                if hf_models:
                    print(
                        f"Preserving {len(hf_models)} existing non-curated models from {source_db.name} "
                        f"(cutoff >= {cutoff_date})."
                    )

    live_batches, openrouter_index, feeds_summary = ingest_live_feeds(
        policy=policy,
        cutoff_date=cutoff_date,
        cache_dir=ROOT_DIR / "scripts",
        refresh=refresh_upstream,
    )
    if hf_models:
        feeds_summary["hf_open_llm_v2"] = len(hf_models)

    all_batches = []
    if hf_models:
        all_batches.append(hf_models)
    all_batches.extend(live_batches)

    combined_models = merge_feed_records(
        curated_records=MODELS_SEED_DATA,
        feed_records_list=all_batches,
        openrouter_index=openrouter_index,
        cutoff_date=cutoff_date,
    )

    target_db.parent.mkdir(parents=True, exist_ok=True)
    if target_db.exists():
        target_db.unlink()

    conn = sqlite3.connect(target_db)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(schema_file.read_text(encoding="utf-8"))

    cursor = conn.cursor()

    print(f"Writing {len(combined_models)} models to database...")

    for item in combined_models:
        raw_meta = json.dumps(item.get("raw_metadata", {
            "model_id": item["model_id"],
            "org": item["org"],
            "architecture": item["architecture"],
            "license": item["license"],
        }))
        cursor.execute(
            """
            INSERT INTO models (
                model_id, org, model_name, base_model, params_b, context_length,
                architecture, license, precision, is_moe, active_params_b,
                sha, last_modified, raw_metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["model_id"],
                item["org"],
                item["model_name"],
                item["base_model"],
                item["params_b"],
                item["context_length"],
                item["architecture"],
                item["license"],
                item["precision"],
                item["is_moe"],
                item["active_params_b"],
                "seed_sha_" + item["model_name"].lower().replace(".", "_").replace("/", "_"),
                item.get("last_modified") or "2026-11-04T00:00:00Z",
                raw_meta
            )
        )

        for bench, val in item["benchmarks"].items():
            if bench == "arena_elo":
                suite = "lmsys_arena"
                metric = "elo"
                raw_score = float(val)
                score = normalize_arena_elo(raw_score)
            elif bench in FRONTIER_BENCHMARKS:
                suite = "frontier_evals"
                metric = "raw"
                raw_score = float(val)
                if bench == "codeforces_elo":
                    score = min(100.0, float(val) / 30.0)
                elif bench == "vision_arena_elo":
                    score = max(0.0, min(100.0, (float(val) - 1000.0) / 4.0))
                elif bench == "briefcase_aa_elo":
                    score = max(0.0, min(100.0, (float(val) - 800.0) / 10.0))
                else:
                    score = float(val)
            elif bench.startswith("livebench_"):
                suite = "livebench"
                metric = "norm_score"
                raw_score = float(val)
                score = float(val)
            else:
                suite = "hf_v2"
                metric = "norm_score"
                raw_score = float(val)
                score = float(val)

            cursor.execute(
                """
                INSERT INTO benchmark_scores (model_id, suite, benchmark, metric, score, raw_score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (item["model_id"], suite, bench, metric, score, raw_score)
            )

    # Populate FTS5 table
    cursor.execute(
        """
        INSERT INTO models_fts (rowid, model_id, org, model_name, architecture)
        SELECT rowid, model_id, org, model_name, architecture FROM models
        """
    )

    # Populate meta_info
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("version", "0.1.0"))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("seed_type", "deterministic_hf_v2_arena"))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("model_count", str(len(combined_models))))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("built_at", ref_date.isoformat()))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("rolling_window_days", str(policy["rolling_window_days"])))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("cutoff_date", cutoff_date))
    cursor.execute("INSERT OR REPLACE INTO meta_info (key, value) VALUES (?, ?)", ("feeds_summary", json.dumps(feeds_summary, sort_keys=True)))

    # Optimize and flush
    conn.commit()

    canonical_sha = compute_canonical_checksum(conn)
    cursor.execute("INSERT INTO meta_info (key, value) VALUES (?, ?)", ("canonical_sha256", canonical_sha))
    conn.commit()

    conn.execute("PRAGMA optimize;")
    conn.close()

    return canonical_sha


def main() -> int:
    target_db = ROOT_DIR / "src" / "benchwarmer" / "data" / "benchmarks.db"
    checksum_file = ROOT_DIR / "src" / "benchwarmer" / "data" / "checksum.sha256"
    schema_file = ROOT_DIR / "src" / "benchwarmer" / "db" / "schema.sql"

    canonical_sha = build_seed_database(target_db, schema_file)
    checksum_file.write_text(canonical_sha + "\n", encoding="utf-8")
    print(f"Canonical SHA-256: {canonical_sha}")
    print(f"Wrote checksum to {checksum_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

