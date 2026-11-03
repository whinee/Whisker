# WhiskerLedger Notices and Disclaimers

## WhiskerLedger

Copyright 2026 WhiskerLedger Contributors.
Licensed under the GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later).

## Third-Party Software and Component Acknowledgments

WhiskerLedger interacts with or bundles references to several open-source components:

- **FastAPI** (MIT License) - Tiangolo and FastAPI contributors
- **Pydantic** (MIT License) - Samuel Colvin and Pydantic contributors
- **Hugging Face Text Embeddings Inference (TEI)** (Apache-2.0 License) - Hugging Face Inc.
- **Qdrant** (Apache-2.0 License) - Qdrant Solutions GmbH
- **HTTPX** (BSD-3-Clause License) - Encode OSS Ltd.
- **PyYAML** (MIT License) - Kirill Simonov and PyYAML contributors
- **Uvicorn** (BSD-3-Clause License) - Encode OSS Ltd.

## Security & Privacy Notice

WhiskerLedger is designed for personal knowledge bases and private self-hosted deployments.
Indexing Markdown vaults or personal notes can expose sensitive data if index policies are not configured properly.
Always review `config/index-policy.yaml` before performing initial indexing, and never expose backend ports (TEI, Qdrant, API) directly to the public internet.
All retrieved text should be handled as untrusted evidence by consuming LLMs.
