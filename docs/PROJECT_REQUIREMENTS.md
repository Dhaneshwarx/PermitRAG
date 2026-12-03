# PermitRAG completion requirements

The current acceptance contract is the dated [40-gate local / 60-gate public-service scorecard](audit-2026-11-09/scorecard.json). The [audit](audit-2026-11-09/AUDIT.md) records evidence, fixed defects and remaining limitations. The [execution guide](audit-2026-11-09/EXECUTION_GUIDE.md) gives the ordered finishing tasks and commands.

The local target is a four-member, administrator-managed company document assistant using reviewed Markdown, local Ollama and Qdrant. A finished local release requires reliable model execution, independent evaluation, current browser acceptance, coherent source documents, clean installation/recovery, and publication with green CI for the exact release commit.

Current completion is 34/40 (85%) under that explicit rubric. Public hosting adds 20 deployment requirements and remains unimplemented. Do not expose the loopback development server as a public service.

The company and permit practice documents are synthetic. PDF/OCR ingestion, jurisdiction/version applicability, general PII redaction, public account registration, persistent chat storage and production cloud hosting are not current implemented features. Add explicit acceptance criteria for such scope before claiming it complete.
