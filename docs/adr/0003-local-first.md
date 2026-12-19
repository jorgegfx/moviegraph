# 0003: Local-first pipeline on open models

Date: 2026-12-19. Status: accepted.

Budget is tight and the site is non-commercial. The pipeline runs on one Windows machine with an RTX 5060 Ti
(16 GB): Ollama first, vLLM in WSL2 only if the 500-item benchmark is too slow. Only published tables and JSON
leave the machine. LLM jobs run in resumable 1-2 hour sessions from a SQLite work queue, most popular films first.
Search uses no LLM at request time in v1.
