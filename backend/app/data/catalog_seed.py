"""Dépôts officiels à référencer dans le catalogue : UNIQUEMENT des identifiants Hugging Face à interroger.
Aucune caractéristique n'est écrite ici : tout (date, paramètres, taille, licence...) est lu sur l'API Hugging Face lors
de la synchronisation. Un dépôt introuvable (« not_found ») n'est jamais affiché aux clients. D'autres dépôts peuvent être
ajoutés par l'administrateur (POST /api/v1/admin/catalog/entries), par exemple les versions publiées après cette liste."""

SEED: list[tuple[str, str, list[str]]] = [  # (catégorie, famille, dépôts)
    ("code", "Qwen Coder", [
        "Qwen/CodeQwen1.5-7B-Chat",
        *[f"Qwen/Qwen2.5-Coder-{s}-Instruct" for s in ("0.5B", "1.5B", "3B", "7B", "14B", "32B")],
        "Qwen/Qwen3-Coder-30B-A3B-Instruct", "Qwen/Qwen3-Coder-480B-A35B-Instruct",
    ]),
    ("code", "DeepSeek Coder", [
        "deepseek-ai/deepseek-coder-1.3b-instruct", "deepseek-ai/deepseek-coder-6.7b-instruct",
        "deepseek-ai/deepseek-coder-33b-instruct",
        "deepseek-ai/DeepSeek-Coder-V2-Lite-Instruct", "deepseek-ai/DeepSeek-Coder-V2-Instruct",
    ]),
    ("code", "StarCoder", [
        "bigcode/starcoder", "bigcode/starcoderbase", "bigcode/starcoder2-3b", "bigcode/starcoder2-7b",
        "bigcode/starcoder2-15b", "bigcode/starcoder2-15b-instruct-v0.1",
    ]),
    ("text", "Qwen", [
        *[f"Qwen/Qwen1.5-{s}-Chat" for s in ("0.5B", "1.8B", "4B", "7B", "14B", "32B", "72B")],
        *[f"Qwen/Qwen2-{s}-Instruct" for s in ("0.5B", "1.5B", "7B", "57B-A14B", "72B")],
        *[f"Qwen/Qwen2.5-{s}-Instruct" for s in ("0.5B", "1.5B", "3B", "7B", "14B", "32B", "72B")],
        *[f"Qwen/Qwen3-{s}" for s in ("0.6B", "1.7B", "4B", "8B", "14B", "32B", "30B-A3B", "235B-A22B")],
        "Qwen/Qwen3-4B-Instruct-2507", "Qwen/Qwen3-30B-A3B-Instruct-2507", "Qwen/Qwen3-235B-A22B-Instruct-2507",
        "Qwen/Qwen3-Next-80B-A3B-Instruct", "Qwen/Qwen3.6-27B", "Qwen/Qwen3.6-35B-A3B",
    ]),
    ("text", "Llama", [
        "meta-llama/Llama-2-7b-chat-hf", "meta-llama/Llama-2-13b-chat-hf", "meta-llama/Llama-2-70b-chat-hf",
        "meta-llama/Meta-Llama-3-8B-Instruct", "meta-llama/Meta-Llama-3-70B-Instruct",
        "meta-llama/Llama-3.1-8B-Instruct", "meta-llama/Llama-3.1-70B-Instruct", "meta-llama/Llama-3.1-405B-Instruct",
        "meta-llama/Llama-3.2-1B-Instruct", "meta-llama/Llama-3.2-3B-Instruct", "meta-llama/Llama-3.3-70B-Instruct",
        "meta-llama/Llama-4-Scout-17B-16E-Instruct", "meta-llama/Llama-4-Maverick-17B-128E-Instruct",
    ]),
    ("text", "Mistral", [
        "mistralai/Mistral-7B-Instruct-v0.1", "mistralai/Mistral-7B-Instruct-v0.2", "mistralai/Mistral-7B-Instruct-v0.3",
        "mistralai/Mixtral-8x7B-Instruct-v0.1", "mistralai/Mixtral-8x22B-Instruct-v0.1",
        "mistralai/Mistral-Nemo-Instruct-2407", "mistralai/Ministral-8B-Instruct-2410",
        "mistralai/Mistral-Small-24B-Instruct-2501", "mistralai/Mistral-Small-3.1-24B-Instruct-2503",
        "mistralai/Mistral-Small-3.2-24B-Instruct-2506",
        "mistralai/Mistral-Large-Instruct-2407", "mistralai/Mistral-Large-Instruct-2411",
    ]),
    ("image", "Stable Diffusion", [
        "CompVis/stable-diffusion-v1-4", "stable-diffusion-v1-5/stable-diffusion-v1-5",
        "stabilityai/stable-diffusion-2", "stabilityai/stable-diffusion-2-1", "stabilityai/sd-turbo",
        "stabilityai/stable-diffusion-xl-base-1.0", "stabilityai/stable-diffusion-xl-refiner-1.0",
        "stabilityai/sdxl-turbo", "stabilityai/stable-diffusion-3-medium-diffusers",
        "stabilityai/stable-diffusion-3.5-large", "stabilityai/stable-diffusion-3.5-large-turbo",
        "stabilityai/stable-diffusion-3.5-medium",
    ]),
    ("image", "FLUX", [
        "black-forest-labs/FLUX.1-dev", "black-forest-labs/FLUX.1-schnell", "black-forest-labs/FLUX.1-Fill-dev",
        "black-forest-labs/FLUX.1-Canny-dev", "black-forest-labs/FLUX.1-Depth-dev", "black-forest-labs/FLUX.1-Redux-dev",
        "black-forest-labs/FLUX.1-Kontext-dev", "black-forest-labs/FLUX.1-Krea-dev", "black-forest-labs/FLUX.2-dev",
    ]),
    ("video", "Wan", [
        "Wan-AI/Wan2.1-T2V-1.3B", "Wan-AI/Wan2.1-T2V-14B", "Wan-AI/Wan2.1-I2V-14B-480P", "Wan-AI/Wan2.1-I2V-14B-720P",
        "Wan-AI/Wan2.1-FLF2V-14B-720P", "Wan-AI/Wan2.1-VACE-1.3B", "Wan-AI/Wan2.1-VACE-14B",
        "Wan-AI/Wan2.2-T2V-A14B", "Wan-AI/Wan2.2-I2V-A14B", "Wan-AI/Wan2.2-TI2V-5B", "Wan-AI/Wan2.2-S2V-14B",
        "Wan-AI/Wan2.2-Animate-14B",
    ]),
    ("video", "HunyuanVideo", [
        "tencent/HunyuanVideo", "tencent/HunyuanVideo-I2V", "tencent/HunyuanVideo-1.5",
    ]),
]
