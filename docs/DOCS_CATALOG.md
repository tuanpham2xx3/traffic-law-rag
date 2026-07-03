# Traffic-RAG Docs Catalog

Date: 2026-06-29

Status: organized. The `docs/` folder is now grouped by purpose.

## Quick Read Order

Read these first when returning to the project:

1. `00-overview/traffic-rag-muc-tieu-va-pham-vi.md` - project scope.
2. `00-overview/traffic-rag-giai-doan-danh-sach.md` - phase list.
3. `06-campaigns/traffic-rag-campaign-completion-status.md` - current completion status.
4. `07-production/traffic-rag-production-deployment-architecture.md` - selected deployment shape.
5. `07-production/traffic-rag-phase-10-production-execution-plan.md` - production execution plan.
6. `02-security/traffic-rag-security-risk-hardening-plan.md` - security/risk checklist.
7. `generated/html/traffic-rag-system-architecture-be-fe.html` - BE/FE architecture visual report.

## Folder Map

| Folder | Purpose |
| --- | --- |
| `00-overview/` | Project scope, phase list, high-level todo. |
| `01-architecture/` | Reserved for source architecture docs. |
| `02-security/` | Security risk and hardening plans. |
| `03-corpus-data/` | Corpus, source documents, ingestion, chunking, indexing docs. |
| `04-research-eval/` | Research plans, gold sets, benchmark/evaluation gates. |
| `05-phase-plans/` | Phase 4-9 iterative implementation and improvement plans. |
| `06-campaigns/` | Campaign roadmaps and C1/C2/C3 reports. |
| `07-production/` | Production deployment, VPS profile, Phase 10 execution/hardening reports. |
| `08-reference/` | Large reference reports and concept summaries. |
| `generated/html/` | Rendered HTML docs. Generated/derived, not source of truth. |
| `generated/repomix/` | Repomix source snapshots. Generated/derived, usually large. |

## Source Docs By Group

### 00 Overview

- `00-overview/traffic-rag-muc-tieu-va-pham-vi.md`
- `00-overview/traffic-rag-giai-doan-danh-sach.md`
- `00-overview/traffic-rag-viec-can-lam-tu-bao-cao-tham-khao.md`

### 02 Security

- `02-security/traffic-rag-security-risk-hardening-plan.md`

### 03 Corpus and Data

- `03-corpus-data/data.md`
- `03-corpus-data/corpus_v1_docs.md`
- `03-corpus-data/data_ingestion_§2_e44fcad0.plan.md`
- `03-corpus-data/rag_phân_loại_văn_bản_gt_7158f40a.plan.md`
- `03-corpus-data/traffic-rag-giai-doan-1-muc-tieu-corpus-v1.md`
- `03-corpus-data/traffic-rag-giai-doan-2-ke-hoach-chunking-indexing.md`
- `03-corpus-data/traffic-rag-giai-doan-2-tong-ket-trien-khai.md`
- `03-corpus-data/traffic-rag-giai-doan-2-5-ke-hoach-chat-luong-retrieval.md`
- `03-corpus-data/Tổng hợp văn bản pháp luật giao thông.docx`
- `03-corpus-data/Tổng hợp văn bản pháp luật giao thông.txt`

### 04 Research and Evaluation

- `04-research-eval/traffic-rag-ke-hoach-test-research.md`
- `04-research-eval/traffic-rag-research-ke-hoach-kiem-tra-phase-1-3.md`
- `04-research-eval/traffic-rag-bao-cao-ket-qua-kiem-tra-phase-1-3.md`
- `04-research-eval/traffic-rag-research-giai-doan-3-embedding-vector-hybrid.md`
- `04-research-eval/traffic-rag-research-ke-hoach-next-step-e5-base-phase-4.md`
- `04-research-eval/traffic-rag-research-tong-ket-danh-gia-dinh-huong-e5-base-phase-4.md`
- `04-research-eval/traffic-rag-ke-hoach-xay-dung-gold-question-v2.md`
- `04-research-eval/traffic-rag-gold-v2-bao-cao-trien-khai-benchmark.md`
- `04-research-eval/traffic-rag-ke-hoach-tiep-theo-sau-gold-v2.md`
- `04-research-eval/traffic-rag-h1-fresh-locked-holdout-campaign-plan.md`
- `04-research-eval/traffic-rag-h3-final-retrieval-gate-plan.md`

### 05 Phase Plans

- `05-phase-plans/traffic-rag-phase-4-targeted-rerank-plan.md`
- `05-phase-plans/traffic-rag-phase-4-5-bounded-improvement-campaign.md`
- `05-phase-plans/traffic-rag-giai-doan-4-bao-cao-tong-ket-danh-gia.md`
- `05-phase-plans/traffic-rag-phase-5-graph-validity-plan.md`
- `05-phase-plans/traffic-rag-phase-6-answer-eval-plan.md`
- `05-phase-plans/traffic-rag-phase-6-5-failure-triage-plan.md`
- `05-phase-plans/traffic-rag-phase-6-6-context-evaluator-cleanup-plan.md`
- `05-phase-plans/traffic-rag-phase-6-7-partial-support-context-expansion-plan.md`
- `05-phase-plans/traffic-rag-next-step-pre-phase7-prep-plan.md`
- `05-phase-plans/traffic-rag-phase-7-source-verification-cache-api-plan.md`
- `05-phase-plans/traffic-rag-phase-8-router-agent-tracing-canary-plan.md`
- `05-phase-plans/traffic-rag-phase-9-limited-user-test-promotion-plan.md`

### 06 Campaigns

- `06-campaigns/traffic-rag-campaign-roadmap-h1-h2-ag1-r1-p5.md`
- `06-campaigns/traffic-rag-campaign-completion-status.md`
- `06-campaigns/traffic-rag-c1-research-control-recovery-plan.md`
- `06-campaigns/traffic-rag-c1-round0-terminal-report.md`
- `06-campaigns/traffic-rag-c2-conservative-rerank-plan.md`
- `06-campaigns/traffic-rag-c1-c2-campaign-final-report.md`
- `06-campaigns/traffic-rag-c3-retrieval-improvement-campaign-plan.md`

### 07 Production

- `07-production/traffic-rag-production-deployment-architecture.md`
- `07-production/traffic-rag-production-vps-profile.md`
- `07-production/traffic-rag-phase-10-production-execution-plan.md`
- `07-production/traffic-rag-phase-10-runtime-promotion-production-hardening-plan.md`
- `07-production/traffic-rag-phase-10-local-automation-gate-completion.md`
- `07-production/traffic-rag-phase-10-production-slice-p10-10-p10-12-report.md`
- `07-production/traffic-rag-phase-10-production-slice-p10-13-report.md`
- `07-production/be14-frontend-server-context-contract.md`
- `07-production/be14c-memory-trust-lifecycle-plan.md`
- `07-production/be14c-memory-trust-lifecycle-completion.md`
- `07-production/be15-clarification-gate-plan.md`
- `07-production/be15-clarification-gate-completion.md`
- `07-production/be17-plan-pricing-promotion-management-requirements.md`
- `07-production/be13-supabase-backup-restore-plan.md`
- `07-production/be13-supabase-backup-restore-completion.md`

### 08 Reference

- `08-reference/bao_cao_he_thong_tham_khao.md`
- `08-reference/tong_hop_khai_niem.md`

## Generated Artifacts

- `generated/html/index.html` - rendered documentation index.
- `generated/html/*.html` - rendered HTML mirrors.
- `generated/html/traffic-rag-system-architecture-be-fe.html` - standalone BE/FE architecture report.
- `generated/repomix/architecture-repomix.xml` - large Repomix snapshot used for architecture analysis.

## Maintenance Rules

- Source-of-truth docs are Markdown files outside `generated/`.
- Generated HTML can be rebuilt with:

```powershell
py -3 -m tools.docs.build_docs_html
```

- Keep new security docs in `02-security/`.
- Keep new production/deployment docs in `07-production/`.
- Keep benchmark/gold/research docs in `04-research-eval/`.
- Keep generated or packed artifacts under `generated/`.
